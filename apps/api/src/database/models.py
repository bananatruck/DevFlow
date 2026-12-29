"""Runs and what they produced."""

from datetime import UTC, datetime
from uuid import uuid4

from sqlmodel import Field, SQLModel

from src.schemas import RunStatus


def now() -> datetime:
    return datetime.now(UTC)


class Run(SQLModel, table=True):
    __tablename__ = "runs"

    run_id: str = Field(default_factory=lambda: uuid4().hex, primary_key=True)
    feature_request: str
    repo_path: str
    status: str = RunStatus.QUEUED.value
    branch: str | None = None
    tests: str | None = None
    message: str | None = None
    created_at: datetime = Field(default_factory=now, index=True)
    ended_at: datetime | None = None


class Artifact(SQLModel, table=True):
    __tablename__ = "artifacts"

    run_id: str = Field(foreign_key="runs.run_id", primary_key=True)
    kind: str = Field(primary_key=True)  # plan, checklist, diff, test_log or summary
    content: str
