import json
from io import BytesIO
from uuid import UUID

from dotenv import dotenv_values
from PIL import Image
from pydantic import SecretStr

from app.contracts import Actor, CapabilityCommand
from app.core.config import ROOT
from app.jobs.service import JobService
from app.jobs.worker import run_once


async def test_translated_copy_has_a_new_parented_version_and_download(client, db, settings, seeded_user, monkeypatch):
    class Provider:
        async def text(self, messages):
            rows = json.loads(messages[-1]['content'])['fields']
            return {'choices': [{'message': {'content': json.dumps({'fields': {r['id']: r['text'].replace('容量', 'Capacity') for r in rows}})}}]}
        async def close(self):
            pass
    monkeypatch.setattr('app.features.adapt.service.get_provider', lambda cfg: Provider())
    w = (await client.post('/api/v1/works', json={'title': '中英文文案', 'document': {'kind': 'detail',
        'blocks': [{'id': 'one', 'type': 'paragraph', 'text': '容量350ml', 'fact_refs': []}]}})).json()
    actor = Actor(seeded_user.id)
    runner = JobService(db, settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_max_estimated_credits_per_job': 500, 'cloud_daily_limit_credits': 1000}))
    cmd = CapabilityCommand(operation='adapt.translate', work_id=w['work_id'], base_revision_id=w['id'], params={'language': 'en'})
    q = await runner.preview(actor, cmd)
    job = await runner.execute(actor, cmd, UUID(q['id']), 'translate')
    await run_once(runner)
    j = await runner.get(actor, UUID(job['id']))
    assert j['status'] == 'succeeded', j
    rid = j['result']['proposed_revision_id']
    translated = (await client.get(f'/api/v1/works/revisions/{rid}')).json()
    assert translated['parent_id'] == w['id']
    assert 'Capacity350ml' in (await client.get(f'/api/v1/copy/{rid}/download')).text
    assert (await client.get(f"/api/v1/works/revisions/{w['id']}")).json()['data']['document']['blocks'][0]['text'] == '容量350ml'


async def test_two_ratio_versions_are_real_private_pngs(client, db, settings, seeded_user):
    cfg = dotenv_values(ROOT / '.env')
    settings.chinese_font_path = cfg['CHINESE_FONT_PATH']
    buf = BytesIO()
    Image.new('RGBA', (100, 160), '#d8b48c').save(buf, 'PNG')
    a = (await client.post('/api/v1/assets', files={'file': ('product.png', buf.getvalue(), 'image/png')})).json()
    w = (await client.post('/api/v1/works', json={'title': '比例物料', 'kind': 'image', 'asset_ids': [a['id']],
        'document': {'canvas': {'width': 1080, 'height': 1080}, 'foreground_asset_id': a['id'],
        'transform': {'x': 180, 'y': 200, 'width': 720, 'height': 750}, 'text_layers': []}})).json()
    actor, runner = Actor(seeded_user.id), JobService(db, settings)
    for ratio, height in [('3:4', 1440), ('9:16', 1920)]:
        c = CapabilityCommand(operation='adapt.resize', work_id=w['work_id'], base_revision_id=w['id'], params={'ratio': ratio})
        q = await runner.preview(actor, c)
        j = await runner.execute(actor, c, UUID(q['id']), ratio)
        await run_once(runner)
        result = await runner.get(actor, UUID(j['id']))
        assert result['status'] == 'succeeded', result
        data = (await client.get(f"/api/v1/assets/{result['result']['asset_ids'][0]}/content")).content
        assert Image.open(BytesIO(data)).size == (1080, height)
