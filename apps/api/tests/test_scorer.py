"""Tests for the rubric scoring engine (M4)."""
from __future__ import annotations

import json

import pytest
from sqlmodel import Session

from agents.protocol import AgentInput, AgentResult, TraceStep
from db.database import create_db_and_tables, get_engine
from db.repository import (
    create_run,
    create_suite,
    create_test_case,
    list_case_results,
)
from runner.eval_runner import EvalRunner
from scorer.checks import (
    CheckResult,
    ContainsCheck,
    JsonSchemaCheck,
    OutputLengthBetweenCheck,
    RegexMatchCheck,
    ToolWasCalledCheck,
    evaluate_check,
)
from scorer.rubric import RubricResult, evaluate_rubric


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _trace(*tool_names: str) -> list[TraceStep]:
    """Build a trace with the given tool call names."""
    return [
        TraceStep(kind="tool_call", payload={"tool": name, "input": {}, "output": {}})
        for name in tool_names
    ]


# ---------------------------------------------------------------------------
# ContainsCheck
# ---------------------------------------------------------------------------

def test_contains_case_insensitive_pass():
    check = ContainsCheck(type="contains", substring="HELLO")
    result = evaluate_check(check, "hello world", [])
    assert result.passed is True
    assert result.score == 1.0


def test_contains_case_insensitive_fail():
    check = ContainsCheck(type="contains", substring="foobar")
    result = evaluate_check(check, "hello world", [])
    assert result.passed is False
    assert result.score == 0.0


def test_contains_case_sensitive_fail():
    check = ContainsCheck(type="contains", substring="hello", case_sensitive=True)
    result = evaluate_check(check, "Hello world", [])
    assert result.passed is False


def test_contains_case_sensitive_pass():
    check = ContainsCheck(type="contains", substring="Hello", case_sensitive=True)
    result = evaluate_check(check, "Hello world", [])
    assert result.passed is True


# ---------------------------------------------------------------------------
# RegexMatchCheck
# ---------------------------------------------------------------------------

def test_regex_match_pass():
    check = RegexMatchCheck(type="regex_match", pattern=r"\d+")
    result = evaluate_check(check, "answer: 42", [])
    assert result.passed is True
    assert result.score == 1.0


def test_regex_match_fail():
    check = RegexMatchCheck(type="regex_match", pattern=r"\d+")
    result = evaluate_check(check, "no digits here", [])
    assert result.passed is False
    assert result.score == 0.0


def test_regex_invalid_pattern():
    check = RegexMatchCheck(type="regex_match", pattern=r"[invalid")
    result = evaluate_check(check, "some output", [])
    assert result.passed is False
    assert "invalid" in result.detail.lower() or "error" in result.detail.lower()


# ---------------------------------------------------------------------------
# JsonSchemaCheck
# ---------------------------------------------------------------------------

_SIMPLE_SCHEMA = {
    "type": "object",
    "properties": {"result": {"type": "number"}},
    "required": ["result"],
}


def test_json_schema_valid():
    check = JsonSchemaCheck(type="json_schema", schema_def=_SIMPLE_SCHEMA)
    result = evaluate_check(check, json.dumps({"result": 42}), [])
    assert result.passed is True
    assert result.score == 1.0


def test_json_schema_missing_required_field():
    check = JsonSchemaCheck(type="json_schema", schema_def=_SIMPLE_SCHEMA)
    result = evaluate_check(check, json.dumps({"answer": 42}), [])
    assert result.passed is False
    assert result.score == 0.0
    assert "result" in result.detail or "required" in result.detail.lower()


def test_json_schema_non_json_output():
    check = JsonSchemaCheck(type="json_schema", schema_def=_SIMPLE_SCHEMA)
    result = evaluate_check(check, "not valid json {{{", [])
    assert result.passed is False
    assert "not valid json" in result.detail.lower() or "json" in result.detail.lower()


# ---------------------------------------------------------------------------
# ToolWasCalledCheck
# ---------------------------------------------------------------------------

def test_tool_was_called_pass():
    check = ToolWasCalledCheck(type="tool_was_called", tool_name="multiply")
    trace = _trace("add", "multiply")
    result = evaluate_check(check, "", trace)
    assert result.passed is True
    assert result.score == 1.0


def test_tool_was_called_no_tool_calls():
    check = ToolWasCalledCheck(type="tool_was_called", tool_name="multiply")
    result = evaluate_check(check, "output", [])
    assert result.passed is False
    assert result.score == 0.0


