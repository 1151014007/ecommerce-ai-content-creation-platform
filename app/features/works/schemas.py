from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class WorkInput(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    kind: Literal['copy', 'image', 'layout', 'audio', 'video'] = 'copy'
    card_revision_id: UUID | None = None
    asset_ids: list[UUID] = Field(default_factory=list, max_length=100)
    brand_recipe: dict = Field(default_factory=dict)
    document: dict = Field(default_factory=dict)


class WorkUpdate(BaseModel):
    expected_revision: int = Field(ge=1)
    data: WorkInput


class RestoreInput(BaseModel):
    expected_revision: int = Field(ge=1)
    revision_id: UUID
