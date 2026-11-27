import re
import asyncio
import hashlib
import tempfile
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

from sqlalchemy import select

from app.contracts import DomainError
from app.features.assets.service import save_bytes
from app.features.images.service import read_image
from app.features.video.schemas import ShotParams
from app.jobs.handlers import register, preflight
from app.jobs.models import Attempt
from app.providers.aliyun.video import VideoProvider
from app.providers.contracts import ProviderError
from app.providers.downloads import download_result
from app.providers.storage import TosTransport


@preflight('video.generate')
async def inspect_shot(db, cfg, actor, command):
    params = ShotParams.model_validate(command.params)
    a, image = await read_image(SimpleNamespace(db=db, cfg=cfg, actor=actor), params.asset_id)
    width, height = image.size
    if not (240 <= width <= 8000 and 240 <= height <= 8000) or max(width / height, height / width) > 8:
        raise DomainError(422, 'frame_dimensions', '首帧单边需要 240–8000 像素，长宽比不超过 8:1')
    if image.getchannel('A').getextrema()[0] < 255:
        raise DomainError(422, 'transparent_frame', '首帧不支持透明通道，请先合成商品背景并渲染')
    if params.ratio != 'adaptive':
        x, y = map(int, params.ratio.split(':'))
        if abs(width / height / (x / y) - 1) > .08:
            raise DomainError(422, 'frame_ratio', '首帧与目标比例不一致，请先完成图片比例适配')
    return {'requests': 1, 'seconds': params.duration, 'resolution': params.resolution,
            'ratio': params.ratio, 'source_sha256': a.sha256}


async def existing_attempt(ctx):
    async with ctx.db.session() as s:
        a = await s.scalar(select(Attempt).where(Attempt.job_id == ctx.lease.job_id, Attempt.step_key == 'video'))
        if a:
            return {'id': str(a.id), 'task_id': a.provider_task_id, 'request_id': a.provider_request_id,
                    'checkpoint': a.checkpoint}
    return None


