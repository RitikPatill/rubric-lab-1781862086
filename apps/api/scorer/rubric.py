from __future__ import annotations

from pydantic import BaseModel

from agents.protocol import TraceStep
from scorer.checks import AnyCheck, CheckResult, evaluate_check


class RubricResult(BaseModel):
    score: float  # mean of check scores, 0.0–1.0
    passed: bool  # score == 1.0 (all checks passed)
    check_results: list[CheckResult]


def evaluate_rubric(
    checks: list[AnyCheck],
    output: str,
    trace: list[TraceStep],
) -> RubricResult:
    """Run all checks and return an aggregate RubricResult.

    Empty rubric defaults to score=1.0, passed=True (no constraints = vacuously passes).
    """
    if not checks:
        return RubricResult(score=1.0, passed=True, check_results=[])
    results = [evaluate_check(c, output, trace) for c in checks]
    score = sum(r.score for r in results) / len(results)
    return RubricResult(score=score, passed=score == 1.0, check_results=results)
