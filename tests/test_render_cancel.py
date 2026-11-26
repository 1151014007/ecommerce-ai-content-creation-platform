import sys

import pytest

from app.contracts import DomainError


@pytest.mark.parametrize('cancel', [True, False])
async def test_cancel_and_timeout_wait_for_process_exit(cancel):
    from app.features.video.render import run_process
    processes = []
    async def cancelled():
        return cancel
    with pytest.raises(DomainError) as error:
        await run_process([sys.executable, '-c', 'import time; time.sleep(30)'], timeout=.2,
                          should_cancel=cancelled, on_start=processes.append)
    assert error.value.code == ('job_cancelled' if cancel else 'encode_timeout')
    assert processes and processes[0].returncode is not None


async def test_cancelled_media_job_has_cancelled_status(client, db, settings, seeded_user, monkeypatch):
    from uuid import UUID
    from app.contracts import Actor
    from app.jobs.handlers import HANDLERS
    from app.jobs.service import JobService
    from app.jobs.worker import run_once
    w = (await client.post('/api/v1/works', json={'title': '停止编码', 'kind': 'layout'})).json()
    command = {'operation': 'layout.render', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {}}
    q = (await client.post('/api/v1/capabilities/layout.render/preview', json=command)).json()
    job = (await client.post('/api/v1/capabilities/layout.render/run', json={'command': command, 'quote_id': q['id']},
                            headers={'Idempotency-Key': 'cancel-render'})).json()
    runner = JobService(db, settings)
    actor = Actor(seeded_user.id)
    async def handler(ctx, command, snapshot):
        await runner.cancel(actor, ctx.lease.job_id)
        raise DomainError(409, 'job_cancelled', '已停止')
    monkeypatch.setitem(HANDLERS, 'layout.render', handler)
    await run_once(runner)
    assert (await runner.get(actor, UUID(job['id'])))['status'] == 'cancelled'
