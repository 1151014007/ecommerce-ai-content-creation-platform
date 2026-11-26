from datetime import timedelta
from uuid import UUID

from pydantic import SecretStr

from app.contracts import Actor, CapabilityCommand
from app.jobs.service import JobService, now
from app.jobs.worker import Context
from app.jobs.models import Job


async def setup_job(client, db, settings, seeded_user, key):
    cfg = settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': 1000, 'cloud_max_estimated_credits_per_job': 100})
    r = JobService(db, cfg)
    actor = Actor(seeded_user.id)
    w = (await client.post('/api/v1/works', json={'title': '检查点'})).json()
    cmd = CapabilityCommand(operation='copy.generate', work_id=w['work_id'], base_revision_id=w['id'])
    q = await r.preview(actor, cmd)
    await r.execute(actor, cmd, UUID(q['id']), key)
    lease = await r.claim('first')
    return r, actor, lease


async def test_response_checkpoint_survives_worker_restart(client, db, settings, seeded_user):
    r, actor, lease = await setup_job(client, db, settings, seeded_user, 'checkpoint')
    calls = []
    async def action():
        calls.append(1)
        return {'output': 'saved response', 'usage': {'output_tokens': 4}}
    first = await Context(r, lease, actor).external('generate', action)
    async with db.session() as s:
        (await s.get(Job, lease.job_id)).lease_until = now() - timedelta(seconds=1)
    recovered = await r.claim('second')
    second = await Context(r, recovered, actor).external('generate', action)
    assert first == second and len(calls) == 1


async def test_async_provider_uses_task_id_after_restart(client, db, settings, seeded_user):
    r, actor, lease = await setup_job(client, db, settings, seeded_user, 'provider-id')
    attempt = await r.begin_attempt(lease, 'video')
    await r.wait_provider(lease, attempt['id'], 'provider-task-123', 'trace-456')
    async with db.session() as s:
        (await s.get(Job, lease.job_id)).wake_at = now() - timedelta(seconds=1)
    recovered = await r.claim('second')
    a = await r.begin_attempt(recovered, 'video')
    assert a['task_id'] == 'provider-task-123' and a['task_id'] != 'trace-456'


async def test_queued_cancel_releases_without_call(client, db, settings, seeded_user):
    w = (await client.post('/api/v1/works', json={'title': '取消'})).json()
    c = {'operation': 'layout.render', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {}}
    q = (await client.post('/api/v1/capabilities/layout.render/preview', json=c)).json()
    j = (await client.post('/api/v1/capabilities/layout.render/run', json={'command': c, 'quote_id': q['id']}, headers={'Idempotency-Key': 'cancel'})).json()
    cancelled = await client.post(f"/api/v1/jobs/{j['id']}/cancel")
    assert cancelled.json()['status'] == 'cancelled'
    assert await JobService(db, settings).claim('none') is None
