from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlmodel import Session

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

            case_result = update_case_result(
                self._session,
                case_result.id,
                output=result.output,
                error=result.error,
            )
        except Exception as exc:
            assert case_result.id is not None
            case_result = update_case_result(
                self._session,
                case_result.id,
                error=str(exc),
            )

        return case_result
