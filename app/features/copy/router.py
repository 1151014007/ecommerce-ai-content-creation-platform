from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response

from app.contracts import Actor
from app.dependencies.auth import get_actor
from app.features.works.service import owned_work_revision
from app.features.copy.service import markdown, grounding_issues

router = APIRouter(prefix='/api/v1/copy', tags=['文案编辑'])


@router.get('/{revision_id}/check')
async def check(revision_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        r = await owned_work_revision(s, actor, revision_id)
        return {'issues': grounding_issues(r.data['document'].get('blocks', []), r.snapshot['confirmed_facts']),
                'manual_review_required': True}


@router.get('/{revision_id}/download')
async def download(revision_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)], format: str = 'md'):
    async with request.app.state.db.session() as s:
        r = await owned_work_revision(s, actor, revision_id)
        text = markdown(r.data['document']) if format == 'md' else '\n\n'.join(b['text'] for b in r.data['document'].get('blocks', []))
        ext = 'md' if format == 'md' else 'txt'
        return Response(text, media_type='text/plain; charset=utf-8',
            headers={'Content-Disposition': f'attachment; filename="copy-{r.id}.{ext}"', 'Cache-Control': 'private, no-store'})
