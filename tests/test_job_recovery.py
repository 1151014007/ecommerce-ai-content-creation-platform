from datetime import datetime, timedelta, timezone
from uuid import UUID

from sqlalchemy import select
from pydantic import SecretStr

from app.contracts import Actor


async def test_unknown_attempt_keeps_budget_and_reconcile_is_idempotent(client, db, settings, seeded_user):
    from app.contracts import CapabilityCommand
    from app.jobs.service import JobService
    from app.jobs.models import Job, Reservation
    cfg = settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': 500, 'cloud_max_estimated_credits_per_job': 100,
        'cloud_credit_reserve_per_call': 60})
    runner = JobService(db, cfg)
    actor = Actor(seeded_user.id)
    w = (await client.post('/api/v1/works', json={'title': '待核对', 'kind': 'copy'})).json()
    c = CapabilityCommand(operation='copy.generate', work_id=w['work_id'], base_revision_id=w['id'], params={})
    q = await runner.preview(actor, c)
    j = await runner.execute(actor, c, UUID(q['id']), 'uncertain')
    lease = await runner.claim('first')
    await runner.begin_attempt(lease, 'generation')
    async with db.session() as s:
        job = await s.get(Job, lease.job_id)
        job.lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    assert await runner.claim('second') is None
    assert (await runner.get(actor, lease.job_id))['status'] == 'needs_check'
    async with db.session() as s:
        r = await s.scalar(select(Reservation).where(Reservation.job_id == UUID(j['id'])))
        assert r.status == 'held' and r.amount == 60
    result = await runner.reconcile(actor, lease.job_id, {'outcome': 'not_executed', 'no_charge': True, 'note': '控制台已核对'})
    assert result['status'] == 'failed'
    again = await runner.reconcile(actor, lease.job_id, {'outcome': 'not_executed', 'no_charge': True, 'note': '重复'})
    assert again['status'] == 'failed'
    async with db.session() as s:
        r = await s.scalar(select(Reservation).where(Reservation.job_id == UUID(j['id'])))
        assert r.status == 'released'


async def test_claimed_local_job_recovers_without_external_resubmit(client, db, settings):
    from app.jobs.service import JobService
    from app.jobs.models import Job
    w = (await client.post('/api/v1/works', json={'title': '恢复', 'kind': 'layout'})).json()
    c = {'operation': 'layout.render', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {}}
    q = (await client.post('/api/v1/capabilities/layout.render/preview', json=c)).json()
    await client.post('/api/v1/capabilities/layout.render/run', json={'command': c, 'quote_id': q['id']}, headers={'Idempotency-Key': 'recover'})
    runner = JobService(db, settings)
    a = await runner.claim('first')
    async with db.session() as s:
        (await s.get(Job, a.job_id)).lease_until = datetime.now(timezone.utc) - timedelta(seconds=1)
    b = await runner.claim('second')
    assert b.job_id == a.job_id and b.fence > a.fence
