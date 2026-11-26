from uuid import UUID

from sqlalchemy import select

from app.contracts import DomainError
from app.features.assets.service import owned_asset
from app.features.cards.models import ProductCard, CardRevision


def view(r):
    return {'id': str(r.id), 'card_id': str(r.card_id), 'revision': r.revision, 'data': r.data}


async def owned_revision(session, actor, revision_id):
    r = await session.scalar(select(CardRevision).join(ProductCard).where(
        CardRevision.id == revision_id, ProductCard.owner_id == actor.user_id))
    if r is None:
        raise DomainError(404, 'card_missing', '资料不存在')
    return r


async def save_card(db, actor, card_id: UUID | None, data, expected_revision=0):
    async with db.session() as session:
        if card_id:
            card = await session.scalar(select(ProductCard).where(ProductCard.id == card_id,
                ProductCard.owner_id == actor.user_id).with_for_update())
            if card is None:
                raise DomainError(404, 'card_missing', '资料不存在')
        else:
            card = ProductCard(owner_id=actor.user_id, revision=0)
            session.add(card)
            await session.flush()
        if card.revision != expected_revision:
            raise DomainError(409, 'revision_conflict', '资料已更新，请刷新后再编辑')
        for asset_id in data.asset_ids:
            await owned_asset(session, actor, asset_id)
        card.revision += 1
        r = CardRevision(card_id=card.id, revision=card.revision, data=data.model_dump(mode='json'))
        session.add(r)
        await session.flush()
        return view(r)
