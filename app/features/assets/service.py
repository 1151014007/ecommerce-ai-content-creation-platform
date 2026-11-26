import asyncio
from pathlib import Path
from uuid import UUID, uuid4

from sqlalchemy import select

from app.contracts import DomainError
from app.features.assets.models import Asset
from app.features.assets.store import AssetStore, MIMES, inspect_image, probe_media


def view(asset):
    return {'id': str(asset.id), 'name': asset.name, 'mime': asset.mime, 'size': asset.size,
            'sha256': asset.sha256, 'source': asset.source, 'created_at': asset.created_at.isoformat(),
            **asset.info}


async def owned_asset(session, actor, asset_id: UUID):
    asset = await session.scalar(select(Asset).where(Asset.id == asset_id, Asset.owner_id == actor.user_id))
    if asset is None:
        raise DomainError(404, 'asset_missing', '素材不存在')
    return asset


async def save_bytes(db, cfg, actor, name: str, data: bytes, mime: str, source='generated', extra=None):
    if mime not in MIMES:
        raise DomainError(422, 'unsupported_media', '支持 PNG、JPEG、WebP、WAV、MP3、MP4 和 WebM')
    limit = (20 if mime.startswith('image/') else 100 if mime.startswith('video/') else 25) * 1024**2
    if len(data) > limit:
        raise DomainError(413, 'file_too_large', f'文件超过 {limit // 1024**2} MiB')
    store = AssetStore(cfg.media_root)
    if mime.startswith('image/'):
        info = await asyncio.to_thread(inspect_image, data, mime)
    else:
        store.root.mkdir(parents=True, exist_ok=True)
        import tempfile
        with tempfile.NamedTemporaryFile(dir=store.root, suffix=MIMES[mime], delete=False) as f:
            f.write(data)
            temp = Path(f.name)
        try:
            info = await asyncio.to_thread(probe_media, temp, cfg.ffprobe_bin, mime)
        finally:
            temp.unlink(missing_ok=True)
    asset_id = uuid4()
    key, sha = await asyncio.to_thread(store.write, actor.user_id, asset_id, data, mime)
    try:
        async with db.session() as session:
            asset = Asset(id=asset_id, owner_id=actor.user_id, name=Path(name.replace('\\', '/')).name[:240],
                          mime=mime, size=len(data), sha256=sha, storage_key=key, source=source,
                          info={**info, **(extra or {})})
            session.add(asset)
            await session.flush()
            return view(asset)
    except BaseException:
        store.path(key).unlink(missing_ok=True)
        raise


async def upload_asset(db, cfg, actor, file, source='user_upload'):
    mime = (file.content_type or '').split(';')[0]
    limit = (20 if mime.startswith('image/') else 100 if mime.startswith('video/') else 25) * 1024**2
    data = await file.read(limit + 1)
    return await save_bytes(db, cfg, actor, file.filename or 'asset', data, mime, source)
