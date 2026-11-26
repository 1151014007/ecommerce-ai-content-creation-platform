from uuid import UUID
from pydantic import SecretStr
from app.contracts import Actor, CapabilityCommand
from app.jobs.service import JobService


async def test_paid_missing_output_keeps_hold_and_waiting_cancel_does_not_refund(client, db, settings, seeded_user):
    cfg = settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('offline'),
        'cloud_daily_limit_credits': 300, 'cloud_max_estimated_credits_per_job': 100})
    runner, actor = JobService(db, cfg), Actor(seeded_user.id)
    w = (await client.post('/api/v1/works', json={'title': '待核对'})).json()
    c = CapabilityCommand(operation='copy.generate', work_id=w['work_id'], base_revision_id=w['id'])
    q = await runner.preview(actor, c)
    job = await runner.execute(actor, c, UUID(q['id']), 'paid-lost')
    lease = await runner.claim('one')
    a = await runner.begin_attempt(lease, 'cloud')
    await runner.wait_provider(lease, a['id'], 'vendor-task', 'vendor-request')
    cancelled = await runner.cancel(actor, UUID(job['id']))
    assert cancelled['status'] == 'waiting_provider'
    assert (await runner.get(actor, UUID(job['id'])))['usage']['status'] == 'held'
    from app.jobs.models import Job
    async with db.session() as s:
        j = await s.get(Job, UUID(job['id']))
        j.status = 'needs_check'
    await runner.reconcile(actor, UUID(job['id']), {'outcome': 'executed_lost', 'note': '供应商已执行但文件无法取回'})
    final = await runner.get(actor, UUID(job['id']))
    assert final['status'] == 'failed' and final['usage']['status'] == 'held'
    assert final['usage']['reserved'] != '0'
