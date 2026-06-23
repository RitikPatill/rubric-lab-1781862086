"""Idempotent seed script — populates the database with three pre-built test suites.

Usage:
    cd apps/api && python seed.py
    # or from repo root:
    python apps/api/seed.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

# Ensure the package root is on sys.path regardless of invocation directory.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sqlmodel import Session

from db.database import get_engine, create_db_and_tables
from db.repository import create_suite, list_suites, create_test_case

_DATA_DIR = Path(__file__).parent / "data"


def _seed_rag_faq(session: Session) -> None:
    suite = create_suite(
        session,
        name="rag-faq",
        description=(
            "Retrieval correctness: does the RAG agent surface the right "
            "document and state the correct fact?"
        ),
    )

    cases = [
        (
            "What is the capital of France?",
            {"answer": "Paris"},
            [{"type": "contains", "substring": "Paris"}],
        ),
        (
            "Who created the Python programming language?",
            {"answer": "Guido van Rossum"},
            [{"type": "contains", "substring": "Guido"}],
        ),
        (
            "What does DNA stand for?",
            {"answer": "Deoxyribonucleic Acid"},
            [{"type": "contains", "substring": "Deoxyribonucleic"}],
        ),
        (
            "At what temperature does water boil?",
            {"answer": "100"},
            [{"type": "contains", "substring": "100"}],
        ),
        (
            "How many bones are in the adult human body?",
            {"answer": "206"},
            [{"type": "contains", "substring": "206"}],
        ),
    ]

    for question, expected_dict, rubric_checks in cases:
        create_test_case(
            session,
            suite_id=suite.id,
            input=json.dumps({"question": question}),
            expected=json.dumps(expected_dict),
            tags="rag,factual",
            rubric=json.dumps(rubric_checks),
        )


def _seed_calculator_tools(session: Session) -> None:
    suite = create_suite(
        session,
        name="calculator-tools",
        description=(
            "Tool selection and arithmetic correctness: does the agent pick "
            "the right operator and compute the right result?"
        ),
    )

    cases = [
        (
            "What is 12 multiplied by 7?",
            {"answer": "84"},
            [
                {"type": "contains", "substring": "84"},
                {"type": "tool_was_called", "tool_name": "multiply"},
            ],
        ),
        (
            "Add 123 and 456",
            {"answer": "579"},
            [
                {"type": "contains", "substring": "579"},
                {"type": "tool_was_called", "tool_name": "add"},
            ],
        ),
        (
            "Subtract 47 from 100",
            {"answer": "53"},
            [
                {"type": "contains", "substring": "53"},
                {"type": "tool_was_called", "tool_name": "subtract"},
            ],
        ),
        (
            "Divide 144 by 12",
            {"answer": "12"},
            [
                {"type": "contains", "substring": "12"},
                {"type": "tool_was_called", "tool_name": "divide"},
            ],
        ),
        (
            "What is 15 plus 25?",
            {"answer": "40"},
            [
                {"type": "contains", "substring": "40"},
                {"type": "tool_was_called", "tool_name": "add"},
            ],
        ),
        (
            "Multiply 9 by 9",
            {"answer": "81"},
            [
                {"type": "contains", "substring": "81"},
                {"type": "tool_was_called", "tool_name": "multiply"},
            ],
        ),
        (
            "What is 200 divided by 8?",
            {"answer": "25"},
            [
                {"type": "contains", "substring": "25"},
                {"type": "tool_was_called", "tool_name": "divide"},
            ],
        ),
    ]

    for question, expected_dict, rubric_checks in cases:
        create_test_case(
            session,
            suite_id=suite.id,
            input=json.dumps({"question": question}),
            expected=json.dumps(expected_dict),
            tags="calculator,tool-use",
            rubric=json.dumps(rubric_checks),
        )


def _seed_multi_step_planner(session: Session) -> None:
    suite = create_suite(
        session,
        name="multi-step-planner",
        description=(
            "Plan quality: does the agent produce a coherent, sufficiently "
            "detailed numbered plan?"
        ),
    )

    cases = [
        (
            "Build and deploy a REST API with Python",
            [
                {"type": "contains", "substring": "step"},
                {"type": "output_length_between", "min_len": 50, "max_len": 10000},
            ],
        ),
        (
            "Learn machine learning from scratch",
            [
                {"type": "contains", "substring": "data"},
                {"type": "output_length_between", "min_len": 50, "max_len": 10000},
            ],
        ),
        (
            "Set up a local Python development environment",
            [
                {"type": "contains", "substring": "install"},
                {"type": "output_length_between", "min_len": 50, "max_len": 10000},
            ],
        ),
        (
            "Organize and run a software sprint",
            [
                {"type": "contains", "substring": "task"},
                {"type": "output_length_between", "min_len": 50, "max_len": 10000},
            ],
        ),
        (
            "Write and publish an open-source Python library",
            [
                {"type": "contains", "substring": "test"},
                {"type": "output_length_between", "min_len": 50, "max_len": 10000},
            ],
        ),
    ]

    for question, rubric_checks in cases:
        create_test_case(
            session,
            suite_id=suite.id,
            input=json.dumps({"question": question}),
            expected=None,
            tags="planner,judge-graded",
            rubric=json.dumps(rubric_checks),
        )


def seed_database(session: Session) -> dict[str, int]:
    """Idempotent. Returns {suite_name: cases_created} for newly created suites."""
    existing = {s.name for s in list_suites(session)}
    created: dict[str, int] = {}

    if "rag-faq" not in existing:
        _seed_rag_faq(session)
        created["rag-faq"] = 5

    if "calculator-tools" not in existing:
        _seed_calculator_tools(session)
        created["calculator-tools"] = 7

    if "multi-step-planner" not in existing:
        _seed_multi_step_planner(session)
        created["multi-step-planner"] = 5

    return created


if __name__ == "__main__":
    engine = get_engine()
    create_db_and_tables(engine)
    with Session(engine) as session:
        created = seed_database(session)
        if created:
            print("Seeded database:")
            for name, n in created.items():
                print(f"  \u2713 {name}: {n} cases")
        else:
            print("Database already seeded — nothing to do.")
