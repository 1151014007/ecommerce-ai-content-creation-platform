from typing import Literal

from pydantic import BaseModel, Field

CopyKind = Literal['title', 'selling_points', 'detail', 'social', 'video_script', 'live_script']


class CopyParams(BaseModel):
    kind: CopyKind = 'selling_points'
    language: Literal['zh-CN', 'en'] = 'zh-CN'
    channel: str = Field(default='通用电商', max_length=80)
    tone: str = Field(default='简洁、具体、有画面感', max_length=150)
    instruction: str = Field(default='', max_length=6000)
    block_id: str | None = Field(default=None, max_length=100)


class CopyBlock(BaseModel):
    id: str = Field(default='', max_length=100)
    type: Literal['heading', 'paragraph', 'bullet', 'scene', 'dialogue'] = 'paragraph'
    text: str = Field(min_length=1, max_length=8000)
    fact_refs: list[str] = Field(default_factory=list, max_length=60)


class CopyOutput(BaseModel):
    blocks: list[CopyBlock] = Field(min_length=1, max_length=30)
