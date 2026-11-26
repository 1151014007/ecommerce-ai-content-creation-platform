from typing import Literal

from pydantic import BaseModel, Field


class TranslateParams(BaseModel):
    language: Literal['zh-CN', 'en']
    fields: list[str] = Field(default_factory=list, max_length=60)


class RatioParams(BaseModel):
    ratio: Literal['1:1', '3:4', '9:16']
