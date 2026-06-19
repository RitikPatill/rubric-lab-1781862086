from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from typing import Protocol, runtime_checkable

from pydantic import BaseModel, Field


class TraceStep(BaseModel):
    kind: str  # "llm_call" | "tool_call" | "event"
    payload: dict[str, Any]
    started_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    duration_ms: int | None = None
    tokens_input: int | None = None
    tokens_output: int | None = None
    cost_usd: float | None = None


class AgentInput(BaseModel):
    input: dict[str, Any]
    config: dict[str, Any] = Field(default_factory=dict)


class AgentResult(BaseModel):
    output: str  # JSON string stored verbatim in CaseResult.output
    trace: list[TraceStep] = Field(default_factory=list)
    error: str | None = None


@runtime_checkable
class AgentProtocol(Protocol):
    async def __call__(self, agent_input: AgentInput) -> AgentResult: ...
