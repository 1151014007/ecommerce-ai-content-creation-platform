from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Request

from app.contracts import Actor
from app.dependencies.auth import get_actor
from app.features.templates.schemas import BatchCommand, BatchRetry, BatchStart
from app.jobs.batches import BatchService

router = APIRouter(prefix='/api/v1/batches', tags=['小批量变体'])


def service(request):
    return BatchService(request.app.state.db, request.app.state.settings)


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
