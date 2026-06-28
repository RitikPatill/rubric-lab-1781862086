# Contributing to RubricLab

---

## Prerequisites

- Python 3.11+
- Node 18+
- Docker (optional, for `docker-compose up`)
- An Anthropic API key (only needed for running agents against real Claude; tests use mocked calls)

---

## Dev setup

**API**

```bash
cd apps/api
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # set ANTHROPIC_API_KEY
python seed.py
uvicorn main:app --reload
# → http://localhost:8000/docs
```

**Web**

```bash
cd apps/web
npm install
npm run dev
# → http://localhost:3000
```

---

## Running tests

```bash
cd apps/api
pytest -v                          # all tests
pytest tests/test_scorer.py -v    # single module
```

Agent tests use mocked LLM calls — no real API key required. The full suite runs in under 10 seconds.

---

## Pre-commit hooks

```bash
pip install pre-commit
pre-commit install
pre-commit run --all-files        # run manually on all files
```

Hooks that run on every commit: **Ruff** (lint + auto-fix), **Black** (format), **mypy** (strict type checking), **Prettier** (JS/TS/JSON formatting). CI runs the same hooks — a failing hook locally means a failing CI check.

---

## Project layout

| Directory | Contents |
|---|---|
| `apps/api/agents/` | Agent adapter protocol + three reference agents |
| `apps/api/db/` | SQLModel models, repository functions, database engine |
| `apps/api/runner/` | `EvalRunner` — iterates suites, invokes agents, persists results |
| `apps/api/scorer/` | Rubric scoring engine: check types, `evaluate_rubric()` |
| `apps/api/tests/` | pytest test suite (health, DB, agents, runner, scorer, seed) |
| `apps/web/src/` | Next.js 14 app — pages, components, API client |
| `docs/` | `demo.gif`, `screenshot.png`, `sample.db` |

---

## Submitting a PR

1. Branch from `main` — use a descriptive name (`feat/my-check-type`, `fix/runner-error-isolation`).
2. Keep commits small and focused; one logical change per commit.
3. CI must pass: pre-commit hooks + `pytest`.
4. Add or update tests for any new behavior.
5. Open a PR against `main` with a short description of what changed and why.

---

## Adding a new check type

1. Open `apps/api/scorer/checks.py`.
2. Add a new Pydantic model with a `type: Literal["your_type"]` field.
3. Add it to the `AnyCheck` discriminated union.
4. Implement an `_evaluate_your_type()` function and add a branch in `evaluate_check()`.
5. Add tests in `apps/api/tests/test_scorer.py` — at minimum: a passing case and a failing case.

---

## Code of conduct

Be respectful and constructive.
