from uuid import UUID

from pydantic import BaseModel, Field

from app.contracts import CapabilityCommand


class RunInput(BaseModel):
    command: CapabilityCommand
    quote_id: UUID


class JobLease(BaseModel):
    job_id: UUID
    fence: int
    worker_id: str
    command: CapabilityCommand
    plan: dict = Field(default_factory=dict)


class ReconcileInput(BaseModel):
    outcome: str = Field(pattern='^(unknown|not_executed|executed_lost)$')
    no_charge: bool = False
    note: str = Field(min_length=1, max_length=1000)
    credits: str | None = None
