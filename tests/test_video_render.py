import json
import subprocess
from uuid import uuid4

import pytest
from PIL import Image
from dotenv import dotenv_values

from app.core.config import ROOT
from app.contracts import DomainError


@pytest.fixture
def real_media(settings, tmp_path):
    from app.features.video.render import MediaInput
    from app.features.video.timeline import TimelineDocument
    cfg = dotenv_values(ROOT / '.env')
    settings.ffmpeg_bin, settings.ffprobe_bin, settings.chinese_font_path = cfg['FFMPEG_BIN'], cfg['FFPROBE_BIN'], cfg['CHINESE_FONT_PATH']
    inputs, shots = {}, []
    for color in ['red', 'blue']:
        aid = str(uuid4())
        path = tmp_path / f'{color};literal.png'
        Image.new('RGB', (180, 320), color).save(path)
        inputs[aid] = MediaInput(path=path, mime='image/png', width=180, height=320)
        shots.append({'id': color, 'asset_id': aid, 'duration_ms': 5000})
    clip, aid = tmp_path / 'clip.mp4', str(uuid4())
    subprocess.run([settings.ffmpeg_bin, '-v', 'error', '-f', 'lavfi', '-i', 'color=c=green:s=180x320:d=5',
        '-c:v', 'libx264', '-pix_fmt', 'yuv420p', str(clip)], check=True, capture_output=True, timeout=30)
    inputs[aid] = MediaInput(path=clip, mime='video/mp4', width=180, height=320, duration_ms=5000)
    shots.insert(1, {'id': 'video', 'asset_id': aid, 'duration_ms': 5000})
    voice, aid = tmp_path / 'voice.wav', str(uuid4())
    subprocess.run([settings.ffmpeg_bin, '-v', 'error', '-f', 'lavfi', '-i', 'sine=frequency=440:duration=15',
        '-c:a', 'pcm_s16le', str(voice)], check=True, capture_output=True, timeout=30)
    inputs[aid] = MediaInput(path=voice, mime='audio/wav', duration_ms=15000, has_audio=True)
    timeline = TimelineDocument.model_validate({'canvas': {'width': 360, 'height': 640}, 'shots': shots,
        'voice': {'asset_id': aid}, 'music': {'asset_id': aid, 'volume': .15, 'loop': True}, 'subtitles': [
        {'id': 'one', 'start_ms': 0, 'end_ms': 7000, 'text': '轻装出发', 'timing_source': 'manual'},
        {'id': 'two', 'start_ms': 7000, 'end_ms': 15000, 'text': '日常随行', 'timing_source': 'manual'}]})
    return settings, inputs, timeline


async def test_real_video_is_h264_aac_with_visible_chinese(real_media, tmp_path):
    from app.features.video.render import render_timeline
    cfg, inputs, timeline = real_media
    result = await render_timeline(timeline, inputs, cfg, tmp_path / 'render')
    probe = json.loads(subprocess.check_output([cfg.ffprobe_bin, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(result.video_path)]))
    assert 15 <= float(probe['format']['duration']) <= 15.3
    assert next(s for s in probe['streams'] if s['codec_type'] == 'video')['codec_name'] == 'h264'
    assert next(s for s in probe['streams'] if s['codec_type'] == 'audio')['codec_name'] == 'aac'
    assert '轻装出发' in result.srt_path.read_text(encoding='utf-8')
    for position, color in [(0.2, 0), (14.5, 2)]:
        target = tmp_path / f'frame-{color}.png'
        subprocess.run([cfg.ffmpeg_bin, '-v', 'error', '-ss', str(position), '-i', str(result.video_path),
            '-frames:v', '1', '-update', '1', str(target)], check=True, capture_output=True, timeout=30)
        frame = Image.open(target).convert('RGB')
        pixel = frame.getpixel((180, 100))
        assert pixel[color] > 180
        white = sum(1 for rgb in frame.crop((0, 400, 360, 640)).get_flattened_data() if min(rgb) > 200)
        assert white > 50  # Actual rasterized subtitle glyphs, not just JSON/SRT.


async def test_missing_input_never_creates_a_successful_video(real_media, tmp_path):
    from app.features.video.render import render_timeline
    cfg, inputs, timeline = real_media
    next(iter(inputs.values())).path.unlink()
    with pytest.raises(DomainError):
        await render_timeline(timeline, inputs, cfg, tmp_path / 'failed')
