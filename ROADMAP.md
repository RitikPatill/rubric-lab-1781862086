# RubricLab — Roadmap

What's been built, what's next, and what's intentionally out of scope.

---

## Completed milestones

| Milestone | Description |
|---|---|
| M1 | Scaffold: FastAPI + Next.js + tooling (Ruff, Black, mypy, ESLint, Prettier, pre-commit) |
| M2 | SQLModel schema + DB layer: `Suite`, `TestCase`, `Run`, `CaseResult`, `Trace`, `JudgeVerdict` |
| M3 | Agent adapter protocol + three example agents (`CalculatorAgent`, `RagAgent`, `PlannerAgent`) + `EvalRunner` |
| M4 | Rubric scoring engine: five deterministic check types, `evaluate_rubric()`, integrated into runner |
| M8 | Example suites + seed data: `rag-faq` (5 cases), `calculator-tools` (7 cases), `multi-step-planner` (5 cases) |
| M9 | Demo: `run_demo.py`, `record_demo.sh`, `docs/demo.gif`, `docs/sample.db` |
| M10 | Portfolio polish: README rewrite, ARCHITECTURE.md, ROADMAP.md, CONTRIBUTING.md |

---

## In-progress / next up

| Milestone | Description |
|---|---|
| M5 | LLM-as-judge: Claude tool-use call forcing structured `JudgeVerdict` (no free-form grade parsing) |
| M6 | SSE streaming: live run view streams each case result as it completes |
| M7 | Web UI: suites browser, run launcher, live run view, run-vs-run diff |

---

## Forward tracks

### Track 1 — Execution scale

- **Distributed runner via Celery + Redis**: parallel case execution across workers; current single-process runner blocks on each case sequentially.
- **Run queuing with priority**: distinguish urgent interactive runs from background batch jobs; queue depth visible in UI.
- **Streaming token-level trace capture**: currently records totals per step; token-by-token streaming would enable real-time cost meters during a run.

### Track 2 — Dataset management

- **Dataset versioning**: pin a `TestCase` snapshot to a `DatasetVersion` row so two runs that claim to use the same suite are guaranteed to have run against identical inputs.
- **CSV / JSONL bulk import**: upload a file to populate a suite; useful when migrating from Promptfoo or a manual spreadsheet.
- **Case tagging + filtering**: tag cases (e.g. `regression`, `edge-case`, `slow`) and run only a subset — `rubriclab run --suite calculator-tools --tag regression`.

### Track 3 — CI/CD integration

- **GitHub Actions template**: a ready-to-use workflow that calls `rubriclab run --suite calculator-tools --assert-score >=0.85` and fails the build if the score drops.
- **Pass/fail exit codes**: the CLI runner returns exit code `0` on pass, `1` on fail — composable with any CI system.
- **Score trend charts**: a time-series SQLite query + Chart.js component in the UI showing score history per suite across commits.

### Track 4 — Observability

- **OpenTelemetry export**: emit trace spans from `TraceStep` records so runs appear in Jaeger, Honeycomb, or any OTLP-compatible backend.
- **Cost budget alerts**: configurable per-run cost ceiling; `EvalRunner` aborts and marks the run `budget_exceeded` if cumulative `cost_usd` crosses the threshold.
- **Per-model token pricing config**: token prices are currently hardcoded per agent; move to a `pricing.json` config so updating Claude pricing doesn't require code changes.

---

## Non-goals

- **Hosted SaaS / multi-tenant**: RubricLab is intentionally local-first. A hosted version would need auth, isolation, and billing — all out of scope.
- **Auth / access control**: single-user local app; no login, no API keys beyond the Anthropic key.
- **Fine-tuning / dataset labeling UIs**: RubricLab evaluates agents, it doesn't produce training data. RLHF pipelines are a separate product surface.
- **Framework lock-in**: RubricLab will never require LangGraph, LlamaIndex, or any specific agent framework. The adapter protocol is the only interface.
