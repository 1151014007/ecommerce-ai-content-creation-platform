from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


def reject_private_configuration(value):
    if isinstance(value, dict):
        for key, item in value.items():
            if any(x in key.lower() for x in ['api_key', 'access_key', 'secret', 'password', 'authorization', 'signed_url']):
                raise ValueError('模板不能保存凭据或临时授权信息')
            reject_private_configuration(item)
    elif isinstance(value, list):
        for item in value:
            reject_private_configuration(item)
    elif isinstance(value, str) and any(x in value.lower() for x in ['x-tos-signature', 'x-amz-signature', 'ossaccesskeyid=', 'signature=']):
        raise ValueError('模板不能保存临时签名链接')


class TemplateInput(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    kind: Literal['copy', 'image', 'layout', 'audio', 'video']
    document: dict
    brand_recipe: dict = Field(default_factory=dict)
    source_card_revision_id: UUID | None = None
    expected_revision: int = Field(default=0, ge=0)

    @model_validator(mode='after')
    def clean(self):
        reject_private_configuration(self.document)
        reject_private_configuration(self.brand_recipe)
        return self


class FromWork(BaseModel):
    revision_id: UUID
    name: str = Field(min_length=1, max_length=100)


class ApplyTemplate(BaseModel):
    base_revision_id: UUID
    expected_revision: int = Field(ge=1)


class Variant(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    operation: str = Field(max_length=80)
    params: dict = Field(default_factory=dict)


class BatchCommand(BaseModel):
    work_id: UUID
    base_revision_id: UUID
    card_revision_id: UUID
    variants: list[Variant] = Field(min_length=1, max_length=3)


class BatchStart(BaseModel):
    command: BatchCommand
    quote_id: UUID


class BatchRetry(BaseModel):
    item_ids: list[UUID] = Field(min_length=1, max_length=3)
    quote_id: UUID | None = None


class BatchExportInput(BaseModel):
    content_hashes: dict[UUID, str] = Field(min_length=1, max_length=3)