@register('video.generate')
async def generate_shot(ctx, command, snapshot):
    params = ShotParams.model_validate(command.params)
    attempt = await existing_attempt(ctx)
    provider = VideoProvider(ctx.cfg)
    try:
        if not attempt or not attempt['task_id']:
            # A previous dispatched attempt without an ID is never safe to submit again.
            if attempt:
                raise ProviderError('上次视频提交结果未知，请核对供应商任务', uncertain=True)
            if not ctx.cfg.cloud_enabled or not ctx.cfg.dashscope_api_key.get_secret_value():
                raise DomainError(403, 'cloud_disabled', '云调用已关闭或密钥未配置')
            await inspect_shot(ctx.db, ctx.cfg, ctx.actor, command)
            asset, frame = await read_image(ctx, params.asset_id)
            if asset.sha256 != ctx.lease.plan.get('source_sha256'):
                raise DomainError(409, 'frame_changed', '输入首帧与预览不一致')
            transport = TosTransport(ctx.cfg)
            def rgb_png():
                out = BytesIO()
                frame.convert('RGB').save(out, 'PNG')
                return out.getvalue()
            data = await asyncio.to_thread(rgb_png)
            if len(data) > 20 * 1024**2:
                raise DomainError(422, 'frame_too_large', '标准化首帧超过 20 MiB，请先缩小图片')
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / 'first-frame.png'
                path.write_bytes(data)
                prepared = SimpleNamespace(id=asset.id, owner_id=asset.owner_id, mime='image/png',
                                            sha256=hashlib.sha256(data).hexdigest())
                key, url = await transport.share(prepared, path, transfer_id=ctx.lease.job_id)
            a = await ctx.runner.begin_attempt(ctx.lease, 'video')
            response = await provider.submit_video(url, params.prompt, params.duration, params.resolution, params.ratio)
            task_id = (response.get('output') or {}).get('task_id')
            if not isinstance(task_id, str) or not re.fullmatch(r'[A-Za-z0-9_-]{1,200}', task_id):
                raise ProviderError('供应商未返回可查询任务 ID，需要核对；不会重新提交', uncertain=True)
            await ctx.runner.wait_provider(ctx.lease, a['id'], task_id, response.get('request_id'),
                                            checkpoint={'transfer_key': key, 'poll_failures': 0})
            return None
        try:
            response = attempt['checkpoint'].get('completed_response') or await provider.poll_video(attempt['task_id'])
        except ProviderError:
            data = {**attempt['checkpoint'], 'poll_failures': attempt['checkpoint'].get('poll_failures', 0) + 1}
            if data['poll_failures'] >= 3:
                raise ProviderError('视频查询连续失败，任务 ID 已保留，可继续查询；预留额度未释放', uncertain=True) from None
            await ctx.runner.wait_provider(ctx.lease, attempt['id'], attempt['task_id'], checkpoint=data)
            return None
        output = response.get('output') or {}
        state = output.get('task_status')
        if state in {'PENDING', 'RUNNING'}:
            await ctx.runner.wait_provider(ctx.lease, attempt['id'], attempt['task_id'])
            return None
        if state in {'FAILED', 'CANCELED'}:
            raise ProviderError('供应商视频任务未完成；请核对用量后按需重新创建')
        if state != 'SUCCEEDED' or not output.get('video_url'):
            raise ProviderError('供应商任务已过期或状态未知，请人工核对', uncertain=True)
        # Preserve completed response before the download, allowing safe local recovery without a new submission.
        await ctx.runner.checkpoint(ctx.lease, attempt['id'], {**attempt['checkpoint'], 'completed_response': response},
            task_id=attempt['task_id'], request_id=attempt['request_id'])
        try:
            data = await download_result(output['video_url'])
        except DomainError:
            if not attempt['checkpoint'].get('completed_response'):
                raise
            # Recover an expired URL by querying only the existing paid task.
            fresh = await provider.poll_video(attempt['task_id'])
            fresh_output = fresh.get('output') or {}
            if fresh_output.get('task_status') != 'SUCCEEDED' or not fresh_output.get('video_url'):
                raise ProviderError('已完成任务的产物暂不可取回，请核对供应商记录', uncertain=True) from None
            response = fresh
            await ctx.runner.checkpoint(ctx.lease, attempt['id'], {**attempt['checkpoint'], 'completed_response': fresh},
                task_id=attempt['task_id'], request_id=attempt['request_id'])
            data = await download_result(fresh_output['video_url'])
        asset = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'generated-shot.mp4', data, 'video/mp4',
            'aliyun_video_generation', {'model': ctx.cfg.video_model, 'requested_resolution': params.resolution,
                                       'original_asset_id': str(params.asset_id)})
        shot = {'id': params.replace_shot_id or uuid4().hex, 'asset_id': asset['id'], 'source_in_ms': 0,
                'duration_ms': round(asset['duration'] * 1000), 'crop': 'contain', 'transition': 'cut',
                'native_width': asset['width'], 'native_height': asset['height'], 'origin': 'aliyun',
                'model': ctx.cfg.video_model, 'source_asset_id': str(params.asset_id), 'prompt': params.prompt}
        doc = deepcopy(snapshot['document'])
        shots = list(doc.get('shots') or [])
        if params.replace_shot_id:
            if not any(s['id'] == params.replace_shot_id for s in shots):
                raise DomainError(409, 'shot_missing', '需要替换的镜头已不存在；结果已作为素材保留')
            shots = [shot if s['id'] == params.replace_shot_id else s for s in shots]
        else:
            shots.append(shot)
        doc.update(kind='timeline' if doc.get('kind') == 'timeline' else 'shots', shots=shots,
                   video_asset_id=None, preview_asset_id=None, subtitle_asset_id=None, composition_required=True)
        doc.pop('render_info', None)
        key = attempt['checkpoint'].get('transfer_key')
        if key:
            try:
                await TosTransport(ctx.cfg).cleanup(key)
            except Exception:
                pass  # Cleanup failure is recorded by the transport, never exposes the signed URL.
        return {'document': doc, 'asset_ids': [str(params.asset_id), asset['id']],
                'usage': response.get('usage') or {'basis': 'credits_unmeasured'}}
    finally:
        await provider.close()
