import subprocess

from dotenv import dotenv_values
from app.core.config import ROOT


async def test_real_wav_and_mp4_decode_and_duration(client, settings, tmp_path):
    cfg = dotenv_values(ROOT / '.env')
    ffmpeg, ffprobe = cfg.get('FFMPEG_BIN', 'ffmpeg'), cfg.get('FFPROBE_BIN', 'ffprobe')
    settings.ffprobe_bin = ffprobe
    cases = [('tone.wav', 'audio/wav', ['-f', 'lavfi', '-i', 'sine=frequency=440:duration=0.4', '-c:a', 'pcm_s16le']),
             ('clip.mp4', 'video/mp4', ['-f', 'lavfi', '-i', 'color=c=white:s=64x64:d=0.4', '-c:v', 'libx264', '-pix_fmt', 'yuv420p'])]
    for name, mime, args in cases:
        p = tmp_path / name
        subprocess.run([ffmpeg, '-v', 'error', '-y', *args, str(p)], check=True, timeout=30, capture_output=True)
        response = await client.post('/api/v1/assets', files={'file': (name, p.read_bytes(), mime)})
        assert response.status_code == 201, response.text
        assert 0.3 < response.json()['duration'] < 0.6
        assert (await client.get(f"/api/v1/assets/{response.json()['id']}/content")).content == p.read_bytes()
    mismatch = await client.post('/api/v1/assets', files={'file': ('wrong.wav', p.read_bytes(), 'audio/wav')})
    assert mismatch.status_code == 422
