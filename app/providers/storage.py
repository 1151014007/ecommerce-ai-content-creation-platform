"""Private, short-lived provider transport; never serialize its signed URL in public results."""
import asyncio
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from app.contracts import DomainError


class TosTransport:
    def __init__(self, cfg, client=None):
        self.cfg = cfg
        if cfg.tos_prefix != 'content-creator/development/':
            raise DomainError(503, 'storage_prefix', '本地联调仅允许本项目专用存储前缀')
        if client is None:
            if not all([cfg.tos_access_key.get_secret_value(), cfg.tos_secret_key.get_secret_value(), cfg.tos_bucket]):
                raise DomainError(503, 'storage_missing', '请先配置 TOS 凭据和私有桶')
            import tos
            client = tos.TosClientV2(cfg.tos_access_key.get_secret_value(), cfg.tos_secret_key.get_secret_value(),
                                     cfg.tos_endpoint, cfg.tos_region, max_retry_count=0)
        self.client = client

    def record_path(self, key):
        return Path(self.cfg.media_root).resolve().parent / 'transfers' / (hashlib.sha256(key.encode()).hexdigest() + '.json')

    def record(self, key, state, **extra):
        path = self.record_path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        data = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {'key': key,
            'expires_at': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}
        data.update(state=state, **extra)
        temp = path.with_suffix('.tmp')
        temp.write_text(json.dumps(data), encoding='utf-8')
        temp.replace(path)

    async def share(self, asset, path, transfer_id=None):
        from tos.enum import HttpMethodType
        key = f'{self.cfg.tos_prefix}{asset.owner_id}/{transfer_id or uuid4()}/{asset.id}'
        self.record(key, 'prepared', asset_id=str(asset.id), sha256=asset.sha256)
        try:
            await asyncio.to_thread(self.client.put_object_from_file, self.cfg.tos_bucket, key, str(path),
                                    content_type=asset.mime, forbid_overwrite=True, meta={'sha256': asset.sha256})
        except Exception as e:
            if getattr(e, 'status_code', None) != 409:
                self.record(key, 'upload_unknown', error_type=type(e).__name__)
                raise
            head = await asyncio.to_thread(self.client.head_object, self.cfg.tos_bucket, key)
            if head.meta.get('sha256') != asset.sha256:
                raise DomainError(409, 'transfer_conflict', '临时输入对象校验不一致') from None
        self.record(key, 'uploaded')
        result = self.client.pre_signed_url(HttpMethodType.Http_Method_Get, self.cfg.tos_bucket, key,
                                             expires=min(self.cfg.tos_presign_ttl_seconds, 3600))
        return key, result.signed_url

    async def cleanup(self, key):
        if not key.startswith(self.cfg.tos_prefix) or '..' in key:
            raise DomainError(400, 'storage_scope', '禁止操作本项目前缀之外的对象')
        try:
            await asyncio.to_thread(self.client.delete_object, self.cfg.tos_bucket, key)
        except Exception as e:
            self.record(key, 'cleanup_failed', error_type=type(e).__name__)
            raise
        self.record_path(key).unlink(missing_ok=True)
