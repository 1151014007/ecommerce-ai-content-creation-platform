from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import Response
from sqlalchemy import select

from app.contracts import Actor
from app.dependencies.auth import get_actor
from app.features.templates.schemas import BatchCommand, BatchRetry, BatchStart, BatchExportInput
from app.features.templates.models import Batch
from app.jobs.batches import BatchService

router = APIRouter(prefix='/api/v1/batches', tags=['小批量变体'])


def service(request):
    return BatchService(request.app.state.db, request.app.state.settings)


@router.get('')
async def listing(request: Request, actor: Annotated[Actor, Depends(get_actor)], work_id: UUID):
    async with request.app.state.db.session() as s:
        rows = await s.scalars(select(Batch).where(Batch.owner_id == actor.user_id, Batch.work_id == work_id).order_by(Batch.created_at.desc()).limit(30))
        return [await service(request).view(s, b) for b in rows]


@router.post('/preview')
async def preview(body: BatchCommand, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await service(request).preview(actor, body)


@router.post('', status_code=202)
async def start(body: BatchStart, request: Request, actor: Annotated[Actor, Depends(get_actor)],
                idempotency_key: Annotated[str, Header(max_length=120)]):
    return await service(request).start(actor, body.command, body.quote_id, idempotency_key)


@router.get('/{batch_id}')
async def detail(batch_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await service(request).get(actor, batch_id)


@router.post('/{batch_id}/retry', status_code=202)
async def retry(batch_id: UUID, body: BatchRetry, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await service(request).retry(actor, batch_id, body)


@router.post('/{batch_id}/export')
async def export(batch_id: UUID, body: BatchExportInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    from app.features.exports.batch import export_batch
    data = await export_batch(request.app.state.db, request.app.state.settings, actor, batch_id, body)
    return Response(data, media_type='application/zip', headers={'Content-Disposition': 'attachment; filename="batch-content.zip"', 'Cache-Control': 'private, no-store'})
