from dataclasses import dataclass
from uuid import UUID
from pydantic import BaseModel, Field


@dataclass(frozen=True)
class Actor:
    user_id: UUID


class CapabilityCommand(BaseModel):
    operation: str = Field(min_length=1, max_length=80)
    work_id: UUID
    base_revision_id: UUID
    params: dict = Field(default_factory=dict)


class ResultRef(BaseModel):
    asset_ids: list[UUID] = Field(default_factory=list)
    proposed_revision_id: UUID | None = None


class DomainError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


def require_owner(actor: Actor, owner_id: UUID):
    if actor.user_id != owner_id:
        raise DomainError(404, "not_found", "内容不存在或无权访问")
