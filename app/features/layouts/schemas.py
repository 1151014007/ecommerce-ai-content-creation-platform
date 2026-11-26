from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.features.images.schemas import Canvas, Transform, TextLayer


class LayoutModule(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    title: str = Field(max_length=100)
    height: int = Field(ge=128, le=2500)
    color: str = Field(default='#ffffff', pattern=r'^#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?$')
    foreground_asset_id: UUID | None = None
    background_asset_id: UUID | None = None
    logo_asset_id: UUID | None = None
    transform: Transform = Field(default_factory=Transform)
    text_layers: list[TextLayer] = Field(default_factory=list, max_length=30)


class LayoutDocument(BaseModel):
    schema_version: int = 1
    kind: Literal['main', 'selling', 'detail', 'poster', 'cover', 'live_overlay', 'banner']
    canvas: Canvas = Field(default_factory=Canvas)
    modules: list[LayoutModule] = Field(min_length=1, max_length=12)
    preview_asset_id: UUID | None = None
    source_asset_id: UUID | None = None

    @model_validator(mode='after')
    def dimensions(self):
        height = sum(m.height for m in self.modules)
        self.canvas = Canvas(width=self.canvas.width, height=height, color=self.canvas.color)
        if len({m.id for m in self.modules}) != len(self.modules):
            raise ValueError('模块 ID 不能重复')
        return self


class BuildInput(BaseModel):
    kind: Literal['main', 'selling', 'detail', 'poster', 'cover', 'live_overlay', 'banner']
    card_revision_id: UUID
    foreground_asset_id: UUID | None = None
    brand_recipe: dict = Field(default_factory=dict)


class RenderParams(BaseModel):
    layout: LayoutDocument | None = None
