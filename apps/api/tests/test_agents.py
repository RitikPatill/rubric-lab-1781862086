"""Tests for agent protocol, CalculatorAgent, RagAgent, and PlannerAgent."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock

import pytest

from agents.calculator import CalculatorAgent
from agents.planner import PlannerAgent
from agents.protocol import AgentInput, AgentProtocol
from agents.rag import RagAgent, _score


# ---------------------------------------------------------------------------
# Helpers for building mock Anthropic responses
# ---------------------------------------------------------------------------

def _make_text_block(text: str) -> MagicMock:
    block = MagicMock()
    block.type = "text"
    block.text = text
    return block


def _make_tool_use_block(name: str, args: dict, tool_id: str = "tu_1") -> MagicMock:
    block = MagicMock()
    block.type = "tool_use"
    block.id = tool_id
    block.name = name
    block.input = args
    return block


def _make_response(
    content: list,
    stop_reason: str = "tool_use",
    input_tokens: int = 10,
    output_tokens: int = 5,
) -> MagicMock:
    resp = MagicMock()
    resp.content = content
    resp.stop_reason = stop_reason
    resp.usage = MagicMock(input_tokens=input_tokens, output_tokens=output_tokens)
    return resp


# ---------------------------------------------------------------------------
# CalculatorAgent
# ---------------------------------------------------------------------------

async def test_calculator_agent_tool_use(mocker):
    """First call returns tool_use(add,3,4), second returns end_turn with text."""
    first_resp = _make_response(
        content=[_make_tool_use_block("add", {"a": 3, "b": 4})],
        stop_reason="tool_use",
    )
    second_resp = _make_response(
        content=[_make_text_block("The answer is 7")],
        stop_reason="end_turn",
    )

    mock_client = MagicMock()
    mock_client.messages = MagicMock()
    mock_client.messages.create = AsyncMock(side_effect=[first_resp, second_resp])

    agent = CalculatorAgent(client=mock_client)
    result = await agent(AgentInput(input={"question": "What is 3 + 4?"}))

    parsed = json.loads(result.output)
    assert "answer" in parsed

    # 2 llm_calls + 1 tool_call = 3
    assert len(result.trace) == 3

    tool_step = next(s for s in result.trace if s.kind == "tool_call")
    assert tool_step.payload["tool"] == "add"
    assert tool_step.payload["output"]["result"] == 7


async def test_calculator_agent_divide_by_zero(mocker):
    """Division by zero should be captured in the trace payload as an error."""
    first_resp = _make_response(
        content=[_make_tool_use_block("divide", {"a": 1, "b": 0})],
        stop_reason="tool_use",
    )
    second_resp = _make_response(
        content=[_make_text_block("Cannot divide by zero.")],
        stop_reason="end_turn",
    )

    mock_client = MagicMock()
    mock_client.messages = MagicMock()
    mock_client.messages.create = AsyncMock(side_effect=[first_resp, second_resp])

    agent = CalculatorAgent(client=mock_client)
    result = await agent(AgentInput(input={"question": "What is 1 / 0?"}))

    tool_step = next(s for s in result.trace if s.kind == "tool_call")
    assert "error" in tool_step.payload["output"]


# ---------------------------------------------------------------------------
# _score (RAG)
# ---------------------------------------------------------------------------

def test_rag_score_function():
    assert _score("foo bar", "foo baz bar") == pytest.approx(1.0)
    assert _score("xyz", "foo bar") == pytest.approx(0.0)


# ---------------------------------------------------------------------------
# RagAgent
# ---------------------------------------------------------------------------

async def test_rag_agent_retrieval_and_generation():
    documents = [
        {"id": "doc1", "text": "Paris is the capital of France"},
        {"id": "doc2", "text": "Berlin is the capital of Germany"},
        {"id": "doc3", "text": "Rome is the capital of Italy"},
    ]

    mock_response = _make_response(
        content=[_make_text_block("Paris is the capital of France.")],
        stop_reason="end_turn",
        input_tokens=50,
        output_tokens=15,
    )

    mock_client = MagicMock()
    mock_client.messages = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    agent = RagAgent(documents=documents, client=mock_client, top_k=2)
    result = await agent(AgentInput(input={"question": "What is the capital of France?"}))

    # First trace step: retrieval event
    assert result.trace[0].kind == "event"
    assert result.trace[0].payload["event"] == "retrieval"

    # Second trace step: llm_call
    assert result.trace[1].kind == "llm_call"

    parsed = json.loads(result.output)
    assert "answer" in parsed
    assert "sources" in parsed


# ---------------------------------------------------------------------------
# AgentProtocol isinstance check
# ---------------------------------------------------------------------------

def test_agent_protocol_isinstance():
    mock_client = MagicMock()
    assert isinstance(CalculatorAgent(client=mock_client), AgentProtocol)
    assert isinstance(RagAgent([], client=mock_client), AgentProtocol)


# ---------------------------------------------------------------------------
# PlannerAgent
# ---------------------------------------------------------------------------

async def test_planner_agent_returns_plan_json():
    """Mock client returns plan text; output should be JSON with 'plan' key and one llm_call trace."""
    mock_response = _make_response(
        content=[_make_text_block("1. Step one\n2. Step two")],
        stop_reason="end_turn",
        input_tokens=20,
        output_tokens=10,
    )

    mock_client = MagicMock()
    mock_client.messages = MagicMock()
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    agent = PlannerAgent(client=mock_client)
    result = await agent(AgentInput(input={"question": "Build a REST API"}))

    parsed = json.loads(result.output)
    assert "plan" in parsed
    assert "Step" in parsed["plan"]

    assert len(result.trace) == 1
    assert result.trace[0].kind == "llm_call"


def test_planner_agent_protocol_isinstance():
    mock_client = MagicMock()
    assert isinstance(PlannerAgent(client=mock_client), AgentProtocol)
