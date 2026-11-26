import asyncio
import contextlib
import logging
from uuid import uuid4

from app.contracts import Actor, DomainError
from app.core.config import get_settings
from app.core.db import Database
from app.features.works.service import get_snapshot
from app.jobs.handlers import HANDLERS
from app.jobs.service import JobService
from app.providers.contracts import ProviderError

logger = logging.getLogger(__name__)


class Context:
    def __init__(self, runner, lease, actor):
        self.runner, self.lease, self.actor = runner, lease, actor
        self.db, self.cfg = runner.db, runner.cfg

    async def external(self, step_key, action):
        cached = await self.runner.cached_attempt(self.lease, step_key)
        if cached is not None:
            return cached
        if not self.cfg.cloud_enabled or not self.cfg.dashscope_api_key.get_secret_value():
            raise DomainError(403, 'cloud_disabled', '云调用未开启或密钥未配置')
        attempt = await self.runner.begin_attempt(self.lease, step_key)
        if attempt['state'] == 'responded':
            return attempt['checkpoint']
        response = await action()
        await self.runner.checkpoint(self.lease, attempt['id'], response,
                                     request_id=response.get('request_id') or response.get('id'))
        return response


async def run_once(runner, worker_id='worker'):
    lease = await runner.claim(worker_id)
    if lease is None:
        return False
    from app.jobs.models import Job
    async with runner.db.session() as s:
        actor = Actor((await s.get(Job, lease.job_id)).owner_id)
    ctx = Context(runner, lease, actor)

    async def heartbeats():
        while True:
            await asyncio.sleep(runner.cfg.job_heartbeat_seconds)
            await runner.heartbeat(lease)
    heart = asyncio.create_task(heartbeats())
    try:
        handler = HANDLERS.get(lease.command.operation)
        if handler is None:
            raise DomainError(503, 'handler_missing', '该能力尚未安装，请查看能力状态')
        snapshot = await get_snapshot(runner.db, actor, lease.command.base_revision_id)
        result = await handler(ctx, lease.command, snapshot)
        if result is not None:
            await runner.finish(lease, result)
    except ProviderError as e:
        await runner.fail(lease, str(e), uncertain=e.uncertain, no_charge=e.no_charge)
    except DomainError as e:
        if e.code == 'job_cancelled':
            with contextlib.suppress(DomainError):
                await runner.mark_cancelled(lease)
        elif e.code != 'stale_lease':
            await runner.fail(lease, e.message, uncertain=e.code == 'unknown_attempt')
    except Exception as e:
        # Never log raw SDK errors/URLs/payloads or credentials.
        logger.error('Job %s failed: %s', lease.job_id, type(e).__name__)
        await runner.fail(lease, '任务处理未完成，请查看本地服务状态；不会自动重新调用模型')
    finally:
        heart.cancel()
        with contextlib.suppress(asyncio.CancelledError, Exception):
            await heart
    return True


async def main():
    from app.jobs.load import load_handlers
    load_handlers()
    cfg = get_settings()
    cfg.validate_runtime()
    db = Database(cfg.database_url)
    runner = JobService(db, cfg)
    worker_id = 'creator-' + uuid4().hex[:12]
    try:
        while True:
            try:
                if not await run_once(runner, worker_id):
                    await asyncio.sleep(1)
            except Exception as e:
                logger.error('Worker temporarily unavailable: %s', type(e).__name__)
                await asyncio.sleep(5)
    finally:
        await db.close()


if __name__ == '__main__':
    asyncio.run(main())
