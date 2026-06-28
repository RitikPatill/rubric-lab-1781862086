# RubricLab — Architecture

A technical deep-dive into the system design. For a project overview, see the [README](README.md).

---

## 1. System overview

```mermaid
flowchart LR
    UI[Next.js UI] -->|REST + SSE| API[FastAPI]
    API --> Runner[Eval Runner]
    Runner --> Agent[Agent Adapter]
    Agent --> Claude[(Anthropic API)]
    Runner --> Scorer[Rubric Scorer]
    Runner --> Judge[LLM Judge]
    Judge --> Claude
    Runner --> DB[(SQLite)]
    API --> DB
    UI -->|diff view| DB
```

**Request path**: The Next.js UI sends REST requests (and opens an SSE stream for live runs) to FastAPI. FastAPI delegates eval execution to `EvalRunner`, which calls the agent adapter for each test case, fans out to the rubric scorer and LLM judge, then persists every result to SQLite. The diff view reads directly from SQLite via the API.

---

## 2. Database schema

```mermaid
erDiagram
    Suite ||--o{ TestCase : "has"
    Suite ||--o{ Run : "has"
    Run ||--o{ CaseResult : "has"
    TestCase ||--o{ CaseResult : "scored by"
    CaseResult ||--o{ Trace : "produces"
    CaseResult ||--o| JudgeVerdict : "graded by"
```

| Table | Key columns | Purpose |
|---|---|---|
| `Suite` | `id`, `name`, `description` | Groups test cases into a named eval suite |
| `TestCase` | `id`, `suite_id`, `input` (JSON), `rubric` (JSON array) | A single input + expected-behavior spec |
| `Run` | `id`, `suite_id`, `status`, `score`, `started_at`, `finished_at` | One execution of a full suite |
| `CaseResult` | `id`, `run_id`, `test_case_id`, `output`, `rubric_score`, `passed`, `latency_ms` | Per-case outcome: agent output + scoring |
| `Trace` | `id`, `case_result_id`, `step_index`, `kind`, `payload` (JSON), `tokens_input`, `tokens_output`, `cost_usd` | One step in an agent's execution trace |
| `JudgeVerdict` | `id`, `case_result_id`, `verdict`, `score`, `reasoning`, `failure_modes` (JSON) | LLM judge's structured assessment |

All tables are defined as SQLModel classes in `apps/api/db/models.py`. Schema is created at startup via `create_db_and_tables()` — no Alembic migration files at this scope.

---

## 3. Agent adapter protocol

```python
# apps/api/agents/protocol.py

class TraceStep(BaseModel):
    kind: str  # "llm_call" | "tool_call" | "event"
    payload: dict[str, Any]
    started_at: datetime
    duration_ms: int | None = None
    tokens_input: int | None = None
    tokens_output: int | None = None
    cost_usd: float | None = None

class AgentInput(BaseModel):
    input: dict[str, Any]
    config: dict[str, Any] = Field(default_factory=dict)

class AgentResult(BaseModel):
    output: str          # JSON string stored verbatim in CaseResult.output
    trace: list[TraceStep] = Field(default_factory=list)
    error: str | None = None

@runtime_checkable
class AgentProtocol(Protocol):
    async def __call__(self, agent_input: AgentInput) -> AgentResult: ...
```

`AgentProtocol` is a `@runtime_checkable Protocol`, which means any class with a matching `__call__` signature satisfies it — no base class inheritance required. You can wrap a LangGraph graph, a raw Anthropic SDK loop, or a custom agentic pipeline without modifying any RubricLab internals.

`TraceStep` captures `tokens_input`, `tokens_output`, and `cost_usd` per step — not just per run. This enables per-call cost accounting across multi-turn tool-use loops where individual steps have very different token profiles.

---

## 4. Rubric scoring engine

Five deterministic check types live in `apps/api/scorer/checks.py`:

| Type | What it checks |
|---|---|
| `contains` | Output string contains a given substring (case-sensitive or insensitive) |
| `regex_match` | Output matches a regular expression pattern |
| `json_schema` | Output is valid JSON that conforms to a JSON Schema definition |
| `tool_was_called` | Agent trace includes a `tool_call` step with the specified tool name |
| `output_length_between` | Output character length falls within `[min_len, max_len]` |

`AnyCheck` is a Pydantic discriminated union keyed on the `"type"` field:

```python
AnyCheck = Annotated[
    Union[ContainsCheck, RegexMatchCheck, JsonSchemaCheck,
          ToolWasCalledCheck, OutputLengthBetweenCheck],
    Field(discriminator="type"),
]
```

Pydantic's `Literal` tag discriminator means deserialization is O(1) — no `isinstance` chain on the JSON side.

`evaluate_rubric()` in `apps/api/scorer/rubric.py` aggregates:

```python
score = mean(check_scores)   # each check_score is 0.0 or 1.0
passed = score == 1.0        # all checks must pass
# empty rubric → score=1.0, passed=True (vacuously passes)
```

`EvalRunner` calls `evaluate_rubric()` immediately after each agent invocation and stores `rubric_score` on `CaseResult`.

---

## 5. LLM-as-judge flow (planned M5)

The `Judge` component will send a structured tool-use call to Claude that forces a `JudgeVerdict` response schema:

```python
class JudgeVerdict(BaseModel):
    verdict: Literal["pass", "fail", "partial"]
    score: float          # 0.0–1.0
    reasoning: str        # free-form explanation
    failure_modes: list[str]
```

By using Claude's tool-use / structured output mode, the judge never produces free-form grade text that needs regex parsing. The schema is enforced at the API level — Claude must populate every field or the call fails and retries.

The `JudgeVerdict` table row is written alongside `CaseResult` after the judge call completes. Suites can opt in to judge scoring per test case (the `multi-step-planner` suite is pre-wired for this).

---

## 6. Key design decisions

- **SQLModel over raw SQL**: Schema and Pydantic models live in one place (`db/models.py`). No separate migration class files, no impedance mismatch between validation and persistence.
- **No Alembic**: At portfolio scope, `create_db_and_tables()` on startup is the right trade-off. Alembic would add operational complexity with no benefit for a single-user local app.
- **SSE over WebSockets**: Server-Sent Events are unidirectional (server → client), which is exactly what live run streaming needs. No WebSocket handshake, no reconnection protocol, native `EventSource` support in browsers.
- **Protocol duck-typing instead of ABC**: `AgentProtocol` uses `typing.Protocol` with `@runtime_checkable`. Any callable with the right signature works — no framework lock-in, no inheritance required.
- **Cost accounting at `TraceStep` level**: Multi-turn tool-use loops have highly variable per-step token counts. Aggregating only at the run level loses this signal. Per-step cost lets you see which tool calls are expensive.
- **Local-first SQLite**: Zero infrastructure to self-host. `docker-compose up` is the entire deployment. SQLite's single-file model also makes `docs/sample.db` shareable as a static artifact.
