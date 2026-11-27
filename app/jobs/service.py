from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from uuid import UUID
from pydantic import ValidationError

from sqlalchemy import func, select, text

from app.contracts import Actor, DomainError
from app.features.works.service import content_hash, owned_work_revision, propose_in_session
from app.jobs.budget import estimate, reserve
from app.jobs.events import emit
from app.jobs.handlers import capability, PREFLIGHTS
from app.jobs.models import Attempt, Job, Quote, Reservation
from app.jobs.schemas import JobLease, ReconcileInput
from app.models.identity import User

TERMINAL = {'succeeded', 'partial_failed', 'failed', 'cancelled', 'needs_check'}


def now():
    return datetime.now(timezone.utc)


def view(job):
    return {'id': str(job.id), 'work_id': job.command['work_id'], 'operation': job.operation,
            'base_revision_id': job.command['base_revision_id'], 'status': job.status,
            'seq': job.seq, 'result': job.result, 'error': job.error, 'created_at': job.created_at.isoformat()}


class JobService:
    def __init__(self, db, cfg):
        self.db, self.cfg = db, cfg

    async def owned(self, session, actor, job_id, lock=False):
        query = select(Job).where(Job.id == job_id, Job.owner_id == actor.user_id)
        job = await session.scalar(query.with_for_update() if lock else query)
        if job is None:
            raise DomainError(404, 'job_missing', '任务不存在')
        return job

    async def get(self, actor, job_id):
        async with self.db.session() as s:
            j = await self.owned(s, actor, job_id)
            result = view(j)
            r = await s.get(Reservation, j.id)
            result['usage'] = {'reserved': str(r.amount), 'unit': r.unit, 'status': r.status,
                               'evidence': r.evidence} if r else None
            attempt = await s.scalar(select(Attempt).where(Attempt.job_id == j.id,
                Attempt.provider_task_id.is_not(None)).limit(1))
            result['external_reference'] = {'task_id': attempt.provider_task_id,
                'request_id': attempt.provider_request_id} if attempt else None
            result['can_resume_provider'] = bool(attempt and j.status in {'needs_check', 'failed'})
            attempts = list(await s.scalars(select(Attempt).where(Attempt.job_id == j.id)))
            result['can_recover_output'] = self.recoverable(j, attempts)
            return result

    @staticmethod
    def recoverable(job, attempts):
        return job.status in {'failed', 'needs_check'} and len(attempts) == job.command.get('_plan', {}).get('requests', 1) and bool(attempts) and all(a.state == 'responded' and (not a.provider_task_id or a.checkpoint.get('completed_response', {}).get('output', {}).get('task_status') == 'SUCCEEDED') for a in attempts)

    async def recover_output(self, actor, job_id):
        async with self.db.session() as s:
            j = await self.owned(s, actor, job_id, lock=True)
            attempts = list(await s.scalars(select(Attempt).where(Attempt.job_id == j.id)))
            if not self.recoverable(j, attempts):
                raise DomainError(409, 'output_recovery_unavailable', '没有完整的已返回响应；不可在此重新请求模型')
            j.status, j.error, j.lease_until = 'queued', None, None
            emit(s, j, 'output_recovery_queued')
            return view(j)

    async def cached_attempt(self, lease, step_key):
        async with self.db.session() as s:
            await self.fenced(s, lease)
            a = await s.scalar(select(Attempt).where(Attempt.job_id == lease.job_id, Attempt.step_key == step_key))
            return a.checkpoint if a and a.state == 'responded' else None

    async def preview(self, actor, command):
        cap = capability(command.operation)
        encoded = command.model_dump(mode='json')
        if len(str(encoded)) > 250_000:
            raise DomainError(413, 'command_too_large', '创作参数过大')
        async with self.db.session() as s:
            r = await owned_work_revision(s, actor, command.base_revision_id)
            if r.work_id != command.work_id:
                raise DomainError(404, 'revision_missing', '作品版本不匹配')
            amount, metrics = estimate(self.cfg, command, cap.lane)
            if cap.name in PREFLIGHTS:
                try:
                    prepared = await PREFLIGHTS[cap.name](self.db, self.cfg, actor, command)
                except ValidationError:
                    raise DomainError(422, 'invalid_parameters', '创作参数无效，请检查内容长度、素材或选项') from None
                metrics.update(prepared)
                amount *= Decimal(str(metrics['requests'])) if cap.lane == 'cloud' else 1
            q = Quote(owner_id=actor.user_id, command_hash=content_hash(encoded), operation=cap.name,
                      amount=amount, unit='credits', metrics=metrics, expires_at=now() + timedelta(minutes=15))
            s.add(q)
            await s.flush()
            return {'id': str(q.id), 'command_hash': q.command_hash, 'operation': cap.name,
                    'estimated_credits': str(amount), 'unit': 'credits', 'metrics': metrics,
                    'expires_at': q.expires_at.isoformat(), 'enabled': cap.lane == 'local' or self.cfg.cloud_enabled}

    async def execute(self, actor, command, quote_id, idempotency_key):
        async with self.db.session() as s:
            return await self.execute_in_session(s, actor, command, quote_id, idempotency_key)

    async def execute_in_session(self, s, actor, command, quote_id, idempotency_key):
        cap = capability(command.operation)
        if not idempotency_key or len(idempotency_key) > 120:
            raise DomainError(422, 'idempotency_required', '请携带有效的 Idempotency-Key')
        digest = content_hash(command.model_dump(mode='json'))
        await s.execute(text('SELECT pg_advisory_xact_lock(hashtext(:name))'),
                        {'name': self.db.schema + ':creator-budget'})
        # Serializes this owner's reservations and duplicate HTTP requests across processes.
        await s.scalar(select(User).where(User.id == actor.user_id).with_for_update())
        previous = await s.scalar(select(Job).where(Job.owner_id == actor.user_id,
            Job.operation == cap.name, Job.idempotency_key == idempotency_key))
        if previous:
            if previous.command_hash != digest:
                raise DomainError(409, 'idempotency_conflict', '同一幂等键已用于另一组参数')
            return view(previous)
        q = await s.scalar(select(Quote).where(Quote.id == quote_id, Quote.owner_id == actor.user_id).with_for_update())
        if q is None or q.command_hash != digest or q.expires_at <= now() or q.consumed_job_id:
            raise DomainError(409, 'quote_invalid', '预览已过期、已使用或参数已变化，请重新预览')
        current_amount, current_metrics = estimate(self.cfg, command, cap.lane)
        if current_metrics.get('model') != q.metrics.get('model') or (cap.lane == 'cloud' and
                current_amount * Decimal(str(q.metrics['requests'])) != q.amount):
            raise DomainError(409, 'quote_changed', '模型或预留计量配置已变化，请重新预览任务')
        base = await owned_work_revision(s, actor, command.base_revision_id)
        if base.work_id != command.work_id:
            raise DomainError(404, 'revision_missing', '作品版本不匹配')
        job = Job(owner_id=actor.user_id, operation=cap.name, idempotency_key=idempotency_key,
                  command_hash=digest, command={**command.model_dump(mode='json'), '_plan': q.metrics}, lane=cap.lane, status='queued')
        s.add(job)
        await s.flush()
        await reserve(s, self.cfg, actor, job, q.amount)
        q.consumed_job_id = job.id
        emit(s, job, 'queued')
        return view(job)

    async def claim(self, worker_id):
        async with self.db.session() as s:
            # Schema included so the isolated test queue cannot lock another application's queue.
            await s.execute(text('SELECT pg_advisory_xact_lock(hashtext(:name))'),
                            {'name': self.db.schema + ':creator-claim'})
            expired = list(await s.scalars(select(Job).where(Job.status.in_(['running', 'cancel_requested']),
                Job.lease_until < now()).with_for_update()))
            for j in expired:
                attempts = list(await s.scalars(select(Attempt).where(Attempt.job_id == j.id)))
                uncertain = any(a.state == 'dispatched' and not a.provider_task_id for a in attempts)
                if uncertain:
                    j.status, j.error = 'needs_check', '上次调用结果未知；已保留预留额度，请核对后处理'
                    emit(s, j, 'needs_check')
                elif j.status == 'cancel_requested' and not any(a.provider_task_id for a in attempts):
                    j.status = 'cancelled'
                    if not attempts:
                        (await s.get(Reservation, j.id)).status = 'released'
                    emit(s, j, 'cancelled')
                else:
                    j.status = 'waiting_provider' if any(a.provider_task_id for a in attempts) else 'queued'
                j.lease_until = None
            await s.flush()
            for lane in ('cloud', 'local'):
                active = list(await s.scalars(select(Job).where(Job.lane == lane,
                    Job.status.in_(['running', 'waiting_provider', 'cancel_requested']))))
                resumable = [j for j in active if j.status == 'waiting_provider' and
                             (j.lease_until is None or j.lease_until < now()) and (j.wake_at is None or j.wake_at <= now())]
                if resumable:
                    job = resumable[0]
                elif len(active) >= 1:
                    continue
                else:
                    job = await s.scalar(select(Job).where(Job.lane == lane, Job.status == 'queued')
                        .order_by(Job.created_at).with_for_update(skip_locked=True).limit(1))
                if job:
                    job.fence += 1
                    job.status, job.worker_id = 'running', worker_id
                    job.lease_until = now() + timedelta(seconds=self.cfg.job_lease_seconds)
                    emit(s, job, 'running')
                    return JobLease(job_id=job.id, fence=job.fence, worker_id=worker_id,
                                    command=job.command, plan=job.command.get('_plan', {}))
            return None

    async def fenced(self, session, lease):
        job = await session.scalar(select(Job).where(Job.id == lease.job_id).with_for_update())
        if job is None or job.fence != lease.fence or job.worker_id != lease.worker_id or \
                job.status not in {'running', 'cancel_requested'} or not job.lease_until or job.lease_until < now():
            raise DomainError(409, 'stale_lease', '任务租约已失效')
        return job

    async def heartbeat(self, lease):
        async with self.db.session() as s:
            j = await self.fenced(s, lease)
            j.lease_until = now() + timedelta(seconds=self.cfg.job_lease_seconds)
            return j.status

    async def begin_attempt(self, lease, step_key):
        async with self.db.session() as s:
            j = await self.fenced(s, lease)
            if j.status == 'cancel_requested':
                raise DomainError(409, 'job_cancelled', '已停止后续请求，已提交用量仍待核对')
            a = await s.scalar(select(Attempt).where(Attempt.job_id == j.id, Attempt.step_key == step_key))
            if a:
                if a.state == 'dispatched' and not a.provider_task_id:
                    raise DomainError(409, 'unknown_attempt', '上次调用结果未知，不能再次发送')
                return {'id': str(a.id), 'state': a.state, 'task_id': a.provider_task_id, 'checkpoint': a.checkpoint}
            count = await s.scalar(select(func.count()).select_from(Attempt).where(Attempt.job_id == j.id))
            if count >= j.command.get('_plan', {}).get('requests', 1):
                raise DomainError(409, 'request_limit', '已达到预览中确认的模型请求数量')
            a = Attempt(job_id=j.id, step_key=step_key, state='dispatched')
            s.add(a)
            await s.flush()
            return {'id': str(a.id), 'state': a.state, 'task_id': None, 'checkpoint': {}}

    async def checkpoint(self, lease, attempt_id, data, task_id=None, request_id=None):
        async with self.db.session() as s:
            await self.fenced(s, lease)
            a = await s.get(Attempt, UUID(str(attempt_id)))
            if a is None or a.job_id != lease.job_id:
                raise DomainError(404, 'attempt_missing', '调用记录不存在')
            a.state = 'responded'
            a.checkpoint = data
            a.provider_task_id, a.provider_request_id = task_id, request_id

    async def wait_provider(self, lease, attempt_id, task_id, request_id=None, checkpoint=None):
        async with self.db.session() as s:
            j = await self.fenced(s, lease)
            a = await s.get(Attempt, UUID(str(attempt_id)))
            if a is None or a.job_id != j.id:
                raise DomainError(404, 'attempt_missing', '调用记录不存在')
            a.provider_task_id = task_id
            if request_id is not None:
                a.provider_request_id = request_id
            if checkpoint is not None:
                a.checkpoint = checkpoint
            j.status, j.lease_until = 'waiting_provider', None
            j.wake_at = now() + timedelta(seconds=15)
            emit(s, j, 'waiting_provider')

    async def finish(self, lease, result):
        async with self.db.session() as s:
            j = await self.fenced(s, lease)
            r = await propose_in_session(s, Actor(j.owner_id), UUID(j.command['base_revision_id']),
                result['document'], result.get('asset_ids', []))
            j.result = {'asset_ids': list(map(str, result.get('asset_ids', []))),
                        'proposed_revision_id': r['id'], 'candidate': r['candidate']}
            j.status, j.lease_until = 'succeeded', None
            usage = result.get('usage', {})
            reservation = await s.get(Reservation, j.id)
            reservation.evidence = {**reservation.evidence, **usage}
            if 'credits' in usage:
                actual = Decimal(str(usage['credits']))
                if not actual.is_finite() or actual < 0:
                    raise DomainError(422, 'invalid_usage', '用量记录无效')
                reservation.amount, reservation.status = actual, 'settled'
            emit(s, j, 'succeeded', {'result': j.result})
            return view(j)

    async def resume_provider(self, actor, job_id):
        async with self.db.session() as s:
            j = await self.owned(s, actor, job_id, lock=True)
            a = await s.scalar(select(Attempt).where(Attempt.job_id == j.id, Attempt.provider_task_id.is_not(None)))
            if j.status not in {'needs_check', 'failed'} or not a:
                raise DomainError(409, 'provider_resume_unavailable', '此任务没有可续查的供应商任务 ID')
            j.status, j.error, j.wake_at = 'waiting_provider', None, now()
            a.checkpoint = {**a.checkpoint, 'poll_failures': 0}
            emit(s, j, 'waiting_provider')
            return view(j)

    async def fail(self, lease, message, uncertain=False, no_charge=False):
        async with self.db.session() as s:
            j = await self.fenced(s, lease)
            j.status = 'needs_check' if uncertain else 'failed'
            j.error, j.lease_until = message[:1000], None
            r = await s.get(Reservation, j.id)
            attempts = list(await s.scalars(select(Attempt).where(Attempt.job_id == j.id)))
            if no_charge and len(attempts) <= 1 and not any(a.state == 'responded' or a.provider_task_id for a in attempts):
                r.status = 'released'
            emit(s, j, j.status)
            return view(j)

    async def cancel(self, actor, job_id):
        async with self.db.session() as s:
            j = await self.owned(s, actor, job_id, lock=True)
            if j.status in TERMINAL:
                return view(j)
            if j.status == 'queued':
                j.status = 'cancelled'
                attempts = list(await s.scalars(select(Attempt).where(Attempt.job_id == j.id)))
                if j.lane == 'local' or not attempts:
                    (await s.get(Reservation, j.id)).status = 'released'
            elif j.status == 'running':
                j.status = 'cancel_requested'
            # Already submitted async work remains pollable; no claim of cancellation/refund.
            else:
                j.error = '已提交供应商，继续核对结果；取消不代表退还用量'
            emit(s, j, 'cancel_requested')
            return view(j)

    async def cancellation_requested(self, lease):
        async with self.db.session() as s:
            j = await s.get(Job, lease.job_id)
            return j is None or j.fence != lease.fence or j.status == 'cancel_requested'

    async def mark_cancelled(self, lease):
        async with self.db.session() as s:
            j = await self.fenced(s, lease)
            j.status, j.lease_until = 'cancelled', None
            attempts = list(await s.scalars(select(Attempt).where(Attempt.job_id == j.id)))
            if j.lane == 'local' or not attempts:
                (await s.get(Reservation, j.id)).status = 'released'
            emit(s, j, 'cancelled')
            return view(j)

    async def reconcile(self, actor, job_id, data):
        data = ReconcileInput.model_validate(data)
        async with self.db.session() as s:
            j = await self.owned(s, actor, job_id, lock=True)
            r = await s.get(Reservation, j.id)
            if j.status not in TERMINAL:
                raise DomainError(409, 'job_active', '执行中的任务不能核销占用，请等待任务结束')
            if j.status != 'needs_check' and r.status != 'held':
                return view(j)
            evidence = {**r.evidence, 'reconciliation': data.model_dump(mode='json')}
            r.evidence = evidence
            if data.outcome == 'not_executed':
                if j.status == 'succeeded':
                    raise DomainError(409, 'outcome_conflict', '已成功的任务不能标记为未执行；请按控制台实际用量结算')
                if not data.no_charge:
                    raise DomainError(422, 'charge_unresolved', '需同时确认未执行且未收费')
                r.status, j.status = 'released', 'failed'
            elif data.credits is not None:
                try:
                    actual = Decimal(data.credits)
                    if not actual.is_finite() or actual < 0:
                        raise ValueError()
                except (ValueError, InvalidOperation):
                    raise DomainError(422, 'invalid_usage', 'Credits 必须为非负数') from None
                r.amount, r.status = actual, 'settled'
                if j.status == 'needs_check':
                    j.status = 'failed'
            elif data.outcome == 'executed_lost' and j.status == 'needs_check':
                j.status = 'failed'  # Known failed result, unknown costs remain reserved.
            emit(s, j, 'reconciled')
            return view(j)
