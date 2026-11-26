from copy import deepcopy
from uuid import UUID

from app.contracts import Actor
from app.features.assets.service import save_bytes
from app.jobs.service import JobService
from app.jobs.worker import run_once
from tests.test_video_render import real_media  # noqa: F401


async def test_video_job_persists_mp4_cover_srt_and_editable_timeline(client, db, seeded_user, real_media):  # noqa: F811
    cfg, inputs, timeline = real_media
    actor = Actor(seeded_user.id)
    mapping = {}
    for key, media in inputs.items():
        a = await save_bytes(db, cfg, actor, media.path.name, media.path.read_bytes(), media.mime, 'self_created')
        mapping[key] = a['id']
    doc = deepcopy(timeline.model_dump(mode='json'))
    for shot in doc['shots']:
        shot['asset_id'] = mapping[shot['asset_id']]
    doc['voice']['asset_id'] = mapping[doc['voice']['asset_id']]
    if doc.get('music'):
        doc['music']['asset_id'] = mapping[doc['music']['asset_id']]
    work = (await client.post('/api/v1/works', json={'title': '商品成片', 'kind': 'video',
        'asset_ids': list(mapping.values()), 'document': doc})).json()
    command = {'operation': 'video.render', 'work_id': work['work_id'], 'base_revision_id': work['id'], 'params': {}}
    preview = await client.post('/api/v1/capabilities/video.render/preview', json=command)
    assert preview.status_code == 200, preview.text
    quote = preview.json()
    assert quote['metrics']['requests'] == 0
    job = (await client.post('/api/v1/capabilities/video.render/run', json={'command': command, 'quote_id': quote['id']},
                             headers={'Idempotency-Key': 'render-flow'})).json()
    runner = JobService(db, cfg)
    await run_once(runner)
    result = await runner.get(actor, UUID(job['id']))
    assert result['status'] == 'succeeded', result
    revision = (await client.get(f"/api/v1/works/revisions/{result['result']['proposed_revision_id']}")).json()
    rendered = revision['data']['document']
    assert rendered['render_info']['codec'] == 'h264' and rendered['render_info']['has_audio']
    for name in ['video_asset_id', 'preview_asset_id', 'subtitle_asset_id']:
        response = await client.get(f"/api/v1/assets/{rendered[name]}/content")
        assert response.status_code == 200 and response.content
    assert len(rendered['shots']) == 3 and rendered['voice']['asset_id'] == doc['voice']['asset_id']
