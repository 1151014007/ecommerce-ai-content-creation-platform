"""Read-only release checks. This script never invokes generation providers."""
import argparse
import asyncio
import hashlib
import json
import subprocess
from pathlib import Path

from dotenv import dotenv_values
from sqlalchemy import text

from app.core.config import ROOT, get_settings
from app.core.db import Database
from app.providers.cutout import MODEL_MD5


def command_ok(args, marker=None):
    try:
        r = subprocess.run(args, capture_output=True, timeout=15)
        return r.returncode == 0 and (marker is None or marker in r.stdout.decode(errors='replace'))
    except (OSError, subprocess.TimeoutExpired):
        return False


def local_checks(cfg):
    weights = cfg.cutout_weights_dir / 'u2netp.onnx'
    return {'ffmpeg_h264': command_ok([cfg.ffmpeg_bin, '-hide_banner', '-encoders'], 'libx264'),
        'ffprobe': command_ok([cfg.ffprobe_bin, '-version']),
        'chinese_font': bool(cfg.chinese_font_path) and Path(cfg.chinese_font_path).is_file(),
        'cutout_weights': weights.is_file() and hashlib.md5(weights.read_bytes()).hexdigest() == MODEL_MD5,
        'private_media': '.local' in cfg.media_root.parts or str(cfg.media_root).startswith('/data/'),
        'cloud_default_safe': not cfg.cloud_enabled and not cfg.cloud_bulk_enabled}


def scan_files(root, paths, private_values):
    bad = set()
    for name in paths:
        normalized = name.replace('\\', '/')
        if normalized.startswith(('.local/', '.superpowers/', 'data/', 'exports/', '.venv/')) or normalized == '.env' or (normalized.startswith('.env.') and normalized != '.env.example'):
            bad.add(name)
        path = Path(root) / name
        if path.is_file() and any(v and len(v) >= 10 and v.encode() in path.read_bytes() for v in private_values):
            bad.add(name)
    return sorted(bad)


async def database_checks(cfg):
    db = Database(cfg.database_url)
    try:
        async with db.session() as s:
            migration = await s.scalar(text('SELECT version_num FROM creator.alembic_version'))
        return {'database': True, 'migration_head': migration == '0005'}
    except Exception:
        return {'database': False, 'migration_head': False}
    finally:
        await db.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--offline', action='store_true')
    parser.add_argument('--evidence', type=Path)
    args = parser.parse_args()
    cfg = get_settings()
    report = local_checks(cfg)
    report.update(asyncio.run(database_checks(cfg)))
    from app.jobs.load import load_handlers
    from app.jobs.handlers import CAPABILITIES, HANDLERS
    load_handlers()
    report['handlers_complete'] = set(CAPABILITIES) <= set(HANDLERS)
    # Credential values stay local; report paths only, never matching text.
    private = dotenv_values(ROOT / '.env')
    secret_values = [v for k, v in private.items() if v and any(x in k for x in ['PASSWORD', 'SECRET', 'API_KEY', 'ACCESS_KEY'])]
    candidates = subprocess.check_output(['git', 'ls-files', '-z'], cwd=ROOT).decode().split('\0')
    report['private_candidates'] = scan_files(ROOT, [p for p in candidates if p], secret_values)
    if args.evidence:
        evidence = json.loads(args.evidence.read_text(encoding='utf-8'))
        report['evidence'] = {'capability': evidence.get('capability'), 'verification': evidence.get('verification')}
    report['offline_only'] = True
    print(json.dumps(report, ensure_ascii=False, indent=2))
    required = ['ffmpeg_h264', 'ffprobe', 'chinese_font', 'cutout_weights', 'private_media', 'database', 'migration_head', 'handlers_complete', 'cloud_default_safe']
    raise SystemExit(0 if all(report[k] for k in required) and not report['private_candidates'] else 1)


if __name__ == '__main__':
    main()
