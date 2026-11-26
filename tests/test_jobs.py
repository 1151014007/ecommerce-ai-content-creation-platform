import asyncio
from uuid import UUID

import pytest

from app.contracts import Actor, DomainError


@pytest.fixture
async def command(client):
    w = (await client.post('/api/v1/works', json={'title': '任务稿', 'kind': 'layout'})).json()
    return {'operation': 'layout.render', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {}}


async def test_duplicate_run_has_one_job_and_conflict(client, command):
    q = await client.post('/api/v1/capabilities/layout.render/preview', json=command)
    assert q.status_code == 200, q.text
    body = {'command': command, 'quote_id': q.json()['id']}
    a, b = await asyncio.gather(*[client.post('/api/v1/capabilities/layout.render/run', json=body,
                                            headers={'Idempotency-Key': 'same'}) for _ in range(2)])
    assert a.status_code == b.status_code == 202
    assert a.json()['id'] == b.json()['id']
    body['command']['params'] = {'different': True}
    conflict = await client.post('/api/v1/capabilities/layout.render/run', json=body,
                                 headers={'Idempotency-Key': 'same'})
    assert conflict.status_code == 409


async def test_two_workers_only_one_claim_and_fencing(client, command, db, settings, seeded_user):
    from app.jobs.service import JobService
    q = (await client.post('/api/v1/capabilities/layout.render/preview', json=command)).json()
    await client.post('/api/v1/capabilities/layout.render/run', json={'command': command, 'quote_id': q['id']},
                      headers={'Idempotency-Key': 'race'})
    runner = JobService(db, settings)
    leases = await asyncio.gather(runner.claim('a'), runner.claim('b'))
    assert sum(x is not None for x in leases) == 1
    lease = next(x for x in leases if x)
    with pytest.raises(DomainError) as err:
        await runner.finish(lease.model_copy(update={'fence': lease.fence - 1}), {'document': {'ok': True}})
    assert err.value.status == 409
    job = await runner.finish(lease, {'document': {'ok': True}, 'asset_ids': []})
    assert job['status'] == 'succeeded'
    assert (await client.get(f"/api/v1/works/{command['work_id']}")).json()['data']['document'] == {'ok': True}
    assert UUID(job['result']['proposed_revision_id'])
    events = (await client.get(f"/api/v1/jobs/{job['id']}/events?after_seq=1")).json()
    assert [e['seq'] for e in events] == [2, 3]
    assert all(e['job_id'] == job['id'] for e in events)
    assert (await runner.get(Actor(seeded_user.id), lease.job_id))['status'] == 'succeeded'
