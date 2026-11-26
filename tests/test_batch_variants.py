from copy import deepcopy
from io import BytesIO

from dotenv import dotenv_values
from PIL import Image

from app.core.config import ROOT
from app.contracts import DomainError


async def setup(client, settings):
    settings.chinese_font_path = dotenv_values(ROOT / '.env')['CHINESE_FONT_PATH']
    buf = BytesIO()
    Image.new('RGBA', (100, 160), '#aa8877').save(buf, 'PNG')
    image = (await client.post('/api/v1/assets', files={'file': ('product.png', buf.getvalue(), 'image/png')})).json()
    card = (await client.post('/api/v1/cards', json={'product_name': '随行杯', 'facts': []})).json()
    doc = {'canvas': {'width': 320, 'height': 400, 'color': '#ffffff'}, 'foreground_asset_id': image['id'],
        'transform': {'x': 110, 'y': 130, 'width': 100, 'height': 200}, 'text_layers': [
            {'id': 'title', 'text': '随行杯', 'x': 20, 'y': 30, 'width': 280, 'font_size': 26, 'color': '#333333'}]}
    work = (await client.post('/api/v1/works', json={'title': '上新配图', 'kind': 'image', 'card_revision_id': card['id'],
        'asset_ids': [image['id']], 'document': doc})).json()
    variants = []
    for name, color in [('暖白', '#f3eee7'), ('鼠尾草', '#e3ece2'), ('石墨', '#333540')]:
        layout = deepcopy(doc)
        layout['canvas']['color'] = color
        variants.append({'name': name, 'operation': 'image.compose', 'params': {'layout': layout}})
    return {'work_id': work['work_id'], 'base_revision_id': work['id'], 'card_revision_id': card['id'], 'variants': variants}


async def test_three_real_variants_retry_only_failed_and_keep_success_hashes(client, db, settings, monkeypatch):
    from app.jobs.worker import run_once
    from app.jobs.service import JobService
    from app.jobs.handlers import HANDLERS
    command = await setup(client, settings)
    quote = await client.post('/api/v1/batches/preview', json=command)
    assert quote.status_code == 200, quote.text
    started = await client.post('/api/v1/batches', json={'command': command, 'quote_id': quote.json()['id']},
                                headers={'Idempotency-Key': 'variants'})
    assert started.status_code == 202, started.text
    again = await client.post('/api/v1/batches', json={'command': command, 'quote_id': quote.json()['id']},
                              headers={'Idempotency-Key': 'variants'})
    assert again.json()['id'] == started.json()['id']
    real = HANDLERS['image.compose']
    async def faulty(ctx, cmd, snapshot):
        if cmd.params['layout']['canvas']['color'] == '#e3ece2':
            raise DomainError(422, 'injected_failure', '受控失败')
        return await real(ctx, cmd, snapshot)
    monkeypatch.setitem(HANDLERS, 'image.compose', faulty)
    runner = JobService(db, settings)
    for _ in range(3):
        await run_once(runner)
    batch = (await client.get(f"/api/v1/batches/{started.json()['id']}")).json()
    assert batch['status'] == 'partial_failed'
    successes = {i['id']: i['result'] for i in batch['items'] if i['status'] == 'succeeded'}
    failed = next(i for i in batch['items'] if i['status'] == 'failed')
    monkeypatch.setitem(HANDLERS, 'image.compose', real)
    retried = await client.post(f"/api/v1/batches/{batch['id']}/retry", json={'item_ids': [failed['id']]})
    assert retried.status_code == 202, retried.text
    await run_once(runner)
    final = (await client.get(f"/api/v1/batches/{batch['id']}")).json()
    assert final['status'] == 'succeeded'
    assert all(i['result'] == successes[i['id']] for i in final['items'] if i['id'] in successes)
    for i in final['items']:
        content = await client.get(f"/api/v1/assets/{i['result']['asset_ids'][0]}/content")
        assert Image.open(BytesIO(content.content)).size == (320, 400)


async def test_four_variants_and_sku_mix_rejected(client, settings):
    c = await setup(client, settings)
    c['variants'].append(deepcopy(c['variants'][0]))
    assert (await client.post('/api/v1/batches/preview', json=c)).status_code == 422
    c['variants'].pop()
    other = (await client.post('/api/v1/cards', json={'product_name': '另一款', 'sku': 'B'})).json()
    c['card_revision_id'] = other['id']
    assert (await client.post('/api/v1/batches/preview', json=c)).status_code == 409


async def test_cloud_batch_stays_disabled(client, settings):
    c = await setup(client, settings)
    c['variants'] = [{'name': '文案', 'operation': 'copy.generate', 'params': {'kind': 'title'}}]
    q = await client.post('/api/v1/batches/preview', json=c)
    assert q.status_code == 200
    result = await client.post('/api/v1/batches', json={'command': c, 'quote_id': q.json()['id']}, headers={'Idempotency-Key': 'cloud-disabled'})
    assert result.status_code == 403
