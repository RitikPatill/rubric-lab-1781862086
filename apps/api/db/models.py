from datetime import datetime, timezone
from typing import Optional
from sqlmodel import Field, SQLModel


def _now() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Suite(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(unique=True)
    description: str = Field(default="")
    created_at: datetime = Field(default_factory=_now)


class TestCase(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    suite_id: int = Field(foreign_key="suite.id")
    input: str  # serialized JSON
    expected: Optional[str] = Field(default=None)  # serialized JSON, nullable
    tags: Optional[str] = Field(default=None)  # comma-separated
    # JSON array of AnyCheck configs (scorer.checks.AnyCheck discriminated union).
    # Nullable; rows without a rubric are scored as passed=True by evaluate_rubric.
    # NOTE: if you have an existing rubriclab.db, delete it and let create_all() recreate it.
    rubric: Optional[str] = Field(default=None)


class Run(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    suite_id: int = Field(foreign_key="suite.id")
    started_at: datetime = Field(default_factory=_now)
    finished_at: Optional[datetime] = Field(default=None)
    status: str = Field(default="pending")  # pending/running/done/error
    config: str = Field(default="{}")  # JSON blob for agent config snapshot


class CaseResult(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    run_id: int = Field(foreign_key="run.id")
    case_id: int = Field(foreign_key="testcase.id")
    output: Optional[str] = Field(default=None)  # agent output JSON
    rubric_score: Optional[float] = Field(default=None)
    rubric_details: Optional[str] = Field(default=None)  # JSON
    passed: Optional[bool] = Field(default=None)
    error: Optional[str] = Field(default=None)


class Trace(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_result_id: int = Field(foreign_key="caseresult.id")
    kind: str  # llm_call | tool_call | event
    payload: str  # JSON
    started_at: datetime = Field(default_factory=_now)
    duration_ms: Optional[int] = Field(default=None)
    tokens_input: Optional[int] = Field(default=None)
    tokens_output: Optional[int] = Field(default=None)
    cost_usd: Optional[float] = Field(default=None)


class JudgeVerdict(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    case_result_id: int = Field(foreign_key="caseresult.id", unique=True)
    verdict: str  # pass/fail/partial
    score: float
    reasoning: str
    failure_modes: str  # JSON array
