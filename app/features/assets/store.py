import hashlib
import json
import subprocess
import warnings
from io import BytesIO
from pathlib import Path
from uuid import UUID

from PIL import Image, UnidentifiedImageError

from app.contracts import DomainError

Image.MAX_IMAGE_PIXELS = 32_000_000
MIMES = {'image/png': '.png', 'image/jpeg': '.jpg', 'image/webp': '.webp',
         'application/x-subrip': '.srt', 'text/plain': '.txt', 'application/json': '.json',
         'audio/wav': '.wav', 'audio/x-wav': '.wav', 'audio/mpeg': '.mp3',
         'audio/mp4': '.m4a', 'audio/webm': '.webm', 'video/mp4': '.mp4', 'video/webm': '.webm'}


class AssetStore:
    def __init__(self, root: Path):
        self.root = root.resolve()

    def path(self, key: str) -> Path:
        target = (self.root / key).resolve()
        if not target.is_relative_to(self.root) or target == self.root:
            raise DomainError(404, 'asset_missing', '文件不存在')
        return target

    def write(self, owner: UUID, asset_id: UUID, data: bytes, mime: str) -> tuple[str, str]:
        key = f'{owner}/{asset_id}{MIMES[mime]}'
        target = self.path(key)
        target.parent.mkdir(parents=True, exist_ok=True)
        # Unique IDs and exclusive create keep existing immutable media intact.
        with target.open('xb') as f:
            f.write(data)
        return key, hashlib.sha256(data).hexdigest()


def inspect_image(data: bytes, mime: str) -> dict:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                actual = Image.MIME.get(image.format)
                if actual != mime or image.width * image.height > 32_000_000:
                    raise ValueError('Unexpected image type/size')
                image.verify()
            with Image.open(BytesIO(data)) as image:
                image.load()
                return {'width': image.width, 'height': image.height, 'mode': image.mode}
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError,
            Image.DecompressionBombWarning):
        raise DomainError(422, 'invalid_media', '图片类型不匹配、无法解码或像素超限') from None


def probe_media(path: Path, ffprobe: str, mime: str) -> dict:
    try:
        result = subprocess.run([ffprobe, '-v', 'error', '-show_format', '-show_streams', '-of', 'json', str(path)],
                                capture_output=True, timeout=20, check=True)
        doc = json.loads(result.stdout)
        duration = float(doc['format']['duration'])
        streams = doc['streams']
        wanted = 'video' if mime.startswith('video/') else 'audio'
        stream = next(s for s in streams if s['codec_type'] == wanted)
        formats = set(doc['format']['format_name'].split(','))
        expected = {'audio/wav': {'wav'}, 'audio/x-wav': {'wav'}, 'audio/mpeg': {'mp3'},
                    'audio/mp4': {'mov', 'mp4', 'm4a'}, 'video/mp4': {'mov', 'mp4'},
                    'audio/webm': {'matroska', 'webm'}, 'video/webm': {'matroska', 'webm'}}[mime]
        if not formats.intersection(expected) or not 0 < duration <= 120:
            raise ValueError('Unsupported media')
        return {'duration': duration, 'width': stream.get('width'), 'height': stream.get('height'),
                'codec': stream['codec_name'], 'has_audio': any(s['codec_type'] == 'audio' for s in streams)}
    except FileNotFoundError:
        raise DomainError(503, 'media_tools_missing', '请先配置 FFmpeg 和 ffprobe') from None
    except (ValueError, KeyError, StopIteration, subprocess.SubprocessError):
        raise DomainError(422, 'invalid_media', '音视频无法探测、类型不匹配或时长超过 120 秒') from None
