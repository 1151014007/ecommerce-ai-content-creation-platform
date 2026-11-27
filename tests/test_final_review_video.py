import subprocess
from uuid import UUID, uuid4
from app.jobs.models import Job
from app.jobs.worker import run_once
from tests.test_video_resume import prepare


async def test_completed_video_recovers_download_without_resubmit_and_invalidates_composition(client, db, settings, seeded_user, monkeypatch, tmp_path):
    from app.features.video import service
    from app.features.works.models import WorkRevision
    runner, actor, job = await prepare(client, db, settings, seeded_user)
    lease = await runner.claim('original')
    a = await runner.begin_attempt(lease, 'video')
    completed = {'output': {'task_status': 'SUCCEEDED', 'video_url': 'https://result.aliyuncs.com/file'}}
    await runner.checkpoint(lease, a['id'], {'completed_response': completed}, task_id='paid-task')
    await runner.fail(lease, '下载暂时失败')
    state = await runner.get(actor, UUID(job['id']))
    assert state['can_recover_output']
    async with db.session() as s:
        j = await s.get(Job, UUID(job['id']))
        r = await s.get(WorkRevision, UUID(j.command['base_revision_id']))
        r.data = {**r.data, 'document': {'kind': 'timeline', 'shots': [{'id': str(i), 'asset_id': str(uuid4()), 'duration_ms': 1000} for i in range(2)],
            'video_asset_id': str(uuid4()), 'preview_asset_id': str(uuid4()), 'subtitle_asset_id': str(uuid4()), 'render_info': {'codec': 'h264'}}}
    await runner.recover_output(actor, UUID(job['id']))
    class Provider:
        async def poll_video(self, *args): raise AssertionError('Use completed response before polling')
        async def submit_video(self, *args): raise AssertionError('Never resubmit')
        async def close(self): pass
    monkeypatch.setattr(service, 'VideoProvider', lambda cfg: Provider())
    path = tmp_path / 'clip.mp4'
    subprocess.run([settings.ffmpeg_bin, '-v', 'error', '-f', 'lavfi', '-i', 'color=c=blue:s=64x64:d=0.4', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(path)], check=True, capture_output=True, timeout=30)
    async def download(*args, **kwargs): return path.read_bytes()
    monkeypatch.setattr(service, 'download_result', download)
    await run_once(runner)
    result = await runner.get(actor, UUID(job['id']))
    assert result['status'] == 'succeeded', result
    doc = (await client.get(f"/api/v1/works/revisions/{result['result']['proposed_revision_id']}")).json()['data']['document']
    assert len(doc['shots']) == 3 and doc['video_asset_id'] is None
    assert doc['preview_asset_id'] is None and doc['subtitle_asset_id'] is None and not doc.get('render_info')
    rid = result['result']['proposed_revision_id']
    r = (await client.get(f'/api/v1/works/revisions/{rid}')).json()
    assert (await client.post(f'/api/v1/works/revisions/{rid}/confirm', json={'content_hash': r['content_hash']})).status_code == 409
