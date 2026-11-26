from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import Response
from app.contracts import Actor
from app.dependencies.auth import get_actor
from app.features.exports.schemas import ConfirmInput, ExportInput
from app.features.exports import service

router = APIRouter(prefix='/api/v1', tags=['检查与交付'])


@router.post('/works/revisions/{revision_id}/confirm')
async def confirm(revision_id: UUID, body: ConfirmInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await service.confirm(request.app.state.db, request.app.state.settings, actor, revision_id, body.content_hash)


@router.post('/exports', status_code=201)
async def create(body: ExportInput, request: Request, actor: Annotated[Actor, Depends(get_actor)],
                 idempotency_key: Annotated[str, Header(min_length=1, max_length=120)]):
    return await service.create(request.app.state.db, request.app.state.settings, actor, body, idempotency_key)


@router.get('/exports/{export_id}/download')
async def download(export_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    data = await service.download(request.app.state.db, request.app.state.settings, actor, export_id)
    return Response(data, media_type='application/zip', headers={'Content-Disposition': f'attachment; filename="content-{export_id}.zip"', 'Cache-Control': 'private, no-store'})
