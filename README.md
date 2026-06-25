# RubricLab — Agent Eval Studio

> **Stop guessing if your new prompt is actually better.** RubricLab is a self-hostable web studio for evaluating LLM agents with deterministic rubrics, LLM-as-judge scoring, and side-by-side run diffs.

![Diff view screenshot](docs/screenshot.png)

---

## Why evals are the real bottleneck

Everyone building agents hits the same wall: *"Is my new prompt actually better, or did I just cherry-pick three examples?"*

Existing tools are either CLI-only (Promptfoo, Inspect), SaaS-locked (Braintrust, LangSmith), or framework-coupled (LangGraph evals). RubricLab is **local-first, framework-agnostic**, and built around the agent loop — not just single-shot prompt grading. Traces are first-class objects. Diffs show exactly which cases flipped and why.

---

## What works now (M9)

The repository has a working API scaffold, a fully tested database layer, a complete agent adapter + eval runner, a deterministic rubric scoring engine, and three pre-loaded example suites with a zero-config seed script.

| Area | Status |
|---|---|
| `apps/api` — FastAPI skeleton, `/health` endpoint, `tests/test_health.py` | live |
| `apps/web` — Next.js 14 + TypeScript + Tailwind scaffold | live |
| Python tooling — Ruff, Black, mypy configured in `pyproject.toml` | live |
| JS tooling — ESLint + Prettier configured in `apps/web/` | live |
| Pre-commit hooks — Ruff, Black, mypy, Prettier run on every commit | live |
| MIT license, `.gitignore` | live |
| `apps/api/db/models.py` — SQLModel tables: `Suite`, `TestCase`, `Run`, `CaseResult`, `Trace`, `JudgeVerdict` | live |
| `apps/api/db/repository.py` — create / list / get / update for all entities | live |
| `apps/api/db/database.py` — engine factory + `create_db_and_tables()` (no Alembic) | live |
| `apps/api/tests/test_store.py` — pytest coverage for the full store layer | live |
| `apps/api/agents/protocol.py` — `AgentProtocol`, `AgentResult`, `AgentInput`, `TraceStep` | live |
| `apps/api/agents/calculator.py` — `CalculatorAgent` using Claude tool-use loop | live |
| `apps/api/agents/rag.py` — `RagAgent` with Jaccard retrieval + Claude generation | live |
| `apps/api/agents/planner.py` — `PlannerAgent` single-shot step-by-step plan generator | live |
| `apps/api/runner/eval_runner.py` — `EvalRunner` that iterates a suite, invokes the agent, captures latency/tokens/cost per case, persists `CaseResult` + `Trace` | live |
| `apps/api/tests/test_agents.py` — agent protocol + all three reference agents (mocked) | live |
| `apps/api/tests/test_runner.py` — runner happy path, error isolation, trace field persistence | live |
| `apps/api/scorer/` — rubric scoring engine: `contains`, `regex_match`, `json_schema`, `tool_was_called`, `output_length_between` checks; `evaluate_rubric()` aggregates to 0–1 score; integrated into `EvalRunner` | live |
| `apps/api/tests/test_scorer.py` — 22 tests covering all check types, `evaluate_rubric`, and EvalRunner integration | live |
| `apps/api/data/rag_faq_docs.json` — 10-document corpus for the RAG suite | live |
| `apps/api/seed.py` — idempotent seed script: populates `rag-faq` (5 cases), `calculator-tools` (7 cases), `multi-step-planner` (5 cases) | live |
| `apps/api/tests/test_seed.py` — seed idempotency, case counts, rubric JSON validity | live |
| `apps/api/Dockerfile`, `apps/web/Dockerfile` — slim container images for API and web | live |
| `docker-compose.yml` — one-command boot: seeds DB, starts API on `:8000` and web on `:3000` | live |
| `apps/api/run_demo.py` — orchestrates a full eval run across all three suites and writes `docs/sample.db` | live |
| `record_demo.sh` — wrapper script: loads env, installs deps, runs `run_demo.py`, prints score table | live |
| `docs/screenshot.png` — diff view screenshot | live |
| `docs/demo.gif` — animated walkthrough | live |
| LLM judge | planned (M5) |

---

## Example suites

Three suites ship with the seed data and run out of the box after `python seed.py`:

| Suite | Agent | Cases | What it tests |
|---|---|---|---|
| `rag-faq` | `RagAgent` | 5 | Retrieval correctness: does the agent surface the right document and produce a grounded answer? |
| `calculator-tools` | `CalculatorAgent` | 7 | Tool selection and arithmetic: does the agent call the right tool with the right arguments and return the correct result? |
| `multi-step-planner` | `PlannerAgent` | 5 | Plan quality: does the agent produce a coherent, step-by-step plan for an open-ended task? (LLM-judge scoring pending M5) |

