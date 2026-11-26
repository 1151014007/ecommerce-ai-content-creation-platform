from decimal import Decimal
from uuid import UUID

import pytest

from app.contracts import Actor, DomainError


async def make_command(client):
    w = (await client.post('/api/v1/works', json={'title': '云任务', 'kind': 'copy'})).json()
    return {'operation': 'copy.generate', 'work_id': w['work_id'], 'base_revision_id': w['id'],
            'params': {'kind': 'title', 'instruction': '简洁'}}


@pytest.mark.parametrize('override', [{}, {'cloud_enabled': True},
    {'cloud_enabled': True, 'cloud_daily_limit_credits': Decimal('200'), 'cloud_max_estimated_credits_per_job': Decimal('100')}])
async def test_closed_or_missing_key_never_queues(client, db, settings, seeded_user, override):
    from app.jobs.service import JobService
    from app.contracts import CapabilityCommand
    command = CapabilityCommand.model_validate(await make_command(client))
    runner = JobService(db, settings.model_copy(update=override))
    quote = await runner.preview(Actor(seeded_user.id), command)
    with pytest.raises(DomainError):
        await runner.execute(Actor(seeded_user.id), command, UUID(quote['id']), 'closed')
    assert await runner.claim('worker') is None


async def test_atomic_budget_reserve_and_units(client, db, settings, seeded_user):
    import asyncio
    from pydantic import SecretStr
    from app.jobs.service import JobService
    from app.contracts import CapabilityCommand
    cfg = settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': Decimal('100'), 'cloud_max_estimated_credits_per_job': Decimal('100'),
        'cloud_credit_reserve_per_call': Decimal('60')})
    runner = JobService(db, cfg)
    actor = Actor(seeded_user.id)
    c = CapabilityCommand.model_validate(await make_command(client))
    quotes = [await runner.preview(actor, c) for _ in range(2)]
    results = await asyncio.gather(*[runner.execute(actor, c, UUID(q['id']), f'budget-{i}')
        for i, q in enumerate(quotes)], return_exceptions=True)
    assert sum(isinstance(r, dict) for r in results) == 1
    assert all(r.get('unit') == 'credits' for r in quotes)
    assert any(isinstance(r, DomainError) and r.code == 'daily_budget' for r in results)
    with pytest.raises(DomainError):
        await JobService(db, cfg.model_copy(update={'cloud_quota_unit': 'CNY'})).preview(actor, c)
