from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Callable

import anthropic

from .protocol import AgentInput, AgentResult, TraceStep

# Pricing for claude-3-5-haiku (per token)
_INPUT_COST = 0.80 / 1_000_000
_OUTPUT_COST = 4.00 / 1_000_000

_TOOLS: list[dict] = [
    {
        "name": "add",
        "description": "Add two numbers",
        "input_schema": {
            "type": "object",
            "properties": {
                "a": {"type": "number", "description": "First operand"},
                "b": {"type": "number", "description": "Second operand"},
            },
            "required": ["a", "b"],
        },
    },
    {
        "name": "subtract",
        "description": "Subtract b from a",
        "input_schema": {
            "type": "object",
            "properties": {
                "a": {"type": "number", "description": "First operand"},
                "b": {"type": "number", "description": "Second operand"},
            },
            "required": ["a", "b"],
        },
    },
    {
        "name": "multiply",
        "description": "Multiply two numbers",
        "input_schema": {
            "type": "object",
            "properties": {
                "a": {"type": "number", "description": "First operand"},
                "b": {"type": "number", "description": "Second operand"},
            },
            "required": ["a", "b"],
        },
    },
    {
        "name": "divide",
        "description": "Divide a by b",
        "input_schema": {
            "type": "object",
            "properties": {
                "a": {"type": "number", "description": "Dividend"},
                "b": {"type": "number", "description": "Divisor"},
            },
            "required": ["a", "b"],
        },
    },
]

_TOOL_FNS: dict[str, Callable[..., float]] = {
    "add": lambda a, b: a + b,
    "subtract": lambda a, b: a - b,
    "multiply": lambda a, b: a * b,
    "divide": lambda a, b: a / b,
}


class CalculatorAgent:
    def __init__(
        self,
        client: anthropic.AsyncAnthropic | None = None,
        model: str = "claude-3-5-haiku-20241022",
    ) -> None:
        self._client = client or anthropic.AsyncAnthropic()
        self._model = model

    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        question = agent_input.input.get("question", str(agent_input.input))
        messages: list[dict] = [{"role": "user", "content": question}]
        trace: list[TraceStep] = []
        final_text = ""

        while True:
            started_at = datetime.now(timezone.utc)
            t0 = time.monotonic()
            response = await self._client.messages.create(
                model=self._model,
                max_tokens=1024,
                tools=_TOOLS,  # type: ignore[arg-type]
                messages=messages,  # type: ignore[arg-type]
            )
            duration_ms = int((time.monotonic() - t0) * 1000)

            tokens_in = response.usage.input_tokens
            tokens_out = response.usage.output_tokens
            cost = tokens_in * _INPUT_COST + tokens_out * _OUTPUT_COST

            # Build content block summaries manually (avoid model_dump)
            content_summary = []
            for block in response.content:
                if block.type == "text":
                    content_summary.append({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    content_summary.append(
                        {
                            "type": "tool_use",
                            "name": block.name,
                            "input": block.input,
                        }
                    )

            trace.append(
                TraceStep(
                    kind="llm_call",
                    payload={
                        "stop_reason": response.stop_reason,
                        "usage": {"input_tokens": tokens_in, "output_tokens": tokens_out},
                        "content": content_summary,
                    },
                    started_at=started_at,
                    duration_ms=duration_ms,
                    tokens_input=tokens_in,
                    tokens_output=tokens_out,
                    cost_usd=cost,
                )
            )

            # Collect tool use blocks
            tool_use_blocks = [b for b in response.content if b.type == "tool_use"]

            if response.stop_reason == "end_turn" or not tool_use_blocks:
                # Extract final text answer
                for block in response.content:
                    if block.type == "text":
                        final_text = block.text
                        break
                break

            # Execute tool calls and build tool_result messages
            assistant_content = []
            for block in response.content:
                if block.type == "text":
                    assistant_content.append({"type": "text", "text": block.text})
                elif block.type == "tool_use":
                    assistant_content.append(
                        {
                            "type": "tool_use",
                            "id": block.id,
                            "name": block.name,
                            "input": block.input,
                        }
                    )

            messages.append({"role": "assistant", "content": assistant_content})

            tool_results = []
            for block in tool_use_blocks:
                name = block.name
                args = block.input
                fn = _TOOL_FNS.get(name)
                if fn is None:
                    tool_output: dict = {"error": f"unknown tool: {name}"}
                else:
                    try:
                        result_val = fn(**args)
                        tool_output = {"result": result_val}
                    except Exception as exc:
                        tool_output = {"error": str(exc)}

                trace.append(
                    TraceStep(
                        kind="tool_call",
                        payload={"tool": name, "input": args, "output": tool_output},
                    )
                )
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(tool_output),
                    }
                )

            messages.append({"role": "user", "content": tool_results})

        return AgentResult(output=json.dumps({"answer": final_text}), trace=trace)
