import asyncio
import hashlib
from io import BytesIO
from uuid import UUID
from zipfile import ZipFile, ZIP_STORED
from sqlalchemy import select

from app.contracts import DomainError
from app.features.exports.models import Confirmation
from app.features.exports.schemas import ExportSelection
from app.features.exports.service import json_bytes, package, validate_revision, MAX_EXPORT_BYTES
from app.features.templates.models import BatchItem
from app.jobs.batches import BatchService
from app.jobs.models import Job


async def export_batch(db, cfg, actor, bid, body):
    async with db.session() as s:
        await BatchService(db, cfg).owned(s, actor, bid)
        rows = (await s.execute(select(BatchItem, Job).join(Job, Job.id == BatchItem.job_id)
            .where(BatchItem.batch_id == bid, BatchItem.id.in_(body.content_hashes)).order_by(BatchItem.id))).all()
        if len(rows) != len(body.content_hashes):
            raise DomainError(404, 'batch_item_missing', '所选批次项目不存在')
        entries, files, prepared = [], [], []
        planned_size = 0
        for item, job in rows:
            if job.status != 'succeeded' or not job.result.get('proposed_revision_id'):
                raise DomainError(409, 'batch_item_incomplete', '只有完成的项目可交付')
            rid = UUID(job.result['proposed_revision_id'])
            r, assets = await validate_revision(s, cfg, actor, rid, False)
            if body.content_hashes[item.id] != r.content_hash:
                raise DomainError(409, 'content_changed', '批次内容已变化，请重新检查')
            if not await s.get(Confirmation, rid):
                s.add(Confirmation(revision_id=rid, content_hash=r.content_hash))
            planned_size += sum(a.size for a in assets) + len(json_bytes(r.data['document']))
            if planned_size > MAX_EXPORT_BYTES:
                raise DomainError(422, 'export_size', '批次包超过 250 MiB，请分开交付')
            prepared.append((item, r, assets))
        for item, r, assets in prepared:
            data, manifest = await asyncio.to_thread(package, cfg, r, assets, ExportSelection())
            name = f'items/{item.id}.zip'
            files.append((name, data))
            entries.append({'item_id': str(item.id), 'name': item.name, 'revision_id': str(r.id),
                'content_hash': manifest['content_hash'], 'path': name, 'sha256': hashlib.sha256(data).hexdigest()})
        if sum(len(data) for _, data in files) > MAX_EXPORT_BYTES:
            raise DomainError(422, 'export_size', '批次包超过 250 MiB，请分开交付')
        for item, job in rows:
            await validate_revision(s, cfg, actor, UUID(job.result['proposed_revision_id']), False)
        out = BytesIO()
        with ZipFile(out, 'w', ZIP_STORED) as z:
            z.writestr('manifest.json', json_bytes({'schema_version': 1, 'batch_id': str(bid), 'items': entries}))
            for name, data in files:
                z.writestr(name, data)
        return out.getvalue()
