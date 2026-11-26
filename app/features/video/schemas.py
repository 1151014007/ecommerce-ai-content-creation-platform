from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ShotParams(BaseModel):
    asset_id: UUID
    prompt: str = Field(min_length=1, max_length=3000)
    duration: Literal[3, 5] = 5
    resolution: Literal['480P', '720P'] = '720P'
    ratio: Literal['adaptive', '1:1', '3:4', '9:16', '16:9'] = 'adaptive'
    replace_shot_id: str | None = Field(default=None, max_length=100)
