from decimal import Decimal
from uuid import UUID

import pytest
from pydantic import SecretStr
from argon2 import PasswordHasher

from app.contracts import Actor, CapabilityCommand, DomainError
from app.features.works.schemas import WorkInput
from app.features.works.service import save_work
from app.jobs.service import JobService
from app.models import User


async def test_daily_key_budget_is_shared_across_accounts(db, settings, seeded_user):
    async with db.session() as s:
        other = User(username='second', password_hash=PasswordHasher().hash('other-password'))
        s.add(other)
        await s.flush()
    cfg = settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': Decimal('100'), 'cloud_max_estimated_credits_per_job': Decimal('100'),
        'cloud_credit_reserve_per_call': Decimal('60')})
    runner = JobService(db, cfg)
    for index, uid in enumerate([seeded_user.id, other.id]):
        actor = Actor(uid)
        w = await save_work(db, actor, None, WorkInput(title='隔离用量'))
        c = CapabilityCommand(operation='copy.generate', work_id=w['work_id'], base_revision_id=w['id'])
        q = await runner.preview(actor, c)
        if index == 0:
            await runner.execute(actor, c, UUID(q['id']), 'first')
        else:
            with pytest.raises(DomainError, match='今日'):
                await runner.execute(actor, c, UUID(q['id']), 'second')
