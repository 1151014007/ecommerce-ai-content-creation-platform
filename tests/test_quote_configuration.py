from uuid import UUID

import pytest
from pydantic import SecretStr

from app.contracts import Actor, CapabilityCommand, DomainError
from app.jobs.service import JobService
from tests.test_cost_guard import make_command


async def test_changing_the_model_after_preview_requires_new_quote(client, db, settings, seeded_user):
    cfg = settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': 1000, 'cloud_max_estimated_credits_per_job': 500})
    actor = Actor(seeded_user.id)
    command = CapabilityCommand.model_validate(await make_command(client))
    q = await JobService(db, cfg).preview(actor, command)
    with pytest.raises(DomainError) as err:
        await JobService(db, cfg.model_copy(update={'answer_model': 'changed-model'})).execute(actor, command, UUID(q['id']), 'changed')
    assert err.value.status == 409
