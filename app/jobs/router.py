import asyncio
import json
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse
from sqlalchemy import select

from app.contracts import Actor, CapabilityCommand, DomainError
from app.dependencies.auth import get_actor
from app.jobs.events import event_view
from app.jobs.handlers import CAPABILITIES, HANDLERS
from app.jobs.models import Job, JobEvent
from app.jobs.schemas import RunInput, ReconcileInput
from app.jobs.service import JobService, TERMINAL, view

router = APIRouter(prefix='/api/v1', tags=['创作任务'])


def runner(request):
    return JobService(request.app.state.db, request.app.state.settings)


@router.get('/capabilities')
async def catalog(request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    cfg = request.app.state.settings
    return [{'name': c.name, 'title': c.title, 'lane': c.lane, 'implemented': c.name in HANDLERS,
             'configured': c.lane == 'local' or bool(cfg.dashscope_api_key.get_secret_value()),
             'enabled': c.lane == 'local' or cfg.cloud_enabled, 'verification': 'not_recorded'}
            for c in CAPABILITIES.values()]


@router.post('/capabilities/{name}/preview')
async def preview(name: str, command: CapabilityCommand, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    if name != command.operation:
        raise DomainError(422, 'operation_mismatch', '创作能力与参数不一致')
    return await runner(request).preview(actor, command)


@router.post('/capabilities/{name}/run', status_code=202)
async def run(name: str, body: RunInput, request: Request, actor: Annotated[Actor, Depends(get_actor)],
              idempotency_key: Annotated[str, Header(max_length=120)]):
    if name != body.command.operation:
        raise DomainError(422, 'operation_mismatch', '创作能力与参数不一致')
    return await runner(request).execute(actor, body.command, body.quote_id, idempotency_key)


@router.get('/jobs')
async def listing(request: Request, actor: Annotated[Actor, Depends(get_actor)], work_id: UUID | None = None):
    async with request.app.state.db.session() as s:
        query = select(Job).where(Job.owner_id == actor.user_id)
        if work_id is not None:
            query = query.where(Job.command['work_id'].as_string() == str(work_id))
        rows = await s.scalars(query.order_by(Job.created_at.desc()).limit(200))
        return [view(j) for j in rows]


@router.get('/jobs/{job_id}')
async def detail(job_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await runner(request).get(actor, job_id)


@router.post('/jobs/{job_id}/cancel')
async def cancel(job_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await runner(request).cancel(actor, job_id)


@router.post('/jobs/{job_id}/resume-provider')
async def resume_provider(job_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await runner(request).resume_provider(actor, job_id)


@router.post('/jobs/{job_id}/recover-output')
async def recover_output(job_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await runner(request).recover_output(actor, job_id)


@router.post('/jobs/{job_id}/reconcile')
async def reconcile(job_id: UUID, data: ReconcileInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await runner(request).reconcile(actor, job_id, data)


@router.get('/jobs/{job_id}/events')
async def events(job_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)], after_seq: int = 0):
    async with request.app.state.db.session() as s:
        await runner(request).owned(s, actor, job_id)
        rows = await s.scalars(select(JobEvent).where(JobEvent.job_id == job_id,
            JobEvent.seq > max(0, after_seq)).order_by(JobEvent.seq).limit(500))
        return [event_view(e) for e in rows]


@router.get('/jobs/{job_id}/stream')
async def stream(job_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)], after_seq: int = 0):
    await runner(request).get(actor, job_id)

    async def generate():
        seq = max(0, after_seq)
        for _ in range(150):
            if await request.is_disconnected():
                return
            rows = await events(job_id, request, actor, seq)
            for e in rows:
                seq = e['seq']
                yield f"id: {seq}\ndata: {json.dumps(e, ensure_ascii=False)}\n\n"
            snapshot = await runner(request).get(actor, job_id)
            if snapshot['status'] in TERMINAL:
                return
            yield ': heartbeat\n\n'
            await asyncio.sleep(1)
    return StreamingResponse(generate(), media_type='text/event-stream', headers={'Cache-Control': 'no-store'})
