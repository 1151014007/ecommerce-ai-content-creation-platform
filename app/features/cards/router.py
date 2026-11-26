from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from sqlalchemy import select

from app.contracts import Actor, DomainError
from app.dependencies.auth import get_actor
from app.features.cards.models import ProductCard, CardRevision
from app.features.cards.schemas import CardInput, CardUpdate
from app.features.cards.service import save_card, owned_revision, view

router = APIRouter(prefix='/api/v1/cards', tags=['商品资料'])


@router.post('', status_code=201)
async def create(data: CardInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await save_card(request.app.state.db, actor, None, data)


@router.put('/{card_id}')
async def update(card_id: UUID, body: CardUpdate, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return await save_card(request.app.state.db, actor, card_id, body.data, body.expected_revision)


@router.get('')
async def listing(request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        rs = await s.scalars(select(CardRevision).join(ProductCard).where(ProductCard.owner_id == actor.user_id,
            CardRevision.revision == ProductCard.revision).order_by(ProductCard.created_at.desc()).limit(100))
        return [view(r) for r in rs]


@router.get('/revisions/{revision_id}')
async def revision(revision_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        return view(await owned_revision(s, actor, revision_id))


@router.get('/{card_id}')
async def latest(card_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        r = await s.scalar(select(CardRevision).join(ProductCard).where(ProductCard.owner_id == actor.user_id,
            ProductCard.id == card_id, CardRevision.revision == ProductCard.revision))
        if r is None:
            raise DomainError(404, 'card_missing', '资料不存在')
        return view(r)
