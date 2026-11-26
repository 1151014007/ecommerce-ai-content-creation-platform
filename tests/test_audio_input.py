async def test_invalid_voice_parameters_rejected_before_quote(client):
    w = (await client.post('/api/v1/works', json={'title': '配音', 'kind': 'audio'})).json()
    command = {'operation': 'audio.tts', 'work_id': w['work_id'], 'base_revision_id': w['id'],
               'params': {'text': 'x' * 601}}
    response = await client.post('/api/v1/capabilities/audio.tts/preview', json=command)
    assert response.status_code == 422


async def test_srt_without_an_audio_result_is_useful_error(client):
    w = (await client.post('/api/v1/works', json={'title': '还未配音', 'kind': 'audio'})).json()
    response = await client.get(f"/api/v1/audio/{w['id']}/srt")
    assert response.status_code == 422
