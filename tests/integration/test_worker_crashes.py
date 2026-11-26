import asyncio
import json
import os
import subprocess
import sys
from datetime import timedelta
from uuid import UUID

from app.contracts import Actor, CapabilityCommand
from app.jobs.models import Job
from app.jobs.service import JobService, now


async def queue(client):
    w = (await client.post('/api/v1/works', json={'title': '恢复检查', 'kind': 'layout'})).json()
    c = CapabilityCommand(operation='layout.render', work_id=w['work_id'], base_revision_id=w['id'])
    return c


def process(db, script):
    env = {**os.environ, 'CREATOR_TEST_DATABASE': str(db.engine.url.render_as_string(hide_password=False)), 'CREATOR_TEST_SCHEMA': db.schema}
    result = subprocess.run([sys.executable, '-c', script], env=env, capture_output=True, timeout=25)
    assert result.returncode in {0, 19}, 'Isolated worker process failed'
    return result.stdout.decode().strip()


PRELUDE = '''import asyncio, os, json
from app.core.db import Database, assert_test_database
from app.core.config import Settings
from app.jobs.service import JobService
assert_test_database(os.environ['CREATOR_TEST_DATABASE'])
async def main():
 db=Database(os.environ['CREATOR_TEST_DATABASE'],os.environ['CREATOR_TEST_SCHEMA'])
 runner=JobService(db,Settings(_env_file=None))
 lease=await runner.claim(str(os.getpid()))
'''


async def test_two_real_processes_claim_once_then_crashed_lease_recovers(client, db, settings, seeded_user):
    runner, actor = JobService(db, settings), Actor(seeded_user.id)
    c = await queue(client)
    q = await runner.preview(actor, c)
    await runner.execute(actor, c, UUID(q['id']), 'process-race')
    script = PRELUDE + " print(json.dumps(lease.model_dump(mode='json') if lease else None),flush=True)\n await db.close()\nasyncio.run(main())"
    outputs = await asyncio.gather(*[asyncio.to_thread(process, db, script) for _ in range(2)])
    leases = [json.loads(x) for x in outputs]
    assert sum(x is not None for x in leases) == 1
    claimed = next(x for x in leases if x)
    async with db.session() as s:
        (await s.get(Job, UUID(claimed['job_id']))).lease_until = now() - timedelta(seconds=1)
    recovered = await runner.claim('recovered')
    assert str(recovered.job_id) == claimed['job_id'] and recovered.fence > claimed['fence']


async def test_process_exits_after_dispatch_does_not_send_again(client, db, settings, seeded_user):
    runner, actor = JobService(db, settings), Actor(seeded_user.id)
    c = await queue(client)
    q = await runner.preview(actor, c)
    j = await runner.execute(actor, c, UUID(q['id']), 'crash-after-dispatch')
    script = PRELUDE + " await runner.begin_attempt(lease,'external')\n os._exit(19)\nasyncio.run(main())"
    # A cloud-style planned request is used only for the durable checkpoint contract, no HTTP.
    async with db.session() as s:
        row = await s.get(Job, UUID(j['id']))
        row.command = {**row.command, '_plan': {'requests': 1}}
    await asyncio.to_thread(process, db, script)
    async with db.session() as s:
        (await s.get(Job, UUID(j['id']))).lease_until = now() - timedelta(seconds=1)
    assert await runner.claim('recovery') is None
    assert (await runner.get(actor, UUID(j['id'])))['status'] == 'needs_check'
