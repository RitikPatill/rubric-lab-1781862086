from __future__ import annotations

import json
import time
from datetime import datetime, timezone

import anthropic

from .protocol import AgentInput, AgentResult, TraceStep

_INPUT_COST = 0.80 / 1_000_000
_OUTPUT_COST = 4.00 / 1_000_000

_SYSTEM_PROMPT = (
    "You are a planning assistant. Given a goal, produce a clear numbered "
    "step-by-step plan. Be concise but complete."
)


class PlannerAgent:
    def __init__(
        self,
        client: anthropic.AsyncAnthropic | None = None,
        model: str = "claude-3-5-haiku-20241022",
    ) -> None:
        self._client = client or anthropic.AsyncAnthropic()
        self._model = model

    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        goal = agent_input.input.get("question", str(agent_input.input))
        trace: list[TraceStep] = []

        started_at = datetime.now(timezone.utc)
        t0 = time.monotonic()
        response = await self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": goal}],
        )
        duration_ms = int((time.monotonic() - t0) * 1000)

        tokens_in = response.usage.input_tokens
        tokens_out = response.usage.output_tokens
        cost = tokens_in * _INPUT_COST + tokens_out * _OUTPUT_COST

        plan_text = ""
        for block in response.content:
            if block.type == "text":
                plan_text = block.text
                break

        trace.append(
            TraceStep(
                kind="llm_call",
                payload={
                    "stop_reason": response.stop_reason,
                    "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out},
                },
                started_at=started_at,
                duration_ms=duration_ms,
                tokens_input=tokens_in,
                tokens_output=tokens_out,
                cost_usd=cost,
            )
        )

        return AgentResult(
            output=json.dumps({"plan": plan_text}),
            trace=trace,
        )
