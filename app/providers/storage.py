"""Private, short-lived provider transport; never serialize its signed URL in public results."""
import asyncio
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

    async def share(self, asset, path):
        from tos.enum import HttpMethodType
        key = f'{self.cfg.tos_prefix}{asset.owner_id}/{uuid4()}/{asset.id}'
        await asyncio.to_thread(self.client.put_object_from_file, self.cfg.tos_bucket, key, str(path),
                                content_type=asset.mime, forbid_overwrite=True)
        result = self.client.pre_signed_url(HttpMethodType.Http_Method_Get, self.cfg.tos_bucket, key,
                                             expires=min(self.cfg.tos_presign_ttl_seconds, 3600))
        return key, result.signed_url

    async def cleanup(self, key):
        if not key.startswith(self.cfg.tos_prefix) or '..' in key:
            raise DomainError(400, 'storage_scope', '禁止操作本项目前缀之外的对象')
        await asyncio.to_thread(self.client.delete_object, self.cfg.tos_bucket, key)
