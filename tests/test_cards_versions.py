from uuid import UUID

from app.contracts import Actor


def card(sku='A'):
    return {'product_name': '随行杯', 'sku': sku, 'facts': [
        {'id': 'capacity', 'name': '容量', 'value': '350ml', 'confirmed': True, 'source': '包装标注'},
        {'id': 'guess', 'name': '材质', 'value': '316', 'confirmed': False, 'source': '模型识别'}],
        'asset_ids': []}


async def test_cards_are_versioned_with_conflicts_and_separate_sku(client):
    a = await client.post('/api/v1/cards', json=card())
    assert a.status_code == 201, a.text
    a = a.json()
    b = (await client.post('/api/v1/cards', json=card('B'))).json()
    assert a['card_id'] != b['card_id']
    update = await client.put(f"/api/v1/cards/{a['card_id']}", json={'expected_revision': 1, 'data': card('A-new')})
    assert update.status_code == 200
    assert update.json()['revision'] == 2
    stale = await client.put(f"/api/v1/cards/{a['card_id']}", json={'expected_revision': 1, 'data': card()})
    assert stale.status_code == 409
    old = await client.get(f"/api/v1/cards/revisions/{a['id']}")
    assert old.json()['data']['sku'] == 'A'
    assert (await client.get(f"/api/v1/cards/{b['card_id']}")).json()['data']['sku'] == 'B'


async def test_snapshot_immutable_and_old_result_becomes_candidate(client, db, seeded_user):
    a = (await client.post('/api/v1/cards', json=card())).json()
    response = await client.post('/api/v1/works', json={'title': '春日主图', 'kind': 'copy',
        'card_revision_id': a['id'], 'document': {'blocks': [{'id': 'one', 'text': 'old'}]}})
    assert response.status_code == 201, response.text
    w = response.json()
    updated = await client.put(f"/api/v1/works/{w['work_id']}", json={'expected_revision': 1,
        'data': {**w['data'], 'document': {'blocks': [{'id': 'one', 'text': 'edited'}]}}})
    assert updated.status_code == 200, updated.text
    from app.features.works.service import propose_result, get_snapshot
    actor = Actor(seeded_user.id)
    candidate = await propose_result(db, actor, UUID(w['id']), {'blocks': [{'id': 'one', 'text': 'generated'}]})
    assert candidate['candidate'] is True
    latest = (await client.get(f"/api/v1/works/{w['work_id']}")).json()
    assert latest['data']['document']['blocks'][0]['text'] == 'edited'
    snapshot = await get_snapshot(db, actor, UUID(w['id']))
    assert snapshot['card']['sku'] == 'A'
    assert [x['id'] for x in snapshot['confirmed_facts']] == ['capacity']
    restored = await client.post(f"/api/v1/works/{w['work_id']}/restore", json={'revision_id': w['id'], 'expected_revision': latest['head_revision']})
    assert restored.status_code == 200
    assert restored.json()['revision'] == 4
    assert restored.json()['data']['document']['blocks'][0]['text'] == 'old'
