"""Disposable localhost-only browser test host. No paid external HTTP permitted."""
import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from uuid import uuid4

import httpx
from argon2 import PasswordHasher
from fastapi import FastAPI
from sqlalchemy.schema import CreateSchema, DropSchema

from app.core.config import get_settings
from app.core.db import Base, Database, assert_test_database
from app.jobs.service import JobService
from app.jobs.worker import run_once
from app.main import create_app
from app.models import User


def create():
    cfg = get_settings()
    url = cfg.test_database_url
    assert_test_database(url)
    schema = 'test_' + uuid4().hex
    root = Path('.local/e2e').resolve() / schema
    cfg = cfg.model_copy(update={'database_url': url, 'media_root': root, 'cloud_enabled': False,
        'cloud_bulk_enabled': False, 'cors_origins': 'http://127.0.0.1:18093'})
    db = Database(url, schema)
    original = httpx.AsyncClient._send_single_request
    async def guarded(client, request):
        if request.url.host not in {'127.0.0.1', 'localhost', '::1'}:
            raise RuntimeError('External network disabled in browser tests')
        return await original(client, request)
    httpx.AsyncClient._send_single_request = guarded
    app = create_app(cfg, db)
    previous = app.router.lifespan_context
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        async with db.engine.begin() as c:
            await c.execute(CreateSchema(schema))
            await c.run_sync(Base.metadata.create_all)
        async with db.session() as s:
            s.add(User(username='browser-test', password_hash=PasswordHasher().hash('isolated-browser-password')))
        async def work():
            while True:
                if not await run_once(JobService(db, cfg), 'browser-test-worker'):
                    await asyncio.sleep(.1)
        task = asyncio.create_task(work())
        try:
            async with previous(application):
                yield
        finally:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
            assert schema.startswith('test_') and len(schema) == 37
            async with db.engine.begin() as c:
                await c.execute(DropSchema(schema, cascade=True))
            await db.close()
            httpx.AsyncClient._send_single_request = original
    app.router.lifespan_context = lifespan
    return app


if __name__ == '__main__':
    import uvicorn
    uvicorn.run(create(), host='127.0.0.1', port=18013, log_level='warning')
