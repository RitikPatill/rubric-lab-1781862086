from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from typing import Any

import anthropic

from .protocol import AgentInput, AgentResult, TraceStep

_INPUT_COST = 0.80 / 1_000_000
_OUTPUT_COST = 4.00 / 1_000_000


def _score(query: str, doc_text: str) -> float:
    """Jaccard token overlap between query and document."""
    q_words = set(query.lower().split())
    d_words = set(doc_text.lower().split())
    if not q_words:
        return 0.0
    return len(q_words & d_words) / max(len(q_words), 1)


class RagAgent:
    def __init__(
        self,
        documents: list[dict[str, Any]],
        client: anthropic.AsyncAnthropic | None = None,
        model: str = "claude-3-5-haiku-20241022",
        top_k: int = 3,
    ) -> None:
        self._documents = documents
        self._client = client or anthropic.AsyncAnthropic()
        self._model = model
        self._top_k = top_k

    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        query = agent_input.input.get("question", str(agent_input.input))
        trace: list[TraceStep] = []

        # Retrieve top-k documents by Jaccard score
        scored = [
            (doc, _score(query, doc["text"])) for doc in self._documents
        ]
        scored.sort(key=lambda x: x[1], reverse=True)
        top_docs = scored[: self._top_k]
        retrieved_ids = [doc["id"] for doc, _ in top_docs]

        trace.append(
            TraceStep(
                kind="event",
                payload={
                    "event": "retrieval",
                    "query": query,
                    "retrieved_ids": retrieved_ids,
                },
            )
        )

        # Build context-stuffed prompt
        context_parts = []
        for doc, _ in top_docs:
            context_parts.append(f"[{doc['id']}] {doc['text']}")
        context = "\n\n".join(context_parts)

        user_message = (
            f"Use the following context to answer the question.\n\n"
            f"Context:\n{context}\n\n"
            f"Question: {query}"
        )

        started_at = datetime.now(timezone.utc)
        t0 = time.monotonic()
        response = await self._client.messages.create(
            model=self._model,
            max_tokens=1024,
            messages=[{"role": "user", "content": user_message}],
        )
        duration_ms = int((time.monotonic() - t0) * 1000)

        tokens_in = response.usage.input_tokens
        tokens_out = response.usage.output_tokens
        cost = tokens_in * _INPUT_COST + tokens_out * _OUTPUT_COST

        answer_text = ""
        for block in response.content:
            if block.type == "text":
                answer_text = block.text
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
            output=json.dumps({"answer": answer_text, "sources": retrieved_ids}),
            trace=trace,
        )