def test_tool_was_called_wrong_tool():
    check = ToolWasCalledCheck(type="tool_was_called", tool_name="multiply")
    trace = _trace("add", "subtract")
    result = evaluate_check(check, "", trace)
    assert result.passed is False


# ---------------------------------------------------------------------------
# OutputLengthBetweenCheck
# ---------------------------------------------------------------------------

def test_output_length_within_bounds():
    check = OutputLengthBetweenCheck(type="output_length_between", min_len=5, max_len=100)
    result = evaluate_check(check, "hello world", [])
    assert result.passed is True
    assert result.score == 1.0


def test_output_length_too_short():
    check = OutputLengthBetweenCheck(type="output_length_between", min_len=5, max_len=100)
    result = evaluate_check(check, "hi", [])
    assert result.passed is False
    assert result.score == 0.0


def test_output_length_too_long():
    check = OutputLengthBetweenCheck(type="output_length_between", min_len=1, max_len=5)
    result = evaluate_check(check, "this is way too long", [])
    assert result.passed is False


# ---------------------------------------------------------------------------
# evaluate_rubric
# ---------------------------------------------------------------------------

def test_rubric_empty_checks():
    rr = evaluate_rubric([], "any output", [])
    assert rr.score == 1.0
    assert rr.passed is True
    assert rr.check_results == []


def test_rubric_all_pass():
    checks = [
        ContainsCheck(type="contains", substring="hello"),
        RegexMatchCheck(type="regex_match", pattern=r"\w+"),
    ]
    rr = evaluate_rubric(checks, "hello world", [])
    assert rr.score == 1.0
    assert rr.passed is True
    assert len(rr.check_results) == 2


def test_rubric_one_of_two_fails():
    checks = [
        ContainsCheck(type="contains", substring="hello"),
        ContainsCheck(type="contains", substring="missing"),
    ]
    rr = evaluate_rubric(checks, "hello world", [])
    assert rr.score == pytest.approx(0.5)
    assert rr.passed is False


def test_rubric_all_fail():
    checks = [
        ContainsCheck(type="contains", substring="nope"),
        RegexMatchCheck(type="regex_match", pattern=r"\d{10}"),
    ]
    rr = evaluate_rubric(checks, "hello", [])
    assert rr.score == 0.0
    assert rr.passed is False


# ---------------------------------------------------------------------------
# EvalRunner integration: rubric field on TestCase
# ---------------------------------------------------------------------------

@pytest.fixture()
def session():
    engine = get_engine("sqlite://")
    create_db_and_tables(engine)
    with Session(engine) as s:
        yield s


class _FixedOutputAgent:
    def __init__(self, output: str) -> None:
        self._output = output

    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        return AgentResult(output=self._output, trace=[])


async def test_runner_rubric_pass(session: Session):
    suite = create_suite(session, name="scorer-suite-pass", description="")
    assert suite.id is not None
    rubric = json.dumps([{"type": "contains", "substring": "7"}])
    create_test_case(
        session,
        suite_id=suite.id,
        input=json.dumps({"question": "what is 3+4?"}),
        rubric=rubric,
    )
    run = create_run(session, suite_id=suite.id)
    assert run.id is not None

    agent = _FixedOutputAgent('{"result": 7}')
    runner = EvalRunner(agent=agent, session=session)
    await runner.run_suite(run.id)

    results = list_case_results(session, run.id)
    assert len(results) == 1
    r = results[0]
    assert r.rubric_score == pytest.approx(1.0)
    assert r.passed is True
    assert r.rubric_details is not None
    rr = RubricResult.model_validate_json(r.rubric_details)
    assert rr.passed is True


async def test_runner_rubric_fail(session: Session):
    suite = create_suite(session, name="scorer-suite-fail", description="")
    assert suite.id is not None
    rubric = json.dumps([{"type": "contains", "substring": "7"}])
    create_test_case(
        session,
        suite_id=suite.id,
        input=json.dumps({"question": "what is 3+4?"}),
        rubric=rubric,
    )
    run = create_run(session, suite_id=suite.id)
    assert run.id is not None

    agent = _FixedOutputAgent('{"result": 99}')
    runner = EvalRunner(agent=agent, session=session)
    await runner.run_suite(run.id)

    results = list_case_results(session, run.id)
    assert len(results) == 1
    r = results[0]
    assert r.rubric_score == pytest.approx(0.0)
    assert r.passed is False
