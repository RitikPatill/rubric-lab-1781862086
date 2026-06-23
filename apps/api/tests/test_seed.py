"""Tests for the seed script: idempotency, case counts, rubric validity."""
from __future__ import annotations

import json

import pytest
from pydantic import TypeAdapter
from sqlmodel import Session

from db.database import get_engine, create_db_and_tables
from db.repository import list_suites, list_cases
from scorer.checks import AnyCheck
from seed import seed_database


@pytest.fixture()
def session():
    engine = get_engine("sqlite://")
    create_db_and_tables(engine)
    with Session(engine) as s:
        yield s


def test_seed_creates_three_suites(session):
    seed_database(session)
    suites = list_suites(session)
    assert len(suites) == 3
    assert {s.name for s in suites} == {"rag-faq", "calculator-tools", "multi-step-planner"}


def test_seed_case_counts(session):
    seed_database(session)
    suites = {s.name: s for s in list_suites(session)}

    assert len(list_cases(session, suites["rag-faq"].id)) == 5
    assert len(list_cases(session, suites["calculator-tools"].id)) == 7
    assert len(list_cases(session, suites["multi-step-planner"].id)) == 5


def test_seed_is_idempotent(session):
    seed_database(session)
    seed_database(session)  # second call should be a no-op

    suites = list_suites(session)
    assert len(suites) == 3

    suite_map = {s.name: s for s in suites}
    assert len(list_cases(session, suite_map["rag-faq"].id)) == 5
    assert len(list_cases(session, suite_map["calculator-tools"].id)) == 7
    assert len(list_cases(session, suite_map["multi-step-planner"].id)) == 5


def test_seed_rubrics_parse_as_valid_checks(session):
    seed_database(session)
    adapter = TypeAdapter(list[AnyCheck])

    for suite in list_suites(session):
        for case in list_cases(session, suite.id):
            if case.rubric is not None:
                # Should not raise
                checks = adapter.validate_python(json.loads(case.rubric))
                assert isinstance(checks, list)
