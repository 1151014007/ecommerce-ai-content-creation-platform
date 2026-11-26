async def test_templates_are_private_versioned_and_reject_secrets(client, db):
    response = await client.post('/api/v1/templates', json={'name': '品牌主图', 'kind': 'image',
        'document': {'canvas': {'width': 1080, 'height': 1080}, 'text_layers': []}, 'brand_recipe': {'tone': '自然'}})
    assert response.status_code == 201, response.text
    t = response.json()
    updated = await client.put(f"/api/v1/templates/{t['id']}", json={'name': '新版主图', 'kind': 'image',
        'document': t['document'], 'brand_recipe': {}, 'expected_revision': 1})
    assert updated.status_code == 200 and updated.json()['revision'] == 2
    stale = await client.put(f"/api/v1/templates/{t['id']}", json={'name': '旧覆盖', 'kind': 'image',
        'document': t['document'], 'brand_recipe': {}, 'expected_revision': 1})
    assert stale.status_code == 409
    bad = await client.post('/api/v1/templates', json={'name': '不安全配置', 'kind': 'image',
        'document': {'api_key': 'never-store-this'}, 'brand_recipe': {}})
    assert bad.status_code == 422
    signed = await client.post('/api/v1/templates', json={'name': '临时链接', 'kind': 'image',
        'document': {'image': 'https://bucket.volces.com/a?X-Tos-Signature=private'}, 'brand_recipe': {}})
    assert signed.status_code == 422


async def test_template_rebinds_product_card_and_foreground(client):
    a = (await client.post('/api/v1/cards', json={'product_name': '旧随行杯', 'sku': 'A', 'facts': []})).json()
    b = (await client.post('/api/v1/cards', json={'product_name': '新咖啡杯', 'sku': 'B', 'facts': []})).json()
    original = (await client.post('/api/v1/works', json={'title': '旧主图', 'kind': 'image', 'card_revision_id': a['id'],
        'document': {'canvas': {'width': 1080, 'height': 1080}, 'text_layers': [
            {'id': 'title', 'text': '旧随行杯', 'x': 20, 'y': 20, 'width': 900, 'font_size': 60, 'color': '#333333'}]}})).json()
    template = await client.post('/api/v1/templates/from-work', json={'revision_id': original['id'], 'name': '商品主图配方'})
    assert template.status_code == 201, template.text
    target = (await client.post('/api/v1/works', json={'title': '新主图', 'kind': 'image', 'card_revision_id': b['id']})).json()
    applied = await client.post(f"/api/v1/templates/{template.json()['id']}/apply", json={
        'base_revision_id': target['id'], 'expected_revision': 1})
    assert applied.status_code == 200, applied.text
    assert applied.json()['data']['document']['text_layers'][0]['text'] == '新咖啡杯'
