from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.contracts import Actor
from app.dependencies.auth import get_actor
from app.features.assets.service import owned_asset
from app.features.cards.service import owned_revision
from app.features.layouts.schemas import BuildInput
from app.features.layouts.service import PRESETS, build_document

router = APIRouter(prefix='/api/v1/layouts', tags=['设计物料'])


@router.get('/presets')
async def presets(actor: Annotated[Actor, Depends(get_actor)]):
    return PRESETS


@router.post('/build')
async def build(body: BuildInput, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        card = await owned_revision(s, actor, body.card_revision_id)
        if body.foreground_asset_id:
            await owned_asset(s, actor, body.foreground_asset_id)
        doc = build_document(body.kind, card.data, body.foreground_asset_id)
        import re
        color = body.brand_recipe.get('accent_color', '')
        if isinstance(color, str) and re.fullmatch(r'#[0-9a-fA-F]{6}', color):
            for module in doc.modules:
                if module.text_layers:
                    module.text_layers[0].color = color
        return doc.model_dump(mode='json')
