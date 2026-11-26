import asyncio
import base64
import tempfile
import wave
from copy import deepcopy
from pathlib import Path
from uuid import UUID, uuid4

from app.contracts import DomainError
from app.features.assets.service import owned_asset, save_bytes
from app.features.assets.store import AssetStore
from app.features.audio.schemas import AudioParams, SubtitleCue
from app.features.audio.segmentation import normalize, speech_segments, join_wavs
from app.features.audio.subtitles import asr_cues, deduplicate, retime
from app.jobs.handlers import register, preflight
from app.providers.aliyun.audio import AudioProvider
from app.providers.contracts import ProviderError
from app.providers.downloads import download_result

VOICES = [{'id': 'longanlingxin', 'name': '龙安灵心 · 温暖女声'},
          {'id': 'longanlufeng', 'name': '龙安鲁风 · 明亮男声'},
          {'id': 'longanhuan_v3.6', 'name': '龙安欢 · 套餐示例音色'}]


async def source_audio(db, cfg, actor, aid):
    if not aid:
        raise DomainError(422, 'audio_required', '请选择音频或带有音轨的视频')
    async with db.session() as s:
        a = await owned_asset(s, actor, aid)
        if not a.mime.startswith(('audio/', 'video/')):
            raise DomainError(422, 'audio_required', '素材不包含可转写的音视频')
        return a, AssetStore(cfg.media_root).path(a.storage_key)


def duration_ms(path):
    with wave.open(str(path), 'rb') as f:
        return round(f.getnframes() / f.getframerate() * 1000)


@preflight('audio.asr')
async def inspect_transcription(db, cfg, actor, command):
    params = AudioParams.model_validate(command.params)
    asset, path = await source_audio(db, cfg, actor, params.asset_id)
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp) / 'audio.wav'
        await asyncio.to_thread(normalize, path, target, cfg.ffmpeg_bin)
        segments = await asyncio.to_thread(speech_segments, target)
    if not segments:
        raise DomainError(422, 'audio_silent', '未检测到有效音量的片段，请检查音轨或音量')
    if len(segments) > 6:
        raise DomainError(422, 'too_many_segments', '音频分段超过 6 段，请先截取需要转写的部分')
    return {'requests': len(segments), 'seconds': asset.info['duration'], 'source_sha256': asset.sha256,
            'segments': [{'start_ms': s.start_ms, 'end_ms': s.end_ms} for s in segments]}


@preflight('audio.tts')
async def inspect_voice(db, cfg, actor, command):
    params = AudioParams.model_validate(command.params)
    pieces = params.segments or [params.text]
    if not all(s.strip() for s in pieces):
        raise DomainError(422, 'text_required', '请输入需要配音的文字')
    if params.voice and params.voice not in {v['id'] for v in VOICES} | {cfg.tts_voice}:
        raise DomainError(422, 'voice_unsupported', '请选择已配置的预置音色')
    return {'requests': len(pieces), 'characters': sum(map(len, pieces)), 'seconds': None}


@register('audio.tts')
async def synthesize(ctx, command, snapshot):
    params = AudioParams.model_validate(command.params)
    await inspect_voice(ctx.db, ctx.cfg, ctx.actor, command)
    provider = AudioProvider(ctx.cfg)
    cues, ids, usage, offset = [], [], [], 0
    try:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            pieces = []
            for i, text in enumerate(params.segments or [params.text]):
                response = await ctx.external(f'tts-{i}', lambda text=text: provider.tts(text, params.voice or ctx.cfg.tts_voice))
                try:
                    url = response['output']['audio']['url']
                except (KeyError, TypeError):
                    raise ProviderError('语音服务未返回可下载音频') from None
                data = await download_result(url, max_bytes=25 * 1024**2)
                source, target = root / f'source-{i}.mp3', root / f'part-{i}.wav'
                source.write_bytes(data)
                await asyncio.to_thread(normalize, source, target, ctx.cfg.ffmpeg_bin, params.speed)
                length = duration_ms(target)
                if length <= 0 or offset + length > 120000:
                    raise DomainError(422, 'voice_duration', '配音为空或总时长超过 120 秒')
                a = await save_bytes(ctx.db, ctx.cfg, ctx.actor, f'voice-part-{i + 1}.wav', target.read_bytes(), 'audio/wav',
                                      'aliyun_tts', {'model': ctx.cfg.tts_model})
                ids.append(a['id'])
                cues.append(SubtitleCue(id=uuid4().hex, start_ms=offset, end_ms=offset + length, text=text,
                                         timing_source='tts_audio'))
                offset += length
                pieces.append(target)
                usage.append(response.get('usage') or {})
            combined = root / 'voice.wav'
            await asyncio.to_thread(join_wavs, pieces, combined)
            a = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'voice.wav', combined.read_bytes(), 'audio/wav', 'aliyun_tts',
                                  {'model': ctx.cfg.tts_model, 'voice': params.voice or ctx.cfg.tts_voice, 'speed': params.speed})
            ids.append(a['id'])
        return {'document': {'kind': 'voice', 'language': (snapshot.get('document') or {}).get('language', 'zh-CN'),
            'audio_asset_id': a['id'], 'duration_ms': offset,
            'text': '\n'.join(params.segments or [params.text]), 'voice': params.voice or ctx.cfg.tts_voice,
            'speed': params.speed, 'cues': [c.model_dump() for c in cues], 'parts': ids[:-1]}, 'asset_ids': ids,
            'usage': {'parts': usage, 'basis': 'credits_unmeasured'}}
    finally:
        await provider.close()


