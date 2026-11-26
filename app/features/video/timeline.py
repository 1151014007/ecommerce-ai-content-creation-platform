from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.features.audio.schemas import SubtitleCue
from app.features.images.schemas import Canvas


class Shot(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    asset_id: UUID
    source_in_ms: int = Field(default=0, ge=0, le=120000)
    duration_ms: int = Field(default=3000, ge=250, le=60000)
    crop: Literal['contain', 'cover'] = 'contain'
    transition: Literal['cut'] = 'cut'
    native_width: int | None = None
    native_height: int | None = None
    origin: str = 'uploaded'
    model: str | None = None
    source_asset_id: UUID | None = None
    prompt: str = ''


class AudioTrack(BaseModel):
    asset_id: UUID
    start_ms: int = Field(default=0, ge=0, le=60000)
    source_in_ms: int = Field(default=0, ge=0, le=120000)
    volume: float = Field(default=1, ge=0, le=1.5)
    loop: bool = False


class TimelineDocument(BaseModel):
    schema_version: int = 1
    kind: str = 'timeline'
    canvas: Canvas = Field(default_factory=lambda: Canvas(width=720, height=1280, color='#ffffff'))
    fps: Literal[24, 25, 30] = 30
    shots: list[Shot] = Field(min_length=1, max_length=20)
    voice: AudioTrack | None = None
    music: AudioTrack | None = None
    subtitles: list[SubtitleCue] = Field(default_factory=list, max_length=120)
    mute: bool = False
    subtitle_size: int = Field(default=36, ge=16, le=96)
    subtitle_source_audio_id: UUID | None = None
    subtitle_review_required: bool = False
    video_asset_id: UUID | None = None
    preview_asset_id: UUID | None = None
    subtitle_asset_id: UUID | None = None

    @property
    def duration_ms(self):
        return sum(s.duration_ms for s in self.shots)

    def shot_starts(self):
        result, offset = [], 0
        for s in self.shots:
            result.append(offset)
            offset += s.duration_ms
        return result

    @model_validator(mode='after')
    def bounded(self):
        if self.duration_ms > 60000:
            raise ValueError('成片最长 60 秒')
        if self.canvas.width > 1920 or self.canvas.height > 1920 or self.canvas.width % 2 or self.canvas.height % 2:
            raise ValueError('视频画布单边最长 1920 像素，宽高须为偶数')
        if len({s.id for s in self.shots}) != len(self.shots):
            raise ValueError('镜头 ID 不能重复')
        if any(c.end_ms > self.duration_ms for c in self.subtitles):
            raise ValueError('字幕超出成片，请先重新校对时间')
        return self


class RenderParams(BaseModel):
    timeline: TimelineDocument | None = None


def reconcile_cues(cues, duration_ms):
    output, changed = [], False
    for cue in cues:
        if cue['start_ms'] >= duration_ms:
            changed = True
            continue
        if cue['end_ms'] > duration_ms:
            cue = {**cue, 'end_ms': duration_ms, 'timing_source': 'manual'}
            changed = True
        output.append(cue)
    return output, changed
