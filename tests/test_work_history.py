async def test_history_retains_parent_and_candidate_can_be_adopted(client):
    w = (await client.post('/api/v1/works', json={'title': '第一版', 'kind': 'copy'})).json()
    changed = (await client.put(f"/api/v1/works/{w['work_id']}", json={'expected_revision': 1, 'data': {'title': '第二版', 'kind': 'copy'}})).json()
    restored = await client.post(f"/api/v1/works/{w['work_id']}/restore", json={'expected_revision': 2, 'revision_id': w['id']})
    assert restored.json()['parent_id'] == changed['id']
    rows = (await client.get(f"/api/v1/works/{w['work_id']}/revisions")).json()
    assert len(rows) == 3 and rows[-1]['data']['title'] == '第一版'
