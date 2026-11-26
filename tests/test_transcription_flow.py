from uuid import UUID

from dotenv import dotenv_values
from pydantic import SecretStr

from app.contracts import Actor, CapabilityCommand
from app.core.config import ROOT
from app.jobs.service import JobService
from app.jobs.worker import run_once
from tests.test_asr_segments import wav


async def test_transcript_job_actual_segments_edit_and_srt(client, db, settings, seeded_user, monkeypatch):
    cfg = dotenv_values(ROOT / '.env')
    settings.ffmpeg_bin, settings.ffprobe_bin = cfg['FFMPEG_BIN'], cfg['FFPROBE_BIN']
    calls = []
    class Provider:
        async def asr(self, audio):
            calls.append(audio)
            return {'output': {'text': '这是一段口播'}, 'usage': {'duration': 1}}
        async def close(self):
            pass
    monkeypatch.setattr('app.features.audio.service.AudioProvider', lambda cfg: Provider())
    asset = (await client.post('/api/v1/assets', files={'file': ('voice.wav', wav(), 'audio/wav')})).json()
    w = (await client.post('/api/v1/works', json={'title': '字幕', 'kind': 'audio', 'asset_ids': [asset['id']]})).json()
    c = CapabilityCommand(operation='audio.asr', work_id=w['work_id'], base_revision_id=w['id'], params={'asset_id': asset['id']})
    runner = JobService(db, settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': 1000, 'cloud_max_estimated_credits_per_job': 500}))
    actor = Actor(seeded_user.id)
    q = await runner.preview(actor, c)
    j = await runner.execute(actor, c, UUID(q['id']), 'asr-flow')
    await run_once(runner)
    detail = await runner.get(actor, UUID(j['id']))
    assert detail['status'] == 'succeeded', detail
    assert len(calls) == 2
    r = (await client.get(f"/api/v1/works/{w['work_id']}")).json()
    cues = r['data']['document']['cues']
    assert len(cues) == 2 and all(c['timing_source'] == 'segment' for c in cues)
    cues[0]['text'] = '已经修改的口播'
    edited = await client.put(f"/api/v1/audio/{r['id']}/cues", json={'expected_revision': r['head_revision'], 'cues': cues})
    assert edited.status_code == 200, edited.text
    srt = await client.get(f"/api/v1/audio/{edited.json()['id']}/srt")
    assert srt.status_code == 200 and '已经修改的口播' in srt.text and '-->' in srt.text
