from uuid import UUID

from pydantic import SecretStr

from app.contracts import Actor, CapabilityCommand
from app.jobs.service import JobService
from app.jobs.worker import run_once
from tests.test_copy_creation import CopyProvider


async def test_copy_job_edits_and_downloads_a_real_saved_revision(client, db, settings, seeded_user, monkeypatch):
    fake = CopyProvider({'blocks': [{'type': 'heading', 'text': '350ml 随行杯', 'fact_refs': ['capacity']}]})
    monkeypatch.setattr('app.features.copy.service.get_provider', lambda cfg: fake)
    card = (await client.post('/api/v1/cards', json={'product_name': '随行杯', 'facts': [
        {'id': 'capacity', 'name': '容量', 'value': '350ml', 'confirmed': True, 'source': '包装'}]})).json()
    w = (await client.post('/api/v1/works', json={'title': '上新文案', 'card_revision_id': card['id']})).json()
    cmd = CapabilityCommand(operation='copy.generate', work_id=w['work_id'], base_revision_id=w['id'], params={'kind': 'title'})
    runner = JobService(db, settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': 1000, 'cloud_max_estimated_credits_per_job': 100}))
    actor = Actor(seeded_user.id)
    q = await runner.preview(actor, cmd)
    j = await runner.execute(actor, cmd, UUID(q['id']), 'copy-flow')
    assert await run_once(runner)
    job = (await client.get(f"/api/v1/jobs/{j['id']}")).json()
    assert job['status'] == 'succeeded', job
    assert job['usage']['status'] == 'held'  # Tokens are not a Credits billing measurement.
    latest = (await client.get(f"/api/v1/works/{w['work_id']}")).json()
    assert latest['revision'] == 2
    doc = latest['data']['document']
    doc['blocks'][0]['text'] = '每日通勤，350ml 刚刚好'
    edited = await client.put(f"/api/v1/works/{w['work_id']}", json={'expected_revision': 2,
        'data': {**latest['data'], 'document': doc}})
    assert edited.status_code == 200
    rid = edited.json()['id']
    markdown = await client.get(f'/api/v1/copy/{rid}/download?format=md')
    assert markdown.text.startswith('## 每日通勤') and '350ml' in markdown.text
    assert (await client.get(f'/api/v1/copy/{rid}/check')).json()['issues'] == []
