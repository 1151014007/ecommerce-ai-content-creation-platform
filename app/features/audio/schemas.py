from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class SubtitleCue(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    start_ms: int = Field(ge=0, le=120000)
    end_ms: int = Field(gt=0, le=120000)
    text: str = Field(min_length=1, max_length=3000)
    timing_source: Literal['word', 'segment', 'tts_audio', 'manual', 'retimed'] = 'manual'

    @model_validator(mode='after')
    def timing(self):
        if self.end_ms <= self.start_ms:
            raise ValueError('字幕结束时间必须晚于开始时间')
        return self


class AudioParams(BaseModel):
    text: str = Field(default='', max_length=600)
    segments: list[str] = Field(default_factory=list, max_length=3)
    voice: str = Field(default='', max_length=100, pattern=r'^[\w.-]*$')
    speed: float = Field(default=1, ge=.75, le=1.5)
    asset_id: UUID | None = None

    @model_validator(mode='after')
    def bounded_text(self):
        if self.segments and (sum(map(len, self.segments)) > 600 or any(not s.strip() for s in self.segments)):
            raise ValueError('分段配音总计最多 600 字，不能包含空段')
        return self
