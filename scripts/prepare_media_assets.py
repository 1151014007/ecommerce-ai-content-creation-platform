"""Explicit preparation only; importing or viewing the application never downloads weights."""
import argparse
import hashlib
import subprocess

from app.core.config import get_settings
from app.providers.cutout import MODEL_MD5


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--download-cutout', action='store_true')
    parser.add_argument('--mirror', choices=['upstream', 'cn'], default='upstream')
    args = parser.parse_args()
    cfg = get_settings()
    path = cfg.cutout_weights_dir / 'u2netp.onnx'
    if args.download_cutout:
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix('.download')
        try:
            subprocess.run(['curl.exe' if __import__('os').name == 'nt' else 'curl', '--fail', '--location',
                '--connect-timeout', '20', '--max-time', '300', '--output', str(temp),
                'https://hf-mirror.com/edgetools/u2netp/resolve/main/u2netp.onnx' if args.mirror == 'cn'
                else 'https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx'], check=True)
            if hashlib.md5(temp.read_bytes()).hexdigest() != MODEL_MD5:
                raise RuntimeError('权重校验失败')
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
    print('cutout:', 'ready' if path.is_file() and hashlib.md5(path.read_bytes()).hexdigest() == MODEL_MD5 else 'not prepared')


if __name__ == '__main__':
    main()
