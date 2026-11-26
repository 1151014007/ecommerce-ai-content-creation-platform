from datetime import timedelta
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select, text

from app.contracts import CapabilityCommand, DomainError
from app.features.templates.models import Batch, BatchItem, BatchQuote
from app.features.works.service import content_hash, owned_work_revision
from app.jobs.handlers import capability
from app.jobs.models import Job
from app.jobs.service import JobService, now
from app.models.identity import User


class BatchService:
    def __init__(self, db, cfg):
        self.db, self.cfg, self.jobs = db, cfg, JobService(db, cfg)

    async def lock(self, s, actor):
        await s.execute(text('SELECT pg_advisory_xact_lock(hashtext(:name))'), {'name': self.db.schema + ':creator-budget'})
        await s.scalar(select(User).where(User.id == actor.user_id).with_for_update())

    async def owned(self, s, actor, bid, lock=False):
        q = select(Batch).where(Batch.id == bid, Batch.owner_id == actor.user_id)
        batch = await s.scalar(q.with_for_update() if lock else q)
        if batch is None:
            raise DomainError(404, 'batch_missing', '批次不存在')
        return batch

    async def view(self, s, batch):
        rows = (await s.execute(select(BatchItem, Job).join(Job, Job.id == BatchItem.job_id)
                               .where(BatchItem.batch_id == batch.id).order_by(BatchItem.id))).all()
        states = [j.status for _, j in rows]
        if all(x == 'succeeded' for x in states):
            status = 'succeeded'
        elif any(x in {'queued', 'running', 'waiting_provider', 'cancel_requested'} for x in states):
            status = 'running'
        elif 'needs_check' in states:
            status = 'needs_check'
        elif 'succeeded' in states:
            status = 'partial_failed'
        elif all(x == 'cancelled' for x in states):
            status = 'cancelled'
        else:
            status = 'failed'
        return {'id': str(batch.id), 'work_id': str(batch.work_id), 'status': status,
                'items': [{'id': str(i.id), 'name': i.name, 'job_id': str(j.id), 'status': j.status,
                           'result': j.result, 'error': j.error, 'history': i.history} for i, j in rows]}

    async def preview(self, actor, command):
        async with self.db.session() as s:
            base = await owned_work_revision(s, actor, command.base_revision_id)
            if base.work_id != command.work_id or base.snapshot.get('card_revision_id') != str(command.card_revision_id):
                raise DomainError(409, 'batch_card_mismatch', '批次必须使用同一作品和商品版本')
        children = []
        for variant in command.variants:
            cmd = CapabilityCommand(operation=variant.operation, work_id=command.work_id,
                base_revision_id=command.base_revision_id, params=variant.params)
            q = await self.jobs.preview(actor, cmd)
            children.append({'name': variant.name, 'command': cmd.model_dump(mode='json'), 'quote': q})
        data = {'items': children, 'estimated_credits': str(sum(Decimal(c['quote']['estimated_credits']) for c in children)),
                'requests': sum(c['quote']['metrics']['requests'] for c in children),
                'basis': '人工预留额度，非账单预测；本地变体不调用模型'}
        async with self.db.session() as s:
            q = BatchQuote(owner_id=actor.user_id, command_hash=content_hash(command.model_dump(mode='json')),
                           data=data, expires_at=now() + timedelta(minutes=15))
            s.add(q)
            await s.flush()
            return {'id': str(q.id), **data, 'expires_at': q.expires_at.isoformat()}

    def cloud_guard(self, children):
        if any(capability(c['command']['operation']).lane == 'cloud' for c in children) and not (
                self.cfg.cloud_enabled and self.cfg.cloud_bulk_enabled):
            raise DomainError(403, 'cloud_batch_disabled', '云端批量生成未开启，本地变体可继续使用')

    async def start(self, actor, command, quote_id, key):
        if not key or len(key) > 120:
            raise DomainError(422, 'idempotency_required', '请携带有效的批次幂等键')
        digest = content_hash(command.model_dump(mode='json'))
        async with self.db.session() as s:
            await self.lock(s, actor)
            previous = await s.scalar(select(Batch).where(Batch.owner_id == actor.user_id, Batch.idempotency_key == key))
            if previous:
                if previous.command_hash != digest:
                    raise DomainError(409, 'idempotency_conflict', '该批次幂等键已用于其他参数')
                return await self.view(s, previous)
            q = await s.scalar(select(BatchQuote).where(BatchQuote.id == quote_id,
                BatchQuote.owner_id == actor.user_id).with_for_update())
            if q is None or q.command_hash != digest or q.expires_at <= now() or q.consumed_batch_id:
                raise DomainError(409, 'quote_invalid', '批次预览已失效，请重新预览')
            self.cloud_guard(q.data['items'])
            batch = Batch(owner_id=actor.user_id, work_id=command.work_id, command_hash=digest, idempotency_key=key)
            s.add(batch)
            await s.flush()
            for index, child in enumerate(q.data['items']):
                job = await self.jobs.execute_in_session(s, actor, CapabilityCommand.model_validate(child['command']),
                    UUID(child['quote']['id']), f'batch:{batch.id}:{index}')
                s.add(BatchItem(batch_id=batch.id, name=child['name'], job_id=UUID(job['id'])))
            q.consumed_batch_id = batch.id
            await s.flush()
            return await self.view(s, batch)

    async def get(self, actor, bid):
        async with self.db.session() as s:
            return await self.view(s, await self.owned(s, actor, bid))

    async def retry(self, actor, bid, body):
        # Only local retries are implicit: cloud retries require a new reviewed batch preview.
        async with self.db.session() as s:
            await self.owned(s, actor, bid)
            rows = (await s.execute(select(BatchItem, Job).join(Job, Job.id == BatchItem.job_id)
                .where(BatchItem.batch_id == bid, BatchItem.id.in_(body.item_ids)))).all()
            if len(rows) != len(set(body.item_ids)) or any(j.status not in {'failed', 'cancelled'} for _, j in rows):
                raise DomainError(409, 'retry_state', '只能补做失败或已取消的项目；结果待核对的调用不可重发')
            if any(j.lane == 'cloud' for _, j in rows):
                raise DomainError(409, 'new_cloud_preview_required', '云任务请重新预览失败项并创建新批次，避免重复调用')
            prepared = [(i.id, j.id, CapabilityCommand.model_validate(j.command)) for i, j in rows]
        quotes = [(iid, old, cmd, await self.jobs.preview(actor, cmd)) for iid, old, cmd in prepared]
        async with self.db.session() as s:
            await self.lock(s, actor)
            batch = await self.owned(s, actor, bid, lock=True)
            for iid, old, cmd, q in quotes:
                item = await s.get(BatchItem, iid, with_for_update=True)
                job = await s.get(Job, old)
                if item.job_id != old or job.status not in {'failed', 'cancelled'}:
                    raise DomainError(409, 'retry_state', '项目已补做，请刷新批次')
                new = await self.jobs.execute_in_session(s, actor, cmd, UUID(q['id']), f'retry:{iid}:{old}')
                item.history = [*item.history, str(old)]
                item.job_id = UUID(new['id'])
            await s.flush()
            return await self.view(s, batch)
