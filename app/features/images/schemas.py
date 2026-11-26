from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class Canvas(BaseModel):
    width: int = Field(default=1080, ge=64, le=4096)
    height: int = Field(default=1080, ge=64, le=8000)
    color: str = Field(default='#ffffff', pattern=r'^#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?$')

    @model_validator(mode='after')
    def pixels(self):
        if self.width * self.height > 32_000_000:
            raise ValueError('画布超过 3200 万像素')
        return self


class Transform(BaseModel):
    x: int = Field(default=180, ge=-4096, le=8000)
    y: int = Field(default=220, ge=-8000, le=8000)
    width: int = Field(default=720, ge=1, le=8000)
    height: int = Field(default=720, ge=1, le=8000)


class TextLayer(BaseModel):
    id: str = Field(min_length=1, max_length=100)
    text: str = Field(default='', max_length=5000)
    x: int = Field(default=60, ge=0, le=4096)
    y: int = Field(default=60, ge=0, le=8000)
    width: int = Field(default=960, ge=1, le=4096)
    font_size: int = Field(default=52, ge=10, le=260)
    color: str = Field(default='#292a30', pattern=r'^#[0-9a-fA-F]{6}$')
    align: Literal['left', 'center', 'right'] = 'left'


class ImageLayout(BaseModel):
    schema_version: int = 1
    kind: str = 'product_image'
    canvas: Canvas = Field(default_factory=Canvas)
    foreground_asset_id: UUID | None = None
    background_asset_id: UUID | None = None
    logo_asset_id: UUID | None = None
    transform: Transform = Field(default_factory=Transform)
    text_layers: list[TextLayer] = Field(default_factory=list, max_length=30)
    preview_asset_id: UUID | None = None
    source_asset_id: UUID | None = None


class ImageParams(BaseModel):
    asset_id: UUID | None = None
    prompt: str = Field(default='', max_length=3000)
    size: Literal['1024*1024', '768*1024', '1024*768'] = '1024*1024'
    layout: ImageLayout | None = None
    region: tuple[int, int, int, int] | None = None
    allow_product_change: bool = False
    edit_target: Literal['background', 'flatten'] = 'background'
