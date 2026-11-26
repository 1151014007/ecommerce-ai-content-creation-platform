"""Retry recorded cleanup or expire private inputs from this project only."""
import argparse
import asyncio
import json
from datetime import datetime, timezone

from app.core.config import get_settings
from app.providers.storage import TosTransport


async def cleanup(include_failed=False):
    cfg = get_settings()
    root = cfg.media_root.resolve().parent / 'transfers'
    transport = TosTransport(cfg)
    done = errors = 0
    for path in root.glob('*.json'):
        data = json.loads(path.read_text(encoding='utf-8'))
        expired = datetime.fromisoformat(data['expires_at']) <= datetime.now(timezone.utc)
        if not expired and not (include_failed and data['state'] == 'cleanup_failed'):
            continue
        try:
            await transport.cleanup(data['key'])
            done += 1
        except Exception:
            errors += 1
    print(f'cleanup completed: {done}; retry recorded: {errors}')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--failed', action='store_true')
    asyncio.run(cleanup(parser.parse_args().failed))
