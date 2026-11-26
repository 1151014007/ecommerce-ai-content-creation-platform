from io import BytesIO
from zipfile import ZipFile
from app.jobs.service import JobService
from app.jobs.worker import run_once
from tests.test_batch_variants import setup


async def test_batch_package_has_independent_version_manifests(client, db, settings):
    cmd = await setup(client, settings)
    q = (await client.post('/api/v1/batches/preview', json=cmd)).json()
    batch = (await client.post('/api/v1/batches', json={'command': cmd, 'quote_id': q['id']}, headers={'Idempotency-Key': 'batch-export'})).json()
    for _ in range(3):
        await run_once(JobService(db, settings))
    batch = (await client.get(f"/api/v1/batches/{batch['id']}")).json()
    hashes = {}
    for item in batch['items']:
        revision = (await client.get(f"/api/v1/works/revisions/{item['result']['proposed_revision_id']}")).json()
        hashes[item['id']] = revision['content_hash']
    result = await client.post(f"/api/v1/batches/{batch['id']}/export", json={'content_hashes': hashes})
    assert result.status_code == 200, result.text
    with ZipFile(BytesIO(result.content)) as outer:
        children = [n for n in outer.namelist() if n.endswith('.zip')]
        assert len(children) == 3 and 'manifest.json' in outer.namelist()
        for child in children:
            with ZipFile(BytesIO(outer.read(child))) as z:
                assert 'manifest.json' in z.namelist()
                assert any(n.endswith('.png') for n in z.namelist())
    hashes[batch['items'][0]['id']] = '0' * 64
    assert (await client.post(f"/api/v1/batches/{batch['id']}/export", json={'content_hashes': hashes})).status_code == 409
    listing = await client.get(f"/api/v1/batches?work_id={cmd['work_id']}")
    assert listing.status_code == 200 and listing.json()[0]['id'] == batch['id']
