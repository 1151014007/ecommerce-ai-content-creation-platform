from io import BytesIO

from PIL import Image


def png():
    out = BytesIO()
    Image.new('RGBA', (20, 30), '#d4caab').save(out, 'PNG')
    return out.getvalue()


async def test_upload_real_image_and_no_anonymous_read(client, settings):
    response = await client.post('/api/v1/assets', files={'file': ('product.png', png(), 'image/png')},
                                 data={'source': 'self_created'})
    assert response.status_code == 201, response.text
    asset = response.json()
    assert asset['width'] == 20 and asset['height'] == 30 and len(asset['sha256']) == 64
    assert 'path' not in asset
    result = await client.get(f"/api/v1/assets/{asset['id']}/content")
    assert result.content == png()
    assert 'private' in result.headers['cache-control']
    client.cookies.clear()
    assert (await client.get(f"/api/v1/assets/{asset['id']}/content")).status_code == 401


async def test_fake_mime_and_oversized_are_rejected(client):
    fake = await client.post('/api/v1/assets', files={'file': ('bad.png', b'not an image', 'image/png')})
    assert fake.status_code == 422
    wrong = await client.post('/api/v1/assets', files={'file': ('bad.jpg', png(), 'image/jpeg')})
    assert wrong.status_code == 422
    huge = await client.post('/api/v1/assets', files={'file': ('big.png', b'a' * (20 * 1024**2 + 1), 'image/png')})
    assert huge.status_code == 413


async def test_foreign_asset_is_private(client, db):
    from argon2 import PasswordHasher
    from app.models import User
    asset = (await client.post('/api/v1/assets', files={'file': ('p.png', png(), 'image/png')})).json()
    async with db.session() as session:
        session.add(User(username='other', password_hash=PasswordHasher().hash('other-long-password')))
    await client.post('/api/v1/auth/login', json={'username': 'other', 'password': 'other-long-password'})
    assert (await client.get(f"/api/v1/assets/{asset['id']}/content")).status_code == 404


async def test_pixel_bomb_is_rejected(client, monkeypatch):
    monkeypatch.setattr(Image, 'MAX_IMAGE_PIXELS', 200)
    result = await client.post('/api/v1/assets', files={'file': ('p.png', png(), 'image/png')})
    assert result.status_code == 422
