from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from pydantic import SecretStr

from app.contracts import Actor, CapabilityCommand, DomainError
from app.jobs.models import Job
from app.jobs.service import JobService, now


async def cloud_job(client, db, settings, seeded_user):
    settings.cloud_enabled = True
    settings.dashscope_api_key = SecretStr('offline')
    settings.cloud_max_estimated_credits_per_job = 500
    settings.cloud_daily_limit_credits = 1000
    w = (await client.post('/api/v1/works', json={'title': '分段口播', 'kind': 'audio'})).json()
    c = CapabilityCommand(operation='audio.tts', work_id=w['work_id'], base_revision_id=w['id'], params={'segments': ['第一段', '第二段']})
    runner, actor = JobService(db, settings), Actor(seeded_user.id)
    q = await runner.preview(actor, c)
    j = await runner.execute(actor, c, UUID(q['id']), 'segments')
    return runner, actor, UUID(j['id'])


async def test_later_free_rejection_does_not_release_preceding_paid_step(client, db, settings, seeded_user):
    runner, actor, jid = await cloud_job(client, db, settings, seeded_user)
    lease = await runner.claim('one')
    a = await runner.begin_attempt(lease, 'tts-0')
    await runner.checkpoint(lease, a['id'], {'audio': 'returned'})
    await runner.begin_attempt(lease, 'tts-1')
    await runner.fail(lease, '第二段限流', no_charge=True)
    assert (await runner.get(actor, jid))['usage']['status'] == 'held'


async def test_reconciliation_cannot_release_active_budget_or_change_success(client, db, settings, seeded_user):
    runner, actor, jid = await cloud_job(client, db, settings, seeded_user)
    with pytest.raises(DomainError) as exc:
        await runner.reconcile(actor, jid, {'outcome': 'not_executed', 'no_charge': True, 'note': '不能改运行状态'})
    assert exc.value.status == 409
    lease = await runner.claim('one')
    await runner.finish(lease, {'document': {'text': '已生成'}, 'asset_ids': []})
    await runner.reconcile(actor, jid, {'outcome': 'executed_lost', 'credits': '27', 'note': '控制台实耗'})
    final = await runner.get(actor, jid)
    assert final['status'] == 'succeeded' and final['usage']['status'] == 'settled'


async def test_cancelling_queued_output_recovery_keeps_prior_paid_reservation(client, db, settings, seeded_user):
    runner, actor, jid = await cloud_job(client, db, settings, seeded_user)
    lease = await runner.claim('one')
    for key in ['tts-0', 'tts-1']:
        a = await runner.begin_attempt(lease, key)
        await runner.checkpoint(lease, a['id'], {'audio': 'returned'})
    await runner.fail(lease, '暂不能下载')
    await runner.recover_output(actor, jid)
    await runner.cancel(actor, jid)
    assert (await runner.get(actor, jid))['usage']['status'] == 'held'


async def test_stop_blocks_next_paid_attempt_and_survives_lease_expiry(client, db, settings, seeded_user):
    runner, actor, jid = await cloud_job(client, db, settings, seeded_user)
    lease = await runner.claim('one')
    a = await runner.begin_attempt(lease, 'tts-0')
    await runner.checkpoint(lease, a['id'], {'audio': 'returned'})
    await runner.cancel(actor, jid)
    with pytest.raises(DomainError) as exc:
        await runner.begin_attempt(lease, 'tts-1')
    assert exc.value.code == 'job_cancelled'
    async with db.session() as s:
        (await s.get(Job, jid)).lease_until = now() - timedelta(seconds=1)
    assert await runner.claim('after-exit') is None
    result = await runner.get(actor, jid)
    assert result['status'] == 'cancelled' and result['usage']['status'] == 'held'


def test_grounded_units_match_complete_tokens():
    from app.features.copy.service import grounding_issues
    facts = [{'id': 'capacity', 'value': '1500ml'}]
    assert grounding_issues([{'text': '容量500ml', 'fact_refs': ['capacity']}], facts)
    assert not grounding_issues([{'text': '容量 1500 ml', 'fact_refs': ['capacity']}], facts)


def test_asr_keeps_all_sentences_with_and_without_sentence_timing():
    from app.features.audio.subtitles import asr_cues, deduplicate
    response = {'output': {'sentence': [{'text': '第一句'}, {'text': '第二句'}]}}
    cues = deduplicate(asr_cues(response, 500, 4000))
    assert '第一句' in ''.join(c.text for c in cues) and '第二句' in ''.join(c.text for c in cues)
    response['output']['sentence'][0].update(begin_time=0, end_time=800)
    response['output']['sentence'][1].update(begin_time=1000, end_time=2000)
    cues = asr_cues(response, 500, 4000)
    assert [(c.start_ms, c.end_ms) for c in cues] == [(500, 1300), (1500, 2500)]


async def test_jobs_filtered_before_latest_200_limit(client, db, seeded_user):
    w = (await client.post('/api/v1/works', json={'title': '旧作品'})).json()
    async with db.session() as s:
        s.add(Job(owner_id=seeded_user.id, operation='copy.generate', idempotency_key='old', command_hash='a'*64,
            command={'work_id': w['work_id'], 'base_revision_id': w['id']}, lane='cloud', status='needs_check', created_at=now()-timedelta(days=1)))
        for i in range(201):
            s.add(Job(owner_id=seeded_user.id, operation='copy.generate', idempotency_key=f'new-{i}', command_hash='b'*64,
                command={'work_id': str(uuid4()), 'base_revision_id': str(uuid4())}, lane='cloud', status='failed'))
    result = (await client.get(f"/api/v1/jobs?work_id={w['work_id']}")).json()
    assert len(result) == 1 and result[0]['status'] == 'needs_check'


def test_export_size_rejected_before_any_asset_is_loaded(settings, monkeypatch):
    from app.features.exports import service
    from app.features.exports.schemas import ExportSelection
    def forbidden(*args):
        pytest.fail('Oversized package must be rejected before reading file bytes')
    monkeypatch.setattr(service, 'verified_read', forbidden)
    asset = SimpleNamespace(id=uuid4(), mime='video/mp4', size=251*1024**2, storage_key='absent', sha256='a'*64, source='self_created', info={})
    r = SimpleNamespace(data={'document': {}}, id=uuid4(), work_id=uuid4(), revision=1, content_hash='a'*64)
    with pytest.raises(DomainError) as exc:
        service.package(settings, r, [asset], ExportSelection())
    assert exc.value.code == 'export_size'


async def test_unrendered_ratio_draft_cannot_be_confirmed_as_finished_image(client):
    w = (await client.post('/api/v1/works', json={'title': '待渲染图片', 'kind': 'image', 'document': {
        'canvas': {'width': 1080, 'height': 1440}, 'text_layers': []}})).json()
    result = await client.post(f"/api/v1/works/revisions/{w['id']}/confirm", json={'content_hash': w['content_hash']})
    assert result.status_code == 409
