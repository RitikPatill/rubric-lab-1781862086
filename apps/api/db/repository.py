from datetime import datetime
from typing import Any, Optional
from sqlmodel import Session, select

from .models import Suite, TestCase, Run, CaseResult, Trace, JudgeVerdict


# ---------------------------------------------------------------------------
# Suite
# ---------------------------------------------------------------------------

def create_suite(session: Session, name: str, description: str = "") -> Suite:
    suite = Suite(name=name, description=description)
    session.add(suite)
    session.commit()
    session.refresh(suite)
    return suite


def list_suites(session: Session) -> list[Suite]:
    return list(session.exec(select(Suite)).all())


def get_suite(session: Session, suite_id: int) -> Optional[Suite]:
    return session.get(Suite, suite_id)


# ---------------------------------------------------------------------------
# TestCase
# ---------------------------------------------------------------------------

def create_test_case(
    session: Session,
    suite_id: int,
    input: str,
    expected: Optional[str] = None,
    tags: Optional[str] = None,
    rubric: Optional[str] = None,
) -> TestCase:
    case = TestCase(suite_id=suite_id, input=input, expected=expected, tags=tags, rubric=rubric)
    session.add(case)
    session.commit()
    session.refresh(case)
    return case


def list_cases(session: Session, suite_id: int) -> list[TestCase]:
    return list(session.exec(select(TestCase).where(TestCase.suite_id == suite_id)).all())


def get_case(session: Session, case_id: int) -> Optional[TestCase]:
    return session.get(TestCase, case_id)


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

def create_run(session: Session, suite_id: int, config: str = "{}") -> Run:
    run = Run(suite_id=suite_id, config=config)
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


def list_runs(session: Session, suite_id: int) -> list[Run]:
    return list(session.exec(select(Run).where(Run.suite_id == suite_id)).all())


def get_run(session: Session, run_id: int) -> Optional[Run]:
    return session.get(Run, run_id)


def update_run_status(
    session: Session,
    run_id: int,
    status: str,
    finished_at: Optional[datetime] = None,
) -> Run:
    run = session.exec(select(Run).where(Run.id == run_id)).one()
    run.status = status
    if finished_at is not None:
        run.finished_at = finished_at
    session.add(run)
    session.commit()
    session.refresh(run)
    return run


# ---------------------------------------------------------------------------
# CaseResult
# ---------------------------------------------------------------------------

def create_case_result(session: Session, run_id: int, case_id: int) -> CaseResult:
    result = CaseResult(run_id=run_id, case_id=case_id)
    session.add(result)
    session.commit()
    session.refresh(result)
    return result


def update_case_result(session: Session, id: int, **kwargs: Any) -> CaseResult:
    result = session.exec(select(CaseResult).where(CaseResult.id == id)).one()
    for key, value in kwargs.items():
        setattr(result, key, value)
    session.add(result)
    session.commit()
    session.refresh(result)
    return result


def list_case_results(session: Session, run_id: int) -> list[CaseResult]:
    return list(session.exec(select(CaseResult).where(CaseResult.run_id == run_id)).all())


# ---------------------------------------------------------------------------
# Trace
# ---------------------------------------------------------------------------

def create_trace(
    session: Session,
    case_result_id: int,
    kind: str,
    payload: str,
    **kwargs: Any,
) -> Trace:
    trace = Trace(case_result_id=case_result_id, kind=kind, payload=payload, **kwargs)
    session.add(trace)
    session.commit()
    session.refresh(trace)
    return trace


def list_traces(session: Session, case_result_id: int) -> list[Trace]:
    return list(
        session.exec(select(Trace).where(Trace.case_result_id == case_result_id)).all()
    )


# ---------------------------------------------------------------------------
# JudgeVerdict
# ---------------------------------------------------------------------------

def create_judge_verdict(
    session: Session,
    case_result_id: int,
    verdict: str,
    score: float,
    reasoning: str,
    failure_modes: str,
) -> JudgeVerdict:
    jv = JudgeVerdict(
        case_result_id=case_result_id,
        verdict=verdict,
        score=score,
        reasoning=reasoning,
        failure_modes=failure_modes,
    )
    session.add(jv)
    session.commit()
    session.refresh(jv)
    return jv


def get_judge_verdict(session: Session, case_result_id: int) -> Optional[JudgeVerdict]:
    return session.exec(
        select(JudgeVerdict).where(JudgeVerdict.case_result_id == case_result_id)
    ).first()
