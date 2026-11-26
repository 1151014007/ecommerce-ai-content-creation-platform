from datetime import datetime, timedelta, timezone
from io import BytesIO
from zipfile import ZipFile
from uuid import UUID

from app.features.assets.models import Asset
from app.features.assets.store import AssetStore


async def draft(client, expires=None):
    card = (await client.post('/api/v1/cards', json={'product_name': '随行杯', 'price_valid_until': expires,
        'facts': [{'id': 'capacity', 'name': '容量', 'value': '350ml', 'confirmed': True}]})).json()
    w = (await client.post('/api/v1/works', json={'title': '随行杯卖点', 'kind': 'copy', 'card_revision_id': card['id'],
        'document': {'blocks': [{'id': 'title', 'text': '随行杯 350ml', 'fact_refs': ['capacity'], 'type': 'heading'}]}})).json()
    return card, w


async def pack(client, w, key='export'):
    confirmed = await client.post(f"/api/v1/works/revisions/{w['id']}/confirm", json={'content_hash': w['content_hash']})
    assert confirmed.status_code == 200, confirmed.text
    return await client.post('/api/v1/exports', json={'revision_id': w['id'], 'selection': {'text': True, 'editable': True}},
                             headers={'Idempotency-Key': key})


async def test_confirm_is_exact_revision_and_package_has_safe_manifest(client):
    _, w = await draft(client)
    response = await pack(client, w)
    assert response.status_code == 201, response.text
    e = response.json()
    again = await client.post('/api/v1/exports', json={'revision_id': w['id'], 'selection': {'text': True, 'editable': True}}, headers={'Idempotency-Key': 'export'})
    assert again.json()['id'] == e['id']
    download = await client.get(f"/api/v1/exports/{e['id']}/download")
    assert download.status_code == 200
    with ZipFile(BytesIO(download.content)) as z:
        assert 'manifest.json' in z.namelist() and 'content.md' in z.namelist()
        assert all(not x.startswith(('/', '\\')) and '..' not in x.split('/') for x in z.namelist())
        assert b'350ml' in z.read('content.md') and b'Signature=' not in z.read('manifest.json')
    newer = (await client.put(f"/api/v1/works/{w['work_id']}", json={'expected_revision': 1, 'data': {**w['data'], 'title': '新稿'}})).json()
    result = await client.post('/api/v1/exports', json={'revision_id': newer['id'], 'selection': {}}, headers={'Idempotency-Key': 'new-unconfirmed'})
    assert result.status_code == 409


async def test_source_update_and_expiry_block_new_download(client):
    card, w = await draft(client, (datetime.now(timezone.utc)+timedelta(hours=1)).isoformat())
    e = (await pack(client, w)).json()
    changed = {**card['data'], 'price_valid_until': (datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat()}
    await client.put(f"/api/v1/cards/{card['card_id']}", json={'expected_revision': 1, 'data': changed})
    assert (await client.get(f"/api/v1/exports/{e['id']}/download")).status_code == 409
    expired_card, expired_work = await draft(client, (datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat())
    assert (await client.post(f"/api/v1/works/revisions/{expired_work['id']}/confirm", json={'content_hash': expired_work['content_hash']})).status_code == 409


async def test_missing_and_corrupt_assets_cannot_be_packaged(client, db, settings):
    from PIL import Image
    b = BytesIO()
    Image.new('RGB', (30, 30), 'white').save(b, 'PNG')
    a = (await client.post('/api/v1/assets', files={'file': ('image.png', b.getvalue(), 'image/png')})).json()
    w = (await client.post('/api/v1/works', json={'title': '商品图', 'kind': 'image', 'asset_ids': [a['id']],
        'document': {'preview_asset_id': a['id']}})).json()
    async with db.session() as s:
        row = await s.get(Asset, UUID(a['id']))
        path = AssetStore(settings.media_root).path(row.storage_key)
    path.write_bytes(b'corrupt')
    result = await client.post(f"/api/v1/works/revisions/{w['id']}/confirm", json={'content_hash': w['content_hash']})
    assert result.status_code == 409
    path.unlink()
    assert (await client.post(f"/api/v1/works/revisions/{w['id']}/confirm", json={'content_hash': w['content_hash']})).status_code == 409


async def test_modified_copy_cannot_hide_unsupported_claims(client):
    _, w = await draft(client)
    data = {**w['data'], 'document': {'blocks': [{'id': 'x', 'text': '容量999ml', 'fact_refs': ['capacity']}], 'grounding_issues': []}}
    w = (await client.put(f"/api/v1/works/{w['work_id']}", json={'expected_revision': 1, 'data': data})).json()
    response = await client.post(f"/api/v1/works/revisions/{w['id']}/confirm", json={'content_hash': w['content_hash']})
    assert response.status_code == 409


async def test_export_is_private_and_corrupt_package_rejected(client, db, settings):
    import pytest
    from app.contracts import Actor, DomainError
    from app.features.exports.models import Export
    from app.features.exports.service import download
    from app.models import User
    _, w = await draft(client)
    e = (await pack(client, w)).json()
    async with db.session() as s:
        other = User(username='foreign', password_hash='not-used')
        s.add(other)
        await s.flush()
        oid = other.id
        row = await s.get(Export, UUID(e['id']))
        path = AssetStore(settings.media_root).path(row.storage_key)
    with pytest.raises(DomainError) as exc:
        await download(db, settings, Actor(oid), UUID(e['id']))
    assert exc.value.status == 404
    path.write_bytes(b'corrupt zip')
    assert (await client.get(f"/api/v1/exports/{e['id']}/download")).status_code == 409
