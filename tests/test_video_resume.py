from datetime import timedelta
from io import BytesIO
import subprocess
from uuid import UUID

from dotenv import dotenv_values
from PIL import Image
from pydantic import SecretStr

from app.contracts import Actor, CapabilityCommand
from app.core.config import ROOT
from app.jobs.service import JobService, now
from app.jobs.worker import run_once
from app.jobs.models import Job


async def prepare(client, db, settings, seeded_user):
    cfg = dotenv_values(ROOT / '.env')
    settings.ffprobe_bin, settings.ffmpeg_bin = cfg['FFPROBE_BIN'], cfg['FFMPEG_BIN']
    buf = BytesIO()
    Image.new('RGB', (320, 320), '#c7c2bb').save(buf, 'PNG')
    a = (await client.post('/api/v1/assets', files={'file': ('frame.png', buf.getvalue(), 'image/png')})).json()
    w = (await client.post('/api/v1/works', json={'title': '商品镜头', 'kind': 'video', 'asset_ids': [a['id']]})).json()
    cmd = CapabilityCommand(operation='video.generate', work_id=w['work_id'], base_revision_id=w['id'],
        params={'asset_id': a['id'], 'prompt': '固定机位，轻微运镜', 'duration': 3, 'resolution': '480P'})
    runner = JobService(db, settings.model_copy(update={'cloud_enabled': True, 'dashscope_api_key': SecretStr('fake'),
        'cloud_daily_limit_credits': 1000, 'cloud_max_estimated_credits_per_job': 500}))
    q = await runner.preview(Actor(seeded_user.id), cmd)
    j = await runner.execute(Actor(seeded_user.id), cmd, UUID(q['id']), 'video-resume')
    return runner, Actor(seeded_user.id), j


async def test_resume_only_polls_and_saves_actual_video(client, db, settings, seeded_user, monkeypatch, tmp_path):
    from app.features.video import service
    calls = {'submit': 0, 'poll': 0, 'share': 0}
    class Provider:
        async def submit_video(self, *args):
            calls['submit'] += 1
            return {'output': {'task_id': 'provider-task', 'task_status': 'PENDING'}, 'request_id': 'trace'}
        async def poll_video(self, task_id):
            assert task_id == 'provider-task'
            calls['poll'] += 1
            return {'output': {'task_status': 'SUCCEEDED', 'video_url': 'https://result.aliyuncs.com/video.mp4'}, 'usage': {'video_count': 1}}
        async def close(self):
            pass
    class Transport:
        def __init__(self, cfg):
            pass
        async def share(self, *args, **kwargs):
            calls['share'] += 1
            return 'content-creator/development/test', 'https://private.volces.com/SIGNED'
        async def cleanup(self, key):
            pass
    runner, actor, j = await prepare(client, db, settings, seeded_user)
    video = tmp_path / 'output.mp4'
    subprocess.run([settings.ffmpeg_bin, '-v', 'error', '-f', 'lavfi', '-i', 'color=c=blue:s=64x64:d=0.4',
        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(video)], capture_output=True, timeout=30, check=True)
    async def download(*args, **kwargs):
        return video.read_bytes()
    monkeypatch.setattr(service, 'VideoProvider', lambda cfg: Provider())
    monkeypatch.setattr(service, 'TosTransport', Transport)
    monkeypatch.setattr(service, 'download_result', download)
    await run_once(runner)
    assert (await runner.get(actor, UUID(j['id'])))['status'] == 'waiting_provider'
    async with db.session() as s:
        (await s.get(Job, UUID(j['id']))).wake_at = now() - timedelta(seconds=1)
    await run_once(JobService(db, runner.cfg), 'new-process')
    result = await runner.get(actor, UUID(j['id']))
    assert result['status'] == 'succeeded', result
    assert calls == {'submit': 1, 'poll': 1, 'share': 1}
    assert 'SIGNED' not in str(result)
    r = (await client.get(f"/api/v1/works/revisions/{result['result']['proposed_revision_id']}")).json()
    assert r['data']['document']['shots'][0]['native_width'] == 64
