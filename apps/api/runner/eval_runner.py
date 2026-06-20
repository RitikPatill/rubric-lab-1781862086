from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlmodel import Session

from pydantic import TypeAdapter

from agents.protocol import AgentInput, AgentProtocol
from db.models import CaseResult, Run, TestCase
from db.repository import (
    create_case_result,
    create_trace,
    get_run,
    list_cases,
    update_case_result,
    update_run_status,
)
from scorer import AnyCheck, evaluate_rubric


class EvalRunner:
    def __init__(self, agent: AgentProtocol, session: Session) -> None:
        self._agent = agent
        self._session = session

    async def run_suite(self, run_id: int) -> Run:
        run = get_run(self._session, run_id)
        if run is None:
            raise ValueError(f"Run {run_id} not found")

        assert run.id is not None
        try:
            update_run_status(self._session, run.id, "running")
            cases = list_cases(self._session, run.suite_id)
            for case in cases:
                await self.run_case(run.id, case)
            run = update_run_status(
                self._session,
                run.id,
                "done",
                finished_at=datetime.now(timezone.utc).replace(tzinfo=None),
            )
        except Exception:
            assert run.id is not None
            update_run_status(self._session, run.id, "error")
            raise

        return run

    async def run_case(self, run_id: int, case: TestCase) -> CaseResult:
        assert case.id is not None

        # Fetch run config
        run = get_run(self._session, run_id)
        assert run is not None
        config: dict = json.loads(run.config) if run.config else {}

        case_result = create_case_result(self._session, run_id=run_id, case_id=case.id)
        assert case_result.id is not None

        try:
            agent_input = AgentInput(input=json.loads(case.input), config=config)
            result = await self._agent(agent_input)

            for step in result.trace:
                create_trace(
                    self._session,
                    case_result.id,
                    step.kind,
                    json.dumps(step.payload),
                    started_at=step.started_at,
                    duration_ms=step.duration_ms,
                    tokens_input=step.tokens_input,
                    tokens_output=step.tokens_output,
                    cost_usd=step.cost_usd,
                )

            rubric_score: float | None = None
            rubric_details: str | None = None
            passed: bool | None = None

            if case.rubric:
                raw_checks = json.loads(case.rubric)
                _adapter = TypeAdapter(AnyCheck)
                checks = [_adapter.validate_python(c) for c in raw_checks]
                rr = evaluate_rubric(checks, result.output, result.trace)
                rubric_score = rr.score
                rubric_details = rr.model_dump_json()
                passed = rr.passed

            case_result = update_case_result(
                self._session,
                case_result.id,
                output=result.output,
                error=result.error,
                rubric_score=rubric_score,
                rubric_details=rubric_details,
                passed=passed,
            )
        except Exception as exc:
            assert case_result.id is not None
            case_result = update_case_result(
                self._session,
                case_result.id,
                error=str(exc),
            )

        return case_result
