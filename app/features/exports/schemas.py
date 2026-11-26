from uuid import UUID
from pydantic import BaseModel, Field


class ConfirmInput(BaseModel):
    content_hash: str = Field(pattern=r'^[a-f0-9]{64}$')


class ExportSelection(BaseModel):
    text: bool = True
    images: bool = True
    video: bool = True
    audio: bool = True
    srt: bool = True
    editable: bool = True


class ExportInput(BaseModel):
    revision_id: UUID
    selection: ExportSelection = Field(default_factory=ExportSelection)
