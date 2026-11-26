from io import BytesIO
from PIL import Image


async def test_vision_extract_retains_pending_facts_and_never_confirms(client, db, settings, monkeypatch):
    from pydantic import SecretStr
    from app.jobs.handlers import HANDLERS
    assert 'vision.extract' in HANDLERS
    from app.features.vision import service
    from app.jobs.worker import run_once
    from app.jobs.service import JobService
    class Provider:
        def __init__(self, cfg): pass
        async def text(self, messages, **kwargs):
            assert messages[1]['content'][1]['image_url']['url'].startswith('data:image/png;base64,')
            return {'choices': [{'message': {'content': '{"product_name":"随行杯","facts":[{"name":"颜色","value":"蓝色","confirmed":true}]}'}}]}
        async def close(self): pass
    monkeypatch.setattr(service, 'AliyunProvider', Provider)
    settings.cloud_enabled = True
    settings.dashscope_api_key = SecretStr('offline')
    settings.cloud_daily_limit_credits = 200
    settings.cloud_max_estimated_credits_per_job = 100
    b = BytesIO()
    Image.new('RGB', (256, 256), 'blue').save(b, 'PNG')
    a = (await client.post('/api/v1/assets', files={'file': ('product.png', b.getvalue(), 'image/png')})).json()
    w = (await client.post('/api/v1/works', json={'title': '识图资料', 'asset_ids': [a['id']]})).json()
    c = {'operation': 'vision.extract', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {'asset_id': a['id']}}
    q = (await client.post('/api/v1/capabilities/vision.extract/preview', json=c)).json()
    j = await client.post('/api/v1/capabilities/vision.extract/run', json={'command': c, 'quote_id': q['id']}, headers={'Idempotency-Key': 'vision'})
    await run_once(JobService(db, settings))
    result = (await client.get(f"/api/v1/jobs/{j.json()['id']}")).json()
    assert result['status'] == 'succeeded'
    d = (await client.get(f"/api/v1/works/{w['work_id']}")).json()['data']['document']
    assert d['vision_suggestions']['facts'][0]['confirmed'] is False
    assert d['vision_suggestions']['asset_id'] == a['id']
