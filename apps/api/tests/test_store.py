"""Pytest coverage for the db store layer (sync SQLModel / SQLite)."""
import json
from datetime import datetime, timezone

import pytest
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session

from db.database import get_engine, create_db_and_tables
from db.repository import (
    create_suite, list_suites, get_suite,
    create_test_case, list_cases, get_case,
    create_run, list_runs, get_run, update_run_status,
    create_case_result, update_case_result, list_case_results,
    create_trace, list_traces,
    create_judge_verdict, get_judge_verdict,
)


@pytest.fixture(scope="module")
def session():
    engine = get_engine("sqlite://")  # in-memory
    create_db_and_tables(engine)
    with Session(engine) as s:
        yield s


# ---------------------------------------------------------------------------
# Suite
# ---------------------------------------------------------------------------

def test_create_and_get_suite(session):
    suite = create_suite(session, name="suite-get", description="A test suite")
    assert suite.id is not None
    fetched = get_suite(session, suite.id)
    assert fetched is not None
    assert fetched.name == "suite-get"
    assert fetched.description == "A test suite"


def test_list_suites(session):
    create_suite(session, name="suite-list-a", description="")
    create_suite(session, name="suite-list-b", description="")
    suites = list_suites(session)
    names = [s.name for s in suites]
    assert "suite-list-a" in names
    assert "suite-list-b" in names


def test_suite_name_unique(session):
    create_suite(session, name="suite-unique", description="")
    with pytest.raises(IntegrityError):
        create_suite(session, name="suite-unique", description="duplicate")
    session.rollback()


def test_get_suite_missing(session):
    assert get_suite(session, 99999) is None


# ---------------------------------------------------------------------------
# TestCase
# ---------------------------------------------------------------------------

def test_create_test_case(session):
    suite = create_suite(session, name="suite-for-cases", description="")
    case = create_test_case(
        session,
        suite_id=suite.id,
        input=json.dumps({"q": "hello"}),
        expected=json.dumps({"a": "world"}),
        tags="smoke,fast",
    )
    assert case.id is not None
    fetched = get_case(session, case.id)
    assert fetched is not None
    assert fetched.suite_id == suite.id
    assert json.loads(fetched.input) == {"q": "hello"}
    assert fetched.tags == "smoke,fast"


def test_list_cases_by_suite(session):
    suite_a = create_suite(session, name="suite-cases-a", description="")
    suite_b = create_suite(session, name="suite-cases-b", description="")
    create_test_case(session, suite_id=suite_a.id, input="{}")
    create_test_case(session, suite_id=suite_a.id, input="{}")
    create_test_case(session, suite_id=suite_b.id, input="{}")

    cases_a = list_cases(session, suite_a.id)
    cases_b = list_cases(session, suite_b.id)
    assert len(cases_a) == 2
    assert len(cases_b) == 1
    assert all(c.suite_id == suite_a.id for c in cases_a)


def test_get_case_missing(session):
    assert get_case(session, 99999) is None


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

def test_create_run_and_update_status(session):
    suite = create_suite(session, name="suite-run", description="")
    run = create_run(session, suite_id=suite.id, config=json.dumps({"model": "claude"}))
    assert run.id is not None
    assert run.status == "pending"
    assert run.finished_at is None

    finished = datetime.now(timezone.utc).replace(tzinfo=None)
    updated = update_run_status(session, run.id, status="done", finished_at=finished)
    assert updated.status == "done"
    assert updated.finished_at is not None


def test_list_runs_by_suite(session):
    suite = create_suite(session, name="suite-runs-list", description="")
    create_run(session, suite_id=suite.id)
    create_run(session, suite_id=suite.id)
    runs = list_runs(session, suite.id)
    assert len(runs) == 2
    assert all(r.suite_id == suite.id for r in runs)


def test_get_run_missing(session):
    assert get_run(session, 99999) is None


# ---------------------------------------------------------------------------
# CaseResult
# ---------------------------------------------------------------------------

