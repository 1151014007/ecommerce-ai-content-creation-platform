from io import BytesIO

from dotenv import dotenv_values
from app.core.config import ROOT
from app.contracts import Actor, CapabilityCommand
from tests.test_asr_segments import wav


async def test_tts_cues_follow_decoded_audio_and_asr_quote_counts_segments(client, db, settings, seeded_user, monkeypatch):
    from app.features.audio.service import synthesize
    cfg = dotenv_values(ROOT / '.env')
    settings.ffmpeg_bin, settings.ffprobe_bin = cfg['FFMPEG_BIN'], cfg['FFPROBE_BIN']
    output = wav()
    class FakeProvider:
        async def tts(self, text, voice):
            return {'output': {'audio': {'url': 'https://test.aliyuncs.com/voice.wav'}}, 'usage': {'characters': len(text)}}
        async def close(self):
            pass
    async def fake_download(*args, **kwargs):
        return output
    monkeypatch.setattr('app.features.audio.service.AudioProvider', lambda cfg: FakeProvider())
    monkeypatch.setattr('app.features.audio.service.download_result', fake_download)
    class Context:
        cfg = settings
        actor = Actor(seeded_user.id)
        async def external(self, key, action):
            return await action()
    ctx = Context()
    ctx.db = db
    cmd = CapabilityCommand(operation='audio.tts', work_id='00000000-0000-0000-0000-000000000001',
        base_revision_id='00000000-0000-0000-0000-000000000002', params={'text': '轻装出发', 'voice': 'longanlingxin'})
    result = await synthesize(ctx, cmd, {})
    assert result['document']['duration_ms'] == 3000
    assert result['document']['cues'][0]['end_ms'] == 3000
    assert result['document']['cues'][0]['timing_source'] == 'tts_audio'
    a = await client.post('/api/v1/assets', files={'file': ('voice.wav', BytesIO(output), 'audio/wav')})
    w = (await client.post('/api/v1/works', json={'title': '转写', 'kind': 'audio', 'asset_ids': [a.json()['id']]})).json()
    command = {'operation': 'audio.asr', 'work_id': w['work_id'], 'base_revision_id': w['id'], 'params': {'asset_id': a.json()['id']}}
    quote = await client.post('/api/v1/capabilities/audio.asr/preview', json=command)
    assert quote.status_code == 200, quote.text
    assert quote.json()['metrics']['requests'] == 2
    assert len(quote.json()['metrics']['segments']) == 2
