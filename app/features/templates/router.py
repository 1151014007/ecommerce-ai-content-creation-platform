from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from app.contracts import Actor
from app.dependencies.auth import get_actor
from app.features.templates.models import Template
from app.features.templates.schemas import TemplateInput, FromWork, ApplyTemplate
from app.features.templates.service import save_template, from_work, apply, owned_template, view

router = APIRouter(prefix='/api/v1/templates', tags=['模板配方'])


@router.get('')
async def listing(request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        rows = await s.scalars(select(Template).where(Template.owner_id == actor.user_id).order_by(Template.created_at.desc()).limit(100))
        return [view(t) for t in rows]


@router.post('', status_code=201)
async def create(data: TemplateInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await save_template(request.app.state.db, actor, data)


@router.post('/from-work', status_code=201)
async def create_from(body: FromWork, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await from_work(request.app.state.db, actor, body)


@router.get('/{template_id}')
async def detail(template_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        return view(await owned_template(s, actor, template_id))


@router.put('/{template_id}')
async def update(template_id: UUID, data: TemplateInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await save_template(request.app.state.db, actor, data, template_id)


@router.post('/{template_id}/apply')
async def apply_to(template_id: UUID, body: ApplyTemplate, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await apply(request.app.state.db, actor, template_id, body)
