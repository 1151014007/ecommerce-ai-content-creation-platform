from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True)
class Actor:
    user_id: UUID


class DomainError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


def require_owner(actor: Actor, owner_id: UUID):
    if actor.user_id != owner_id:
        raise DomainError(404, "not_found", "内容不存在或无权访问")
