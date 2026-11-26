import tempfile
from pathlib import Path

from app.contracts import DomainError
from app.features.assets.service import owned_asset, save_bytes
from app.features.assets.store import AssetStore
from app.features.works.service import get_snapshot
from app.features.video.timeline import RenderParams, TimelineDocument
from app.features.video.render import MediaInput, render_timeline
from app.jobs.handlers import register, preflight


async def prepare_timeline(db, cfg, actor, command, snapshot=None):
    snapshot = snapshot or await get_snapshot(db, actor, command.base_revision_id)
    params = RenderParams.model_validate(command.params)
    timeline = params.timeline or TimelineDocument.model_validate(snapshot['document'])
    if timeline.subtitle_review_required:
        raise DomainError(422, 'subtitles_need_review', '配音已变化，请重新导入对应字幕或手动校对后再渲染')
    ids = {s.asset_id for s in timeline.shots}
    ids.update(t.asset_id for t in [timeline.voice, timeline.music] if t)
    inputs, records = {}, {}
    async with db.session() as session:
        for aid in ids:
            asset = await owned_asset(session, actor, aid)
            path = AssetStore(cfg.media_root).path(asset.storage_key)
            if not path.is_file():
                raise DomainError(410, 'source_missing', '时间线引用的素材文件缺失')
            records[str(aid)] = asset
            inputs[str(aid)] = MediaInput(path=path, mime=asset.mime, width=asset.info.get('width'),
                height=asset.info.get('height'), duration_ms=round(asset.info.get('duration', 0) * 1000),
                has_audio=asset.info.get('has_audio', asset.mime.startswith('audio/')))
    if not timeline.mute and not (timeline.voice or timeline.music):
        raise DomainError(422, 'audio_choice_required', '请选择配音或音乐，或明确选择静音成片')
    for shot in timeline.shots:
        asset = records[str(shot.asset_id)]
        if not asset.mime.startswith(('image/', 'video/')):
            raise DomainError(422, 'shot_type', '镜头需要图片或视频素材')
        if asset.mime.startswith('video/') and shot.source_in_ms + shot.duration_ms > inputs[str(shot.asset_id)].duration_ms + 80:
            raise DomainError(422, 'shot_range', '镜头裁切超出源视频时长')
        shot.native_width, shot.native_height = asset.info.get('width'), asset.info.get('height')
        shot.origin = 'aliyun' if asset.source == 'aliyun_video_generation' else 'uploaded'
        shot.model = asset.info.get('model')
    for track in [timeline.voice, timeline.music]:
        if track and not timeline.mute:
            source = inputs[str(track.asset_id)]
            if not source.has_audio or track.source_in_ms >= (source.duration_ms or 0) or track.start_ms >= timeline.duration_ms:
                raise DomainError(422, 'track_range', '音轨不存在或时间范围无效')
    return timeline, inputs


@preflight('video.render')
async def inspect_render(db, cfg, actor, command):
    timeline, _ = await prepare_timeline(db, cfg, actor, command)
    return {'requests': 0, 'seconds': timeline.duration_ms / 1000,
            'canvas': {'width': timeline.canvas.width, 'height': timeline.canvas.height}, 'shots': len(timeline.shots)}


@register('video.render')
async def compose_video(ctx, command, snapshot):
    timeline, inputs = await prepare_timeline(ctx.db, ctx.cfg, ctx.actor, command, snapshot)
    root = ctx.cfg.media_root.resolve().parent / 'renders' / str(ctx.actor.user_id)
    root.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='encode-', dir=root) as temp:
        folder = Path(temp).resolve()
        if not folder.is_relative_to(root.resolve()):
            raise DomainError(422, 'render_path', '视频暂存目录无效')
        result = await render_timeline(timeline, inputs, ctx.cfg, folder,
                                      should_cancel=lambda: ctx.runner.cancellation_requested(ctx.lease))
        video = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'product-content.mp4', result.video_path.read_bytes(),
            'video/mp4', 'local_video_render', {'output_canvas': timeline.canvas.model_dump(),
            'audio_mode': 'silent' if timeline.mute else 'mixed', 'input_asset_ids': list(inputs)})
        cover = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'video-cover.png', result.cover_path.read_bytes(),
                                 'image/png', 'local_video_cover')
        subtitles = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'subtitles.srt', result.srt_path.read_bytes(),
                                     'application/x-subrip', 'local_subtitles')
    doc = timeline.model_dump(mode='json')
    doc.update(kind='timeline', video_asset_id=video['id'], preview_asset_id=cover['id'],
               subtitle_asset_id=subtitles['id'], render_info={'duration_ms': round(video['duration'] * 1000),
               'codec': video['codec'], 'has_audio': video['has_audio'], 'width': video['width'], 'height': video['height']})
    return {'document': doc, 'asset_ids': [*inputs.keys(), video['id'], cover['id'], subtitles['id']], 'usage': {}}
