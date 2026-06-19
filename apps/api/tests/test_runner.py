"""Tests for EvalRunner."""
from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from agents.protocol import AgentInput, AgentResult, TraceStep
from db.database import create_db_and_tables, get_engine
from db.repository import (
    create_case_result,
    create_run,
    create_suite,
    create_test_case,
    get_run,
    list_case_results,
    list_traces,
)
from runner.eval_runner import EvalRunner


@pytest.fixture()
def session():
    engine = get_engine("sqlite://")  # in-memory
    create_db_and_tables(engine)
    with Session(engine) as s:
        yield s


# Simple dummy agent that always succeeds
class _OkAgent:
    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        return AgentResult(
            output='{"answer":"ok"}',
            trace=[TraceStep(kind="event", payload={})],
        )


# Agent that raises on first call, succeeds thereafter
class _FailFirstAgent:
    def __init__(self) -> None:
        self._calls = 0

    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        self._calls += 1
        if self._calls == 1:
            raise RuntimeError("boom")
        return AgentResult(output='{"answer":"ok"}', trace=[])


# Agent that returns a trace step with specific token/cost fields
class _TracedAgent:
    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        return AgentResult(
            output='{"answer":"ok"}',
            trace=[
                TraceStep(
                    kind="llm_call",
                    payload={"model": "test"},
                    tokens_input=10,
                    tokens_output=5,
                    cost_usd=0.00001,
                )
            ],
        )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

async def test_run_suite_happy_path(session):
    suite = create_suite(session, name="suite-runner-happy", description="")
    assert suite.id is not None
    create_test_case(session, suite_id=suite.id, input=json.dumps({"q": "a"}))
    create_test_case(session, suite_id=suite.id, input=json.dumps({"q": "b"}))
    run = create_run(session, suite_id=suite.id)
    assert run.id is not None

    runner = EvalRunner(agent=_OkAgent(), session=session)
    finished_run = await runner.run_suite(run.id)

    assert finished_run.status == "done"
    assert finished_run.finished_at is not None

    results = list_case_results(session, run.id)
    assert len(results) == 2
    assert all(r.output == '{"answer":"ok"}' for r in results)

    # Each case result should have 1 trace (the event step)
    total_traces = sum(len(list_traces(session, r.id)) for r in results)
    assert total_traces == 2


async def test_run_suite_agent_error_continues(session):
    suite = create_suite(session, name="suite-runner-fail", description="")
    assert suite.id is not None
    create_test_case(session, suite_id=suite.id, input=json.dumps({"q": "1"}))
    create_test_case(session, suite_id=suite.id, input=json.dumps({"q": "2"}))
    run = create_run(session, suite_id=suite.id)
    assert run.id is not None

    runner = EvalRunner(agent=_FailFirstAgent(), session=session)
    finished_run = await runner.run_suite(run.id)

    assert finished_run.status == "done"

    results = list_case_results(session, run.id)
    assert len(results) == 2

    errored = [r for r in results if r.error is not None]
    succeeded = [r for r in results if r.output is not None]
    assert len(errored) == 1
    assert len(succeeded) == 1


async def test_run_case_persists_trace_fields(session):
    suite = create_suite(session, name="suite-runner-trace", description="")
    assert suite.id is not None
    case = create_test_case(session, suite_id=suite.id, input=json.dumps({"q": "hi"}))
    run = create_run(session, suite_id=suite.id)
    assert run.id is not None

    runner = EvalRunner(agent=_TracedAgent(), session=session)
    case_result = await runner.run_case(run.id, case)
    assert case_result.id is not None

    traces = list_traces(session, case_result.id)
    assert len(traces) == 1
    t = traces[0]
    assert t.tokens_input == 10
    assert t.tokens_output == 5
    assert t.cost_usd == pytest.approx(0.00001)


async def test_run_suite_missing_run_raises(session):
    runner = EvalRunner(agent=_OkAgent(), session=session)
    with pytest.raises(ValueError):
        await runner.run_suite(99999)
