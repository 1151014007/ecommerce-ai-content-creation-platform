from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from app.contracts import Actor
from app.dependencies.auth import get_actor
from app.features.works.models import Work, WorkRevision
from app.features.works.schemas import WorkInput, WorkUpdate, RestoreInput
from app.features.works.service import save_work, restore_work, owned_work, owned_work_revision, view

router = APIRouter(prefix='/api/v1/works', tags=['作品版本'])


@router.post('', status_code=201)
async def create(data: WorkInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await save_work(request.app.state.db, actor, None, data)


@router.put('/{work_id}')
async def update(work_id: UUID, data: WorkUpdate, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await save_work(request.app.state.db, actor, work_id, data.data, data.expected_revision)


@router.post('/{work_id}/restore')
async def restore(work_id: UUID, data: RestoreInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await restore_work(request.app.state.db, actor, work_id, data)


@router.get('')
async def listing(request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        rows = await s.scalars(select(WorkRevision).join(Work, Work.current_revision_id == WorkRevision.id).where(
            Work.owner_id == actor.user_id).order_by(Work.created_at.desc()).limit(200))
        return [view(r) for r in rows]


@router.get('/revisions/{revision_id}')
async def revision(revision_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        return view(await owned_work_revision(s, actor, revision_id))


@router.get('/{work_id}/revisions')
async def revisions(work_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        await owned_work(s, actor, work_id)
        rows = await s.scalars(select(WorkRevision).where(WorkRevision.work_id == work_id).order_by(WorkRevision.revision.desc()))
        return [view(r) for r in rows]


@router.get('/{work_id}')
async def latest(work_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        w = await owned_work(s, actor, work_id)
        r = await owned_work_revision(s, actor, w.current_revision_id)
        result = view(r)
        result['head_revision'] = w.revision
        return result
