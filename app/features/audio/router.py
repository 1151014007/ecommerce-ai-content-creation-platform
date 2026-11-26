from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request
from fastapi.responses import Response
from pydantic import BaseModel, Field

from app.contracts import Actor, DomainError
from app.dependencies.auth import get_actor
from app.features.assets.service import owned_asset
from app.features.audio.schemas import SubtitleCue
from app.features.audio.service import VOICES
from app.features.audio.subtitles import to_srt, validate_cues
from app.features.works.schemas import WorkInput
from app.features.works.service import owned_work_revision, save_work

router = APIRouter(prefix='/api/v1/audio', tags=['配音与字幕'])


@router.get('/options')
async def options(request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    return {'voices': VOICES, 'default_voice': request.app.state.settings.tts_voice, 'max_characters': 600, 'max_parts': 3}


class CueUpdate(BaseModel):
    expected_revision: int = Field(ge=1)
    cues: list[SubtitleCue] = Field(max_length=500)


async def checked_document(session, actor, revision_id, cues=None):
    r = await owned_work_revision(session, actor, revision_id)
    if not r.data['document'].get('audio_asset_id'):
        raise DomainError(422, 'audio_result_required', '请先生成配音或完成转写，再导出字幕')
    audio = await owned_asset(session, actor, UUID(r.data['document']['audio_asset_id']))
    validated = cues if cues is not None else [SubtitleCue.model_validate(c) for c in r.data['document'].get('cues', [])]
    validate_cues(validated, round(audio.info['duration'] * 1000))
    return r, validated


@router.get('/{revision_id}/srt')
async def srt(revision_id: UUID, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        r, cues = await checked_document(s, actor, revision_id)
        return Response(to_srt(cues), media_type='text/plain; charset=utf-8',
            headers={'Content-Disposition': f'attachment; filename="subtitles-{r.id}.srt"', 'Cache-Control': 'private, no-store'})


@router.put('/{revision_id}/cues')
async def update(revision_id: UUID, body: CueUpdate, request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    async with request.app.state.db.session() as s:
        r, cues = await checked_document(s, actor, revision_id, body.cues)
        data = WorkInput.model_validate(r.data)
        data.document = {**data.document, 'cues': [c.model_dump() for c in cues]}
    return await save_work(request.app.state.db, actor, r.work_id, data, body.expected_revision)
