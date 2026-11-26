from argon2 import PasswordHasher
from sqlalchemy import select

from app.models import User


async def test_anonymous_me(api_client):
    assert (await api_client.get('/api/v1/auth/me')).status_code == 401


async def test_login_me_logout_and_csrf(api_client, seeded_user):
    result = await api_client.post('/api/v1/auth/login', json={"username": "editor", "password": "test-password-long"})
    assert result.status_code == 200
    assert result.json()["username"] == "editor"
    assert "HttpOnly" in result.headers.get_list("set-cookie")[0]
    assert (await api_client.get('/api/v1/auth/me')).json()["id"] == str(seeded_user.id)
    assert (await api_client.post('/api/v1/auth/logout')).status_code == 403
    token = api_client.cookies["creator_csrf"]
    assert (await api_client.post('/api/v1/auth/logout', headers={"X-CSRF-Token": token})).status_code == 204
    assert (await api_client.get('/api/v1/auth/me')).status_code == 401


async def test_invalid_login_and_closed_registration(api_client, seeded_user):
    a = await api_client.post('/api/v1/auth/login', json={"username": "editor", "password": "wrong"})
    b = await api_client.post('/api/v1/auth/login', json={"username": "nobody", "password": "wrong"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()
    assert (await api_client.post('/api/v1/auth/register', json={})).status_code == 403


async def test_bootstrap_twice_preserves_password(db):
    from scripts.bootstrap import ensure_admin

    assert await ensure_admin(db, "owner", "first-long-password") is True
    assert await ensure_admin(db, "owner", "different-password") is False
    async with db.session() as session:
        user = await session.scalar(select(User).where(User.username == "owner"))
        assert PasswordHasher().verify(user.password_hash, "first-long-password")


async def test_validation_never_echoes_password(api_client):
    secret = 'a' * 1025
    response = await api_client.post('/api/v1/auth/login', json={"username": "editor", "password": secret})
    assert response.status_code == 422
    assert secret not in response.text
