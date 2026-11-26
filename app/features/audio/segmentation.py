from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import subprocess
import wave

import numpy as np

from app.contracts import DomainError


@dataclass(frozen=True)
class Segment:
    start_ms: int
    end_ms: int
    wav: bytes


def normalize(source: Path, target: Path, ffmpeg: str, speed=1):
    args = [ffmpeg, '-nostdin', '-v', 'error', '-y', '-protocol_whitelist', 'file,pipe', '-i', str(source),
            '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'pcm_s16le']
    if speed != 1:
        args.extend(['-af', f'atempo={speed:.4f}'])
    try:
        subprocess.run([*args, str(target)], capture_output=True, check=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        raise DomainError(422, 'audio_decode', '无法提取音轨，请检查音视频文件和 FFmpeg 配置') from None


def speech_segments(path: Path):
    with wave.open(str(path), 'rb') as f:
        rate, frames = f.getframerate(), f.readframes(f.getnframes())
        if f.getnchannels() != 1 or f.getsampwidth() != 2 or rate != 16000:
            raise DomainError(422, 'audio_format', '转写输入需要规范化的 16kHz 单声道 PCM')
    samples = np.frombuffer(frames, dtype='<i2')
    frame = 320
    padded = np.pad(samples.astype(np.float64), (0, (-len(samples)) % frame))
    rms = np.sqrt(np.mean(padded.reshape(-1, frame) ** 2, axis=1)) if len(padded) else []
    active = [i for i, value in enumerate(rms) if value > 600]
    spans = []
    for i in active:
        start, end = max(0, i * 20 - 100), min(len(samples) // 16, (i + 1) * 20 + 100)
        if spans and start - spans[-1][1] <= 300:
            spans[-1][1] = end
        else:
            spans.append([start, end])
    result = []
    for start, end in spans:
        while start < end:
            stop = min(end, start + 30000)
            buf = BytesIO()
            with wave.open(buf, 'wb') as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(16000)
                f.writeframes(frames[start * 32:stop * 32])
            result.append(Segment(start, stop, buf.getvalue()))
            start = stop
    return result


def join_wavs(paths, target):
    with wave.open(str(target), 'wb') as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        for path in paths:
            with wave.open(str(path), 'rb') as source:
                out.writeframes(source.readframes(source.getnframes()))
