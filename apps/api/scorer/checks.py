from __future__ import annotations

import json
import re
from typing import Annotated, Any, Literal, Union

import jsonschema
from pydantic import BaseModel, Field

from agents.protocol import TraceStep


class CheckResult(BaseModel):
    check_type: str
    passed: bool
    score: float  # 0.0 or 1.0 for deterministic checks
    detail: str


class ContainsCheck(BaseModel):
    type: Literal["contains"]
    substring: str
    case_sensitive: bool = False


class RegexMatchCheck(BaseModel):
    type: Literal["regex_match"]
    pattern: str


class JsonSchemaCheck(BaseModel):
    type: Literal["json_schema"]
    schema_def: dict[str, Any]  # named schema_def to avoid collision with Pydantic .schema()


class ToolWasCalledCheck(BaseModel):
    type: Literal["tool_was_called"]
    tool_name: str


class OutputLengthBetweenCheck(BaseModel):
    type: Literal["output_length_between"]
    min_len: int
    max_len: int


AnyCheck = Annotated[
    Union[
        ContainsCheck,
        RegexMatchCheck,
        JsonSchemaCheck,
        ToolWasCalledCheck,
        OutputLengthBetweenCheck,
    ],
    Field(discriminator="type"),
]


def _evaluate_contains(check: ContainsCheck, output: str) -> CheckResult:
    haystack = output if check.case_sensitive else output.lower()
    needle = check.substring if check.case_sensitive else check.substring.lower()
    passed = needle in haystack
    mode = "case-sensitive" if check.case_sensitive else "case-insensitive"
    detail = (
        f"Searched for {check.substring!r} ({mode}) in output of length {len(output)}: "
        + ("found" if passed else "not found")
    )
    return CheckResult(check_type="contains", passed=passed, score=1.0 if passed else 0.0, detail=detail)


def _evaluate_regex(check: RegexMatchCheck, output: str) -> CheckResult:
    try:
        match = re.search(check.pattern, output)
        passed = match is not None
        detail = (
            f"Pattern {check.pattern!r} matched at position {match.start()}"
            if passed
            else f"Pattern {check.pattern!r} did not match"
        )
    except re.error as exc:
        passed = False
        detail = f"Invalid regex pattern {check.pattern!r}: {exc}"
    return CheckResult(check_type="regex_match", passed=passed, score=1.0 if passed else 0.0, detail=detail)


def _evaluate_json_schema(check: JsonSchemaCheck, output: str) -> CheckResult:
    try:
        instance = json.loads(output)
    except json.JSONDecodeError as exc:
        return CheckResult(
            check_type="json_schema",
            passed=False,
            score=0.0,
            detail=f"Output is not valid JSON: {exc}",
        )
    try:
        jsonschema.validate(instance=instance, schema=check.schema_def)
        return CheckResult(check_type="json_schema", passed=True, score=1.0, detail="JSON is valid and conforms to schema")
    except jsonschema.ValidationError as exc:
        return CheckResult(
            check_type="json_schema",
            passed=False,
            score=0.0,
            detail=f"JSON schema validation error: {exc.message}",
        )


def _evaluate_tool_was_called(check: ToolWasCalledCheck, trace: list[TraceStep]) -> CheckResult:
    # Calculator agent records tool calls with payload["tool"] = name
    # Support both "tool" and "name" keys for flexibility
    tool_names_seen = {
        step.payload.get("tool") or step.payload.get("name", "")
        for step in trace
        if step.kind == "tool_call"
    }
    tool_names_seen.discard("")
    passed = check.tool_name in tool_names_seen
    if passed:
        detail = f"Tool {check.tool_name!r} was called (seen: {sorted(tool_names_seen)})"
    else:
        detail = f"Tool {check.tool_name!r} was NOT called (seen: {sorted(tool_names_seen)})"
    return CheckResult(check_type="tool_was_called", passed=passed, score=1.0 if passed else 0.0, detail=detail)


def _evaluate_output_length(check: OutputLengthBetweenCheck, output: str) -> CheckResult:
    length = len(output)
    passed = check.min_len <= length <= check.max_len
    detail = f"Output length {length} {'is' if passed else 'is NOT'} within [{check.min_len}, {check.max_len}]"
    return CheckResult(check_type="output_length_between", passed=passed, score=1.0 if passed else 0.0, detail=detail)


def evaluate_check(check: AnyCheck, output: str, trace: list[TraceStep]) -> CheckResult:
    """Evaluate a single check. Never raises — errors are captured as failed CheckResults."""
    try:
        if isinstance(check, ContainsCheck):
            return _evaluate_contains(check, output)
        elif isinstance(check, RegexMatchCheck):
            return _evaluate_regex(check, output)
        elif isinstance(check, JsonSchemaCheck):
            return _evaluate_json_schema(check, output)
        elif isinstance(check, ToolWasCalledCheck):
            return _evaluate_tool_was_called(check, trace)
        elif isinstance(check, OutputLengthBetweenCheck):
            return _evaluate_output_length(check, output)
        else:
            return CheckResult(
                check_type="unknown",
                passed=False,
                score=0.0,
                detail=f"Unknown check type: {type(check).__name__}",
            )
    except Exception as exc:  # noqa: BLE001
        return CheckResult(
            check_type=getattr(check, "type", "unknown"),
            passed=False,
            score=0.0,
            detail=f"Unexpected error during check evaluation: {exc}",
        )
