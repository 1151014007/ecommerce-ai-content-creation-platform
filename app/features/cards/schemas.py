from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field, model_validator


class Fact(BaseModel):
    id: str = Field(min_length=1, max_length=80, pattern=r'^[\w-]+$')
    name: str = Field(min_length=1, max_length=80)
    value: str = Field(min_length=1, max_length=1000)
    confirmed: bool = False
    source: str = Field(default='', max_length=1000)


class CardInput(BaseModel):
    product_name: str = Field(min_length=1, max_length=180)
    sku: str = Field(default='', max_length=100)
    brand: str = Field(default='', max_length=100)
    facts: list[Fact] = Field(default_factory=list, max_length=60)
    asset_ids: list[UUID] = Field(default_factory=list, max_length=30)
    price_valid_until: datetime | None = None

    @model_validator(mode='after')
    def unique_facts(self):
        if len({f.id for f in self.facts}) != len(self.facts):
            raise ValueError('资料参数 ID 不能重复')
        if self.price_valid_until and self.price_valid_until.tzinfo is None:
            raise ValueError('有效期需要时区')
        return self


class CardUpdate(BaseModel):
    expected_revision: int = Field(ge=1)
    data: CardInput
