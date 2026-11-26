from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select

from app.contracts import Actor, DomainError
from app.dependencies.auth import get_actor
from app.features.assets.models import Asset
from app.features.assets.service import upload_asset, owned_asset, view
from app.features.assets.store import AssetStore

router = APIRouter(prefix='/api/v1/assets', tags=['私有素材'])


@router.post('', status_code=201)
async def upload(request: Request, actor: Annotated[Actor, Depends(get_actor)], file: Annotated[UploadFile, File()],
                 source: Annotated[Literal['user_upload', 'self_created', 'licensed'], Form()] = 'user_upload'):
    return await upload_asset(request.app.state.db, request.app.state.settings, actor, file, source)


@router.get('')
async def listing(request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as session:
        assets = await session.scalars(select(Asset).where(Asset.owner_id == actor.user_id)
                                      .order_by(Asset.created_at.desc()).limit(200))
        return [view(a) for a in assets]


@router.get('/{asset_id}/content')
async def content(asset_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as session:
        a = await owned_asset(session, actor, asset_id)
        path = AssetStore(request.app.state.settings.media_root).path(a.storage_key)
        if not path.is_file():
            raise DomainError(410, 'file_missing', '素材文件已丢失，请重新上传')
        return FileResponse(path, media_type=a.mime, filename=a.name, content_disposition_type='inline',
                            headers={'Cache-Control': 'private, no-store', 'X-Content-Type-Options': 'nosniff'})
