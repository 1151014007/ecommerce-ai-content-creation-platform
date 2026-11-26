from uuid import uuid4

import httpx
import pytest
import pytest_asyncio
from argon2 import PasswordHasher
from asgi_lifespan import LifespanManager
from dotenv import dotenv_values
from sqlalchemy.schema import CreateSchema, DropSchema

from app.core.config import ROOT, Settings, get_settings
from app.core.db import Base, Database, assert_test_database
from app.models import User


@pytest.fixture(autouse=True)
def no_paid_network(monkeypatch):
    original = httpx.AsyncClient._send_single_request

    async def guarded(client, request):
        transport = client._transport_for_url(request.url)
        local = request.url.host in {"127.0.0.1", "localhost", "::1"}
        if isinstance(transport, httpx.AsyncHTTPTransport) and not local:
            raise RuntimeError("Paid external HTTP is disabled in automated tests")
        return await original(client, request)

    monkeypatch.setattr(httpx.AsyncClient, "_send_single_request", guarded)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest_asyncio.fixture
async def db():
    url = dotenv_values(ROOT / ".env").get("TEST_DATABASE_URL", "")
    assert_test_database(url)
    schema = "test_" + uuid4().hex
    database = Database(url, schema=schema)
    async with database.engine.begin() as conn:
        await conn.execute(CreateSchema(schema))
        await conn.run_sync(Base.metadata.create_all)
    yield database
    assert schema.startswith("test_") and len(schema) == 37
    async with database.engine.begin() as conn:
        await conn.execute(DropSchema(schema, cascade=True))
    await database.close()


@pytest.fixture
def settings(db, tmp_path):
    url = dotenv_values(ROOT / ".env")["TEST_DATABASE_URL"]
    return Settings(_env_file=None, DATABASE_URL=url, TEST_DATABASE_URL=url,
                    SESSION_SECRET="test-session-secret-that-is-over-32-characters",
                    MEDIA_ROOT=tmp_path / "media", CLOUD_ENABLED=False)


@pytest_asyncio.fixture
async def api_client(db, settings):
    from app.main import create_app

    app = create_app(settings=settings, database=db)
    async with LifespanManager(app):
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            yield client


@pytest_asyncio.fixture
async def seeded_user(db):
    user = User(username="editor", password_hash=PasswordHasher().hash("test-password-long"))
    async with db.session() as session:
        session.add(user)
        await session.flush()
    return user


@pytest_asyncio.fixture
async def client(api_client, seeded_user):
    await api_client.post('/api/v1/auth/login', json={"username": "editor", "password": "test-password-long"})
    api_client.headers['X-CSRF-Token'] = api_client.cookies['creator_csrf']
    return api_client