Each suite stores per-case rubrics in the database. `EvalRunner` scores all deterministic checks automatically; `multi-step-planner` is pre-wired for LLM-judge integration once M5 ships.

---

## Architecture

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

---

## Tech stack

| Layer | Technology | Why |
|---|---|---|
| Web UI | Next.js 14 + TypeScript + Tailwind | Fast iteration, great DX |
| API | FastAPI + Python 3.11 | Async-native, auto OpenAPI docs |
| ORM / Schema | SQLModel | Pydantic models + SQL schema in one place |
| Database | SQLite | Zero-infrastructure, local-first |
| LLM | Anthropic Claude (via SDK) | Structured output for judge verdicts |
| Lint / Format | Ruff + Black + mypy | Fast, strict Python toolchain |
| JS Tooling | ESLint + Prettier | Consistent formatting |

---

## Quick start

### Docker (recommended)

```bash
cp apps/api/.env.example apps/api/.env   # add your ANTHROPIC_API_KEY
docker-compose up
# → http://localhost:3000  (UI scaffold — full web UI planned for M7)
# → http://localhost:8000/docs  (API docs — functional now)
```

### Demo script (no Docker)

Runs all three suites end-to-end, prints a score table, and exports `docs/sample.db`:

```bash
cp apps/api/.env.example apps/api/.env   # add your ANTHROPIC_API_KEY
bash record_demo.sh
```

### Manual setup

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # add your ANTHROPIC_API_KEY
python seed.py                   # populate rag-faq, calculator-tools, multi-step-planner
uvicorn main:app --reload
# → http://localhost:8000/docs
```

```bash
cd apps/web
npm install
npm run dev
# → http://localhost:3000
```

### Pre-commit hooks (dev)

```bash
pip install pre-commit
pre-commit install
```

---

## Register a new agent

Implement the `AgentProtocol` — just an async callable that accepts `AgentInput` and returns `AgentResult`:

```python
# apps/api/agents/my_agent.py
import json
from agents.protocol import AgentInput, AgentResult, TraceStep

class MyAgent:
    async def __call__(self, agent_input: AgentInput) -> AgentResult:
        question = agent_input.input["question"]
        # ... call your LLM / tools here ...
        return AgentResult(
            output=json.dumps({"answer": "42"}),
            trace=[
                TraceStep(
                    kind="llm_call",
                    payload={"model": "claude-3-5-haiku-20241022"},
                    tokens_input=128,
                    tokens_output=16,
                    cost_usd=0.000008,
                )
            ],
        )
```

Then run it against a suite:

```python
import asyncio
from sqlmodel import Session
from db.database import get_engine, create_db_and_tables
from runner.eval_runner import EvalRunner

engine = get_engine()
create_db_and_tables(engine)

async def main():
    with Session(engine) as session:
        runner = EvalRunner(agent=MyAgent(), session=session)
        finished_run = await runner.run_suite(run_id=1)
        print(finished_run.status)  # "done"

asyncio.run(main())
```

---

## Define a rubric for a test case

Attach a JSON array of checks to any `TestCase.rubric` field. `EvalRunner` scores each case automatically after invoking the agent.

```python
import json
from db.repository import create_test_case

# Five built-in check types (all deterministic, no LLM needed):
rubric = json.dumps([
    {"type": "contains", "substring": "42", "case_sensitive": False},
    {"type": "regex_match", "pattern": r"\d+"},
    {"type": "json_schema", "schema_def": {
        "type": "object",
        "properties": {"answer": {"type": "string"}},
        "required": ["answer"],
    }},
    {"type": "tool_was_called", "tool_name": "multiply"},
    {"type": "output_length_between", "min_len": 1, "max_len": 500},
])

create_test_case(
    session,
    suite_id=suite.id,
    input=json.dumps({"question": "What is 6 × 7?"}),
    rubric=rubric,
)
# After EvalRunner.run_suite(): CaseResult.rubric_score == 1.0 if all checks pass
```

---

## Roadmap

Milestones were completed in order M1–M4, then M8–M9; M5–M7 are planned next.

| Milestone | Description | Status |
|---|---|---|
| M1 | Scaffold + README | ✅ Done |
| M2 | SQLModel schema + DB migrations | ✅ Done |
| M3 | Agent adapter protocol + two example agents + EvalRunner | ✅ Done |
| M4 | Rubric scorer (deterministic checks) | ✅ Done |
| M8 | Example suites + seed data | ✅ Done |
| M9 | Demo + screenshots | ✅ Done |
| M5 | LLM-as-judge with structured Pydantic output | Planned |
| M6 | Eval runner + SSE streaming | Planned |
| M7 | Web UI: suites browser + run launcher | Planned |
| M10 | Demo data + polish | Planned |

---

## License

MIT — see [LICENSE](LICENSE).
