"""Private native PostgreSQL + media backup; restore only to a separately named test database."""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

from sqlalchemy.engine import make_url
from app.core.config import ROOT, get_settings


def pg_environment(cfg, database=None):
    u = make_url(cfg.database_url)
    return {**os.environ, 'PGHOST': u.host or '127.0.0.1', 'PGPORT': str(u.port or 5432),
        'PGUSER': u.username, 'PGPASSWORD': u.password or '', 'PGDATABASE': database or u.database}


def pg_tool(name, folder=None):
    target = Path(folder) / (name + ('.exe' if os.name == 'nt' else '')) if folder else shutil.which(name)
    if not target or not Path(target).is_file():
        raise ValueError('PostgreSQL client executable missing: ' + name)
    return str(target)


def create_backup(cfg, directory, pg_bin=None):
    root = Path(directory).resolve()
    root.mkdir(parents=True, exist_ok=False)
    dump = root / 'creator.dump'
    subprocess.run([pg_tool('pg_dump', pg_bin), '--format=custom', '--schema=creator', '--no-owner', '--no-privileges', '--file', str(dump)],
                   env=pg_environment(cfg), capture_output=True, check=True, timeout=120)
    media = cfg.media_root.resolve()
    with ZipFile(root / 'media.zip', 'w', ZIP_DEFLATED) as z:
        if media.exists():
            for p in sorted(media.rglob('*')):
                if p.is_file() and not p.is_symlink():
                    z.write(p, p.relative_to(media).as_posix())
    manifest = {'schema_version': 1, 'files': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in [dump, root / 'media.zip']}}
    (root / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    return manifest


def restore_test(cfg, directory, target_database, pg_bin=None, target_media=None):
    if not re.fullmatch(r'creator_restore_[a-z0-9_]+_test', target_database):
        raise ValueError('Restore requires a separate creator_restore_*_test database')
    root = Path(directory).resolve()
    manifest = json.loads((root / 'manifest.json').read_text(encoding='utf-8'))
    for name in ['creator.dump', 'media.zip']:
        if hashlib.sha256((root / name).read_bytes()).hexdigest() != manifest['files'][name]:
            raise ValueError('Backup checksum mismatch')
    target = Path(target_media or root / 'restored-media').resolve()
    if target.exists() or target == cfg.media_root.resolve():
        raise ValueError('Media restore requires a new empty destination')
    with ZipFile(root / 'media.zip') as z:
        if z.testzip() or any(Path(n).is_absolute() or '..' in Path(n).parts or '\\' in n or ':' in n for n in z.namelist()):
            raise ValueError('Unsafe or corrupt media backup')
    # Target must already exist and be empty; no --clean or overwrite of the live database.
    subprocess.run([pg_tool('pg_restore', pg_bin), '--exit-on-error', '--no-owner', '--no-privileges', '--dbname', target_database, str(root / 'creator.dump')],
                   env=pg_environment(cfg, target_database), capture_output=True, check=True, timeout=120)
    with ZipFile(root / 'media.zip') as z:
        target.mkdir(parents=True, exist_ok=False)
        for info in z.infolist():
            p = (target / info.filename).resolve()
            if not p.is_relative_to(target) or (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError('Unsafe media entry')
            p.parent.mkdir(parents=True, exist_ok=True)
            with p.open('xb') as output:
                output.write(z.read(info))
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['create', 'restore-test'])
    parser.add_argument('--directory', type=Path)
    parser.add_argument('--target-database')
    parser.add_argument('--pg-bin', type=Path)
    args = parser.parse_args()
    folder = args.directory or ROOT / '.local/backups' / datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
    cfg = get_settings()
    if args.action == 'create':
        create_backup(cfg, folder, args.pg_bin)
    else:
        restore_test(cfg, folder, args.target_database or '', args.pg_bin)
    print('Private backup verified:', folder)


if __name__ == '__main__':
    main()
