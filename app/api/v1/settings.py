import shutil
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, Request

from app.contracts import Actor
from app.dependencies.auth import get_actor

router = APIRouter(prefix='/api/v1/settings', tags=['配置状态'])


@router.get('/status')
async def status(request: Request, actor: Annotated[Actor, Depends(get_actor)]):
    cfg = request.app.state.settings
    return {'model_configured': bool(cfg.dashscope_api_key.get_secret_value()),
            'answer_model': cfg.answer_model, 'image_model': cfg.image_model, 'video_model': cfg.video_model,
            'tts_model': cfg.tts_model, 'asr_model': cfg.asr_model,
            'storage_configured': bool(cfg.tos_access_key.get_secret_value() and cfg.tos_secret_key.get_secret_value() and cfg.tos_bucket),
            'cloud_enabled': cfg.cloud_enabled, 'cloud_bulk_enabled': cfg.cloud_bulk_enabled,
            'per_job': str(cfg.cloud_max_estimated_credits_per_job), 'daily': str(cfg.cloud_daily_limit_credits),
            'media_tools': bool(shutil.which(cfg.ffmpeg_bin) and shutil.which(cfg.ffprobe_bin)),
            'font_ready': bool(cfg.chinese_font_path and Path(cfg.chinese_font_path).is_file())}
