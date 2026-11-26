from datetime import timedelta
from uuid import UUID

import pytest

from app.contracts import DomainError
from app.jobs.models import Job
from app.jobs.service import now
from app.jobs.worker import run_once
from app.providers.contracts import ProviderError
from tests.test_video_resume import prepare


@pytest.mark.parametrize('state,expected', [('RUNNING', 'waiting_provider'), ('UNKNOWN', 'needs_check'),
    ('FAILED', 'failed'), ('BAD_FILE', 'failed')])
async def test_provider_failure_never_becomes_success_or_zero_usage(client, db, settings, seeded_user, monkeypatch, state, expected):
    from app.features.video import service
    calls = []
    class Provider:
        async def submit_video(self, *args):
            calls.append('submit')
            return {'output': {'task_id': 'saved-task'}, 'request_id': 'trace'}
        async def poll_video(self, *args):
            return {'output': {'task_status': 'SUCCEEDED' if state == 'BAD_FILE' else state,
                               'video_url': 'https://result.aliyuncs.com/file'}}
        async def close(self):
            pass
    class Transport:
        def __init__(self, cfg):
            pass
        async def share(self, *args, **kwargs):
            return 'content-creator/development/input', 'https://input.volces.com/private'
        async def cleanup(self, key):
            pass
    async def download(*args, **kwargs):
        raise DomainError(502, 'expired', '产物下载链接已过期')
    monkeypatch.setattr(service, 'VideoProvider', lambda cfg: Provider())
    monkeypatch.setattr(service, 'TosTransport', Transport)
    monkeypatch.setattr(service, 'download_result', download)
    r, actor, job = await prepare(client, db, settings, seeded_user)
    await run_once(r)
    async with db.session() as s:
        (await s.get(Job, UUID(job['id']))).wake_at = now() - timedelta(seconds=1)
    await run_once(r, 'after-restart')
    result = await r.get(actor, UUID(job['id']))
    assert result['status'] == expected and result['usage']['status'] == 'held'
    assert calls == ['submit'] and not result['result']


async def test_submit_timeout_is_not_automatically_retried(client, db, settings, seeded_user, monkeypatch):
    from app.features.video import service
    calls = []
    class Provider:
        async def submit_video(self, *args):
            calls.append(1)
            raise ProviderError('受理结果未知', uncertain=True)
        async def close(self):
            pass
    class Transport:
        def __init__(self, cfg):
            pass
        async def share(self, *args, **kwargs):
            return 'content-creator/development/input', 'https://input.volces.com/private'
    monkeypatch.setattr(service, 'VideoProvider', lambda cfg: Provider())
    monkeypatch.setattr(service, 'TosTransport', Transport)
    r, actor, job = await prepare(client, db, settings, seeded_user)
    await run_once(r)
    assert await run_once(r, 'next') is False
    assert (await r.get(actor, UUID(job['id'])))['status'] == 'needs_check'
    assert len(calls) == 1
