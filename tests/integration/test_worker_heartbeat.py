import asyncio
from uuid import UUID
from app.jobs.handlers import HANDLERS
from app.jobs.service import JobService
from app.jobs.worker import run_once


async def test_transient_heartbeat_exception_does_not_crash_finished_worker(client, db, settings, monkeypatch):
    settings.job_heartbeat_seconds = .01
    w = (await client.post('/api/v1/works', json={'title': '本地编辑', 'kind': 'layout'})).json()
    cmd = {'operation': 'layout.render', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {}}
    q = (await client.post('/api/v1/capabilities/layout.render/preview', json=cmd)).json()
    j = (await client.post('/api/v1/capabilities/layout.render/run', json={'command': cmd, 'quote_id': q['id']}, headers={'Idempotency-Key': 'heart'})).json()
    runner = JobService(db, settings)
    async def heartbeat(lease): raise RuntimeError('simulated DB outage; sensitive URL never logged')
    async def local(ctx, command, snapshot):
        await asyncio.sleep(.04)
        return {'document': {}, 'asset_ids': []}
    monkeypatch.setattr(runner, 'heartbeat', heartbeat)
    monkeypatch.setitem(HANDLERS, 'layout.render', local)
    assert await run_once(runner)
    from app.jobs.models import Job
    async with db.session() as s:
        assert (await s.get(Job, UUID(j['id']))).status == 'succeeded'
