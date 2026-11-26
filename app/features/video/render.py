import asyncio
import os
import signal
import subprocess
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

from app.contracts import DomainError
from app.features.audio.subtitles import to_srt, validate_cues
from app.features.images.compositor import wrap_text


@dataclass
class MediaInput:
    path: Path
    mime: str
    width: int | None = None
    height: int | None = None
    duration_ms: int | None = None
    has_audio: bool = False


@dataclass
class RenderedVideo:
    video_path: Path
    cover_path: Path
    srt_path: Path


async def no_cancel():
    return False


async def terminate(proc):
    if proc.returncode is not None:
        return
    if os.name == 'nt':
        killer = await asyncio.create_subprocess_exec('taskkill.exe', '/PID', str(proc.pid), '/T', '/F',
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            await asyncio.wait_for(killer.wait(), 5)
        except asyncio.TimeoutError:
            killer.kill()
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    if proc.returncode is None:
        try:
            proc.kill()
        except ProcessLookupError:
            pass
    await proc.wait()


async def run_process(args, timeout=300, should_cancel=no_cancel, on_start=None, cwd=None):
    options = {'creationflags': subprocess.CREATE_NO_WINDOW | subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == 'nt' else {'start_new_session': True}
    try:
        proc = await asyncio.create_subprocess_exec(*map(str, args), cwd=cwd, stdin=asyncio.subprocess.DEVNULL,
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE, **options)
    except OSError:
        raise DomainError(503, 'encoder_missing', '无法启动媒体工具，请检查 FFmpeg 配置') from None
    if on_start:
        on_start(proc)
    communication = asyncio.create_task(proc.communicate())
    deadline = asyncio.get_running_loop().time() + timeout
    try:
        while not communication.done():
            if await should_cancel():
                raise DomainError(409, 'job_cancelled', '本地编码已停止')
            if asyncio.get_running_loop().time() >= deadline:
                raise DomainError(422, 'encode_timeout', '视频编码超时，暂存会清理；可缩短内容后重试')
            await asyncio.sleep(.1)
        await communication
        if proc.returncode:
            raise DomainError(422, 'encode_failed', '媒体编码失败，请检查素材、音轨和编码器支持')
    finally:
        if proc.returncode is None:
            await terminate(proc)
        await communication


def subtitle_png(text, width, size, font_path, target):
    if not font_path or not Path(font_path).is_file():
        raise DomainError(503, 'font_missing', '请先配置中文字体，再渲染字幕')
    height = max(100, round(width * .27))
    im = Image.new('RGBA', (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    margin = round(width * .07)
    for point in range(size, 15, -1):
        font = ImageFont.truetype(font_path, point)
        lines = wrap_text(draw, text, font, width - margin * 2)
        line_h = round(point * 1.45)
        if len(lines) * line_h + 24 <= height:
            break
    else:
        raise DomainError(422, 'subtitle_overflow', '字幕单句过长，请在字幕编辑器中断句')
    top = (height - len(lines) * line_h) // 2
    draw.rounded_rectangle((margin // 2, top - 10, width - margin // 2, top + len(lines) * line_h + 8),
                            radius=8, fill=(0, 0, 0, 155))
    for i, line in enumerate(lines):
        x = (width - draw.textlength(line, font=font)) / 2
        draw.text((x, top + i * line_h), line, font=font, fill='white', anchor='lt')
    im.save(target, 'PNG')
    return height


async def render_timeline(timeline, inputs, cfg, folder: Path, should_cancel=no_cancel):
    width, height = timeline.canvas.width, timeline.canvas.height
    total = timeline.duration_ms / 1000
    validate_cues(timeline.subtitles, timeline.duration_ms)
    needed = {str(s.asset_id) for s in timeline.shots}
    needed.update(str(t.asset_id) for t in [timeline.voice, timeline.music] if t and not timeline.mute)
    for key in needed:
        if key not in inputs or not inputs[key].path.is_file():
            raise DomainError(410, 'source_missing', '视频使用的素材文件缺失')
    if not timeline.mute and not (timeline.voice or timeline.music):
        raise DomainError(422, 'audio_choice_required', '请选择配音或音乐，或明确选择静音成片')
    folder.mkdir(parents=True, exist_ok=True)
    deadline = asyncio.get_running_loop().time() + cfg.video_render_timeout_seconds

    async def ffmpeg(args):
        remaining = deadline - asyncio.get_running_loop().time()
        if remaining <= 0:
            raise DomainError(422, 'encode_timeout', '视频编码超时')
        await run_process([cfg.ffmpeg_bin, '-nostdin', '-v', 'error', '-y', '-filter_complex_threads', '1', *args],
                          timeout=remaining, should_cancel=should_cancel, cwd=str(folder))
    bg = timeline.canvas.color[:7].replace('#', '0x')
    clips = []
    for i, shot in enumerate(timeline.shots):
        source = inputs[str(shot.asset_id)]
        target = folder / f'clip-{i}.mp4'
        duration = f'{shot.duration_ms / 1000:.3f}'
        if source.mime.startswith('image/'):
            still = folder / f'image-{i}.png'
            with Image.open(source.path) as image:
                image = ImageOps.exif_transpose(image).convert('RGBA')
                fit = ImageOps.fit(image, (width, height)) if shot.crop == 'cover' else ImageOps.contain(image, (width, height))
                canvas = Image.new('RGBA', (width, height), timeline.canvas.color)
                canvas.alpha_composite(fit, ((width - fit.width) // 2, (height - fit.height) // 2))
                canvas.convert('RGB').save(still)
            args = ['-loop', '1', '-framerate', str(timeline.fps), '-i', str(still)]
            filters = 'setsar=1'
        elif source.mime.startswith('video/'):
            if shot.source_in_ms + shot.duration_ms > (source.duration_ms or 0) + 80:
                raise DomainError(422, 'shot_range', '镜头裁切超出源视频时长')
            args = ['-protocol_whitelist', 'file,pipe', '-ss', f'{shot.source_in_ms / 1000:.3f}', '-i', str(source.path)]
            filters = (f'scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height}' if shot.crop == 'cover'
                else f'scale={width}:{height}:force_original_aspect_ratio=decrease,pad={width}:{height}:(ow-iw)/2:(oh-ih)/2:color={bg}') + ',setsar=1'
        else:
            raise DomainError(422, 'shot_type', '镜头需要图片或视频素材')
        await ffmpeg([*args, '-t', duration, '-vf', filters + f',fps={timeline.fps},format=yuv420p',
            '-an', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-threads', '2', str(target)])
        clips.append(target.name)
    listing = folder / 'clips.txt'
    listing.write_text('\n'.join(f"file '{p}'" for p in clips), encoding='utf-8')
    joined = folder / 'joined.mp4'
    await ffmpeg(['-f', 'concat', '-safe', '1', '-i', str(listing), '-c', 'copy', str(joined)])
    args, filters = ['-i', str(joined)], []
    audio_labels, index = [], 1
    for track in [timeline.voice, timeline.music]:
        if timeline.mute or track is None:
            continue
        source = inputs[str(track.asset_id)]
        if not source.mime.startswith('audio/') and not source.has_audio:
            raise DomainError(422, 'track_missing', '所选素材没有可用音轨')
        if track.loop:
            args += ['-stream_loop', '-1']
        args += ['-protocol_whitelist', 'file,pipe', '-i', str(source.path)]
        label = f'a{index}'
        filters.append(f'[{index}:a]atrim=start={track.source_in_ms / 1000:.3f},asetpts=PTS-STARTPTS,'
            f'volume={track.volume:.4f},adelay={track.start_ms}:all=1,apad,atrim=duration={total:.3f}[{label}]')
        audio_labels.append(f'[{label}]')
        index += 1
    if audio_labels:
        filters.append(''.join(audio_labels) + f'amix=inputs={len(audio_labels)}:normalize=0,alimiter=limit=0.95[amix]')
    video_label = '0:v'
    for i, cue in enumerate(timeline.subtitles):
        target = folder / f'subtitle-{i}.png'
        strip = subtitle_png(cue.text, width, timeline.subtitle_size, cfg.chinese_font_path, target)
        args += ['-loop', '1', '-i', str(target)]
        label = f'v{i}'
        filters.append(f'[{video_label}][{index}:v]overlay=0:{height - strip - 22}:'
            f"enable='between(t,{cue.start_ms / 1000:.3f},{cue.end_ms / 1000:.3f})'[{label}]")
        video_label, index = label, index + 1
    if filters:
        args += ['-filter_complex', ';'.join(filters)]
    args += ['-map', f'[{video_label}]' if video_label != '0:v' else '0:v']
    args += ['-map', '[amix]', '-c:a', 'aac', '-b:a', '160k'] if audio_labels else ['-an']
    video = folder / 'content.mp4'
    await ffmpeg([*args, '-t', f'{total:.3f}', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21',
                  '-pix_fmt', 'yuv420p', '-r', str(timeline.fps), '-threads', '2', '-movflags', '+faststart', str(video)])
    cover = folder / 'cover.png'
    await ffmpeg(['-i', str(video), '-frames:v', '1', '-update', '1', str(cover)])
    srt = folder / 'subtitles.srt'
    srt.write_text(to_srt(timeline.subtitles), encoding='utf-8')
    return RenderedVideo(video, cover, srt)
