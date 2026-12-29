"""What goes in, what the models must answer, and what comes out."""

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field

TestResult = Literal["passed", "failed", "none"]


class RunStatus(StrEnum):
    QUEUED = "queued"
    PLANNING = "planning"
    CHECKLIST = "checklist"
    EXECUTING = "executing"
    VALIDATING = "validating"
    REPAIRING = "repairing"
    SUMMARIZING = "summarizing"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class FeatureRequest(BaseModel):
    description: str = Field(min_length=1)
    repo_path: str = Field(min_length=1)
    base_branch: str | None = None  # the branch you are on, when not given
    test_command: str | None = None  # pytest, when not given and the project has Python tests


# ── What the models answer ──────────────────────────────────────────────


class Plan(BaseModel):
    title: str
    problem_statement: str
    proposed_approach: str
    affected_files: list[str] = []
    estimated_complexity: Literal["low", "medium", "high"] = "medium"
    risks: list[str] = []

    def to_markdown(self) -> str:
        files = "\n".join(f"- `{path}`" for path in self.affected_files) or "None named."
        risks = "\n".join(f"- {risk}" for risk in self.risks) or "None named."
        return (
            f"# {self.title}\n\n{self.problem_statement}\n\n## Approach\n{self.proposed_approach}\n\n"
            f"## Files\n{files}\n\n## Complexity\n{self.estimated_complexity}\n\n## Risks\n{risks}\n"
        )


class ChecklistItem(BaseModel):
    description: str
    file_path: str = Field(min_length=1)
    action: Literal["create", "modify", "delete"]


class Checklist(BaseModel):
    items: list[ChecklistItem] = Field(min_length=1, max_length=20)
    test_strategy: str = ""

    def to_markdown(self, done: int) -> str:
        lines = [
            f"{number}. [{'x' if number <= done else ' '}] **{item.action}** `{item.file_path}`: {item.description}"
            for number, item in enumerate(self.items, 1)
        ]
        return "# Checklist\n\n" + "\n".join(lines) + f"\n\n## How to check\n{self.test_strategy}\n"


class FileChange(BaseModel):
    file_path: str = Field(min_length=1)
    new_content: str


class Summary(BaseModel):
    title: str
    description: str
    verification_steps: list[str] = []
    risk_notes: list[str] = []


# ── What a run gives back ───────────────────────────────────────────────


class RunResult(BaseModel):
    branch: str
    diff: str
    tests: TestResult
    repairs: int
    plan: str
    checklist: str
    test_log: str
    summary: str
    tokens: int


# ── The API ─────────────────────────────────────────────────────────────


class RunCreate(BaseModel):
    feature_request: str = Field(min_length=1)
    repo_path: str = Field(min_length=1)
    base_branch: str | None = None
    test_command: str | None = None
    model_profile: Literal["default", "fast", "quality"] = "default"


class RunOut(BaseModel):
    run_id: str
    feature_request: str
    repo_path: str
    status: RunStatus
    branch: str | None
    tests: TestResult | None
    message: str | None
    created_at: datetime
    ended_at: datetime | None


class RunList(BaseModel):
    runs: list[RunOut]
    total: int


class Artifacts(BaseModel):
    plan: str | None = None
    checklist: str | None = None
    diff: str | None = None
    test_log: str | None = None
    summary: str | None = None