def test_create_case_result_and_update(session):
    suite = create_suite(session, name="suite-cr", description="")
    run = create_run(session, suite_id=suite.id)
    case = create_test_case(session, suite_id=suite.id, input="{}")

    result = create_case_result(session, run_id=run.id, case_id=case.id)
    assert result.id is not None
    assert result.passed is None
    assert result.rubric_score is None

    updated = update_case_result(
        session,
        result.id,
        output=json.dumps({"answer": "42"}),
        rubric_score=0.9,
        passed=True,
    )
    assert updated.passed is True
    assert updated.rubric_score == pytest.approx(0.9)
    assert json.loads(updated.output) == {"answer": "42"}


def test_list_case_results(session):
    suite = create_suite(session, name="suite-cr-list", description="")
    run = create_run(session, suite_id=suite.id)
    case = create_test_case(session, suite_id=suite.id, input="{}")
    create_case_result(session, run_id=run.id, case_id=case.id)
    create_case_result(session, run_id=run.id, case_id=case.id)
    results = list_case_results(session, run.id)
    assert len(results) == 2


# ---------------------------------------------------------------------------
# Trace
# ---------------------------------------------------------------------------

def test_create_trace(session):
    suite = create_suite(session, name="suite-trace", description="")
    run = create_run(session, suite_id=suite.id)
    case = create_test_case(session, suite_id=suite.id, input="{}")
    cr = create_case_result(session, run_id=run.id, case_id=case.id)

    trace = create_trace(
        session,
        case_result_id=cr.id,
        kind="llm_call",
        payload=json.dumps({"prompt": "hi"}),
        duration_ms=120,
        tokens_input=10,
        tokens_output=20,
        cost_usd=0.0001,
    )
    assert trace.id is not None
    assert trace.kind == "llm_call"
    assert trace.duration_ms == 120


def test_list_traces(session):
    suite = create_suite(session, name="suite-trace-list", description="")
    run = create_run(session, suite_id=suite.id)
    case = create_test_case(session, suite_id=suite.id, input="{}")
    cr = create_case_result(session, run_id=run.id, case_id=case.id)

    create_trace(session, case_result_id=cr.id, kind="tool_call", payload="{}")
    create_trace(session, case_result_id=cr.id, kind="event", payload="{}")

    traces = list_traces(session, cr.id)
    assert len(traces) == 2
    assert all(t.case_result_id == cr.id for t in traces)


# ---------------------------------------------------------------------------
# JudgeVerdict
# ---------------------------------------------------------------------------

def test_create_judge_verdict(session):
    suite = create_suite(session, name="suite-jv", description="")
    run = create_run(session, suite_id=suite.id)
    case = create_test_case(session, suite_id=suite.id, input="{}")
    cr = create_case_result(session, run_id=run.id, case_id=case.id)

    jv = create_judge_verdict(
        session,
        case_result_id=cr.id,
        verdict="pass",
        score=1.0,
        reasoning="Looks good",
        failure_modes=json.dumps([]),
    )
    assert jv.id is not None
    assert jv.verdict == "pass"

    fetched = get_judge_verdict(session, cr.id)
    assert fetched is not None
    assert fetched.score == pytest.approx(1.0)
    assert fetched.reasoning == "Looks good"


def test_judge_verdict_unique_per_case_result(session):
    suite = create_suite(session, name="suite-jv-unique", description="")
    run = create_run(session, suite_id=suite.id)
    case = create_test_case(session, suite_id=suite.id, input="{}")
    cr = create_case_result(session, run_id=run.id, case_id=case.id)

    create_judge_verdict(
        session,
        case_result_id=cr.id,
        verdict="fail",
        score=0.0,
        reasoning="Bad",
        failure_modes=json.dumps(["hallucination"]),
    )
    with pytest.raises(IntegrityError):
        create_judge_verdict(
            session,
            case_result_id=cr.id,
            verdict="pass",
            score=1.0,
            reasoning="Changed mind",
            failure_modes=json.dumps([]),
        )
    session.rollback()