@register('audio.asr')
async def transcribe(ctx, command, snapshot):
    params = AudioParams.model_validate(command.params)
    asset, source = await source_audio(ctx.db, ctx.cfg, ctx.actor, params.asset_id)
    plan = ctx.lease.plan
    if plan.get('source_sha256') != asset.sha256:
        raise DomainError(409, 'audio_changed', '转写输入与预览不一致，请重新预览')
    provider = AudioProvider(ctx.cfg)
    cues, usage = [], []
    try:
        with tempfile.TemporaryDirectory() as temp:
            target = Path(temp) / 'audio.wav'
            await asyncio.to_thread(normalize, source, target, ctx.cfg.ffmpeg_bin)
            segments = await asyncio.to_thread(speech_segments, target)
            if [{'start_ms': s.start_ms, 'end_ms': s.end_ms} for s in segments] != plan['segments']:
                raise DomainError(409, 'audio_changed', '音频分段与预览不一致，请重新预览')
            for i, segment in enumerate(segments):
                audio = 'data:audio/wav;base64,' + base64.b64encode(segment.wav).decode()
                response = await ctx.external(f'asr-{i}', lambda audio=audio: provider.asr(audio))
                cues.extend(asr_cues(response, segment.start_ms, segment.end_ms))
                usage.append(response.get('usage') or {})
            normalized = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'transcribed-audio.wav', target.read_bytes(),
                                          'audio/wav', 'normalized_audio', {'original_asset_id': str(asset.id)})
            length = duration_ms(target)
        cues = deduplicate(cues)
        if not cues:
            raise DomainError(422, 'no_transcript', '未识别到可用文字；已保存调用记录，不会自动重试')
        return {'document': {'kind': 'transcript', 'audio_asset_id': normalized['id'], 'source_asset_id': str(asset.id),
            'duration_ms': length, 'text': '\n'.join(c.text for c in cues), 'cues': [c.model_dump() for c in cues]},
            'asset_ids': [str(asset.id), normalized['id']], 'usage': {'segments': usage, 'basis': 'credits_unmeasured'}}
    finally:
        await provider.close()


@register('audio.adjust')
async def adjust(ctx, command, snapshot):
    params = AudioParams.model_validate(command.params)
    doc = deepcopy(snapshot['document'])
    aid = params.asset_id or (UUID(doc['audio_asset_id']) if doc.get('audio_asset_id') else None)
    asset, source = await source_audio(ctx.db, ctx.cfg, ctx.actor, aid)
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp) / 'adjusted.wav'
        await asyncio.to_thread(normalize, source, target, ctx.cfg.ffmpeg_bin, params.speed)
        length = duration_ms(target)
        a = await save_bytes(ctx.db, ctx.cfg, ctx.actor, 'voice-adjusted.wav', target.read_bytes(), 'audio/wav', 'local_audio_adjust')
    old = round(asset.info['duration'] * 1000)
    doc.update(audio_asset_id=a['id'], duration_ms=length, cues=[c.model_dump() for c in retime(
        [SubtitleCue.model_validate(c) for c in doc.get('cues', [])], old, length)], speed=params.speed)
    return {'document': doc, 'asset_ids': [str(aid), a['id']], 'usage': {}}
