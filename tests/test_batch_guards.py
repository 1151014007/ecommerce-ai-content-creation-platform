from datetime import timedelta
from decimal import Decimal
from uuid import UUID
from pydantic import SecretStr

from sqlalchemy import func, select

from app.contracts import Actor
from app.features.templates.models import BatchQuote
from app.jobs.models import Job
from app.jobs.service import now
from tests.test_batch_variants import setup


async def test_stale_batch_creates_no_jobs_and_cancelled_item_can_retry(client, db, settings):
    command = await setup(client, settings)
    q = (await client.post('/api/v1/batches/preview', json=command)).json()
    async with db.session() as s:
        row = await s.get(BatchQuote, UUID(q['id']))
        row.expires_at = now() - timedelta(seconds=1)
    result = await client.post('/api/v1/batches', json={'command': command, 'quote_id': q['id']}, headers={'Idempotency-Key': 'stale'})
    assert result.status_code == 409
    async with db.session() as s:
        assert await s.scalar(select(func.count()).select_from(Job)) == 0
    q = (await client.post('/api/v1/batches/preview', json=command)).json()
    b = (await client.post('/api/v1/batches', json={'command': command, 'quote_id': q['id']}, headers={'Idempotency-Key': 'cancel-one'})).json()
    item = b['items'][0]
    assert (await client.post(f"/api/v1/jobs/{item['job_id']}/cancel")).json()['status'] == 'cancelled'
    retry = await client.post(f"/api/v1/batches/{b['id']}/retry", json={'item_ids': [item['id']]})
    assert retry.status_code == 202
    changed = next(i for i in retry.json()['items'] if i['id'] == item['id'])
    assert changed['job_id'] != item['job_id'] and changed['history'] == [item['job_id']]


async def test_batch_budget_failure_rolls_back_every_child(client, db, settings):
    command = await setup(client, settings)
    settings.cloud_enabled = settings.cloud_bulk_enabled = True
    settings.dashscope_api_key = SecretStr('offline-fixture')
    settings.cloud_max_estimated_credits_per_job = Decimal(100)
    settings.cloud_daily_limit_credits = Decimal(150)
    command['variants'] = [{'name': str(i), 'operation': 'copy.generate', 'params': {'kind': 'title'}} for i in range(3)]
    q = (await client.post('/api/v1/batches/preview', json=command)).json()
    result = await client.post('/api/v1/batches', json={'command': command, 'quote_id': q['id']}, headers={'Idempotency-Key': 'atomic'})
    assert result.status_code == 403
    async with db.session() as s:
        assert await s.scalar(select(func.count()).select_from(Job)) == 0
        assert (await s.get(BatchQuote, UUID(q['id']))).consumed_batch_id is None


async def test_other_user_cannot_read_or_apply_template(client, db):
    from app.features.templates.service import owned_template
    from app.models import User
    from app.contracts import DomainError
    import pytest
    t = (await client.post('/api/v1/templates', json={'name': '私有配方', 'kind': 'image', 'document': {}})).json()
    async with db.session() as s:
        u = User(username='other', password_hash='not-used')
        s.add(u)
        await s.flush()
        with pytest.raises(DomainError) as exc:
            await owned_template(s, Actor(u.id), UUID(t['id']))
        assert exc.value.status == 404
