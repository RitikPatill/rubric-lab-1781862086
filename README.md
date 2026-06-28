# RubricLab — Agent Eval Studio


> **Video walkthrough:** https://youtu.be/7XYWWaUdoAM
> **60-second overview:** https://youtu.be/svcgbE69pPs

> Open-source web studio for evaluating LLM agents with rubric-based scoring, LLM-as-judge, and side-by-side run comparisons.

<!-- TODO: replace with a 5-10 second demo gif. Record with ScreenToGif on
     Windows or peek on macOS. Save to docs/demo.gif and update path here. -->
![demo](docs/demo.gif)

## What it is

RubricLab is a self-hostable evaluation studio for LLM agents. You define test suites — sets of inputs and expected behaviors — wire up any agent as an async Python function, and RubricLab runs it across every case, scores each result against a rubric, and stores the run in SQLite. Two runs can be diffed side-by-side to see exactly which cases flipped and why.

The problem it solves: everyone building agents hits the same wall — "is my new prompt actually better, or did I just cherry-pick three examples?" Existing tools are either CLI-only (Promptfoo, Inspect), SaaS-locked (Braintrust, LangSmith), or framework-coupled (LangGraph evals). RubricLab is local-first, framework-agnostic, and built around the agent loop: multi-step tool use and traces are first-class objects, not afterthoughts.

## Quickstart

**Docker (recommended)**

```bash
git clone https://github.com/RitikPatill/rubric-lab.git
cd rubric-lab
cp apps/api/.env.example apps/api/.env   # add your ANTHROPIC_API_KEY
docker-compose up
# API docs: http://localhost:8000/docs
# Web UI:   http://localhost:3000
```

**Manual setup**

```bash
git clone https://github.com/RitikPatill/rubric-lab.git
cd rubric-lab

# Backend
cd apps/api
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # add your ANTHROPIC_API_KEY
python seed.py                   # loads rag-faq, calculator-tools, multi-step-planner
uvicorn main:app --reload        # http://localhost:8000/docs

# Frontend (separate terminal)
cd apps/web
npm install
npm run dev                      # http://localhost:3000
```

## Usage

Open `http://localhost:3000` to see three pre-loaded suites: `rag-faq`, `calculator-tools`, and `multi-step-planner`. Click **Run** on any suite to launch an eval — the UI streams each case live, showing the agent trace (LLM calls and tool invocations), rubric check results, and a judge verdict as they complete. When the run finishes, click **Compare** on any two runs to open a side-by-side diff that highlights which cases changed and surfaces the judge's reasoning inline.

To run an eval without the UI, use the demo script:

```bash
cd apps/api
python run_demo.py
```

To register a new agent, implement the `AgentProtocol` (an `async def __call__(input) -> AgentResult`) and pass it to `EvalRunner`. To define rubric checks, attach a JSON array to `TestCase.rubric` — supported types: `contains`, `regex_match`, `json_schema`, `tool_was_called`, `output_length_between`. See [`CONTRIBUTING.md`](CONTRIBUTING.md) for a full walkthrough.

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

The UI talks to FastAPI over REST and SSE for live run streaming. `EvalRunner` calls the agent adapter, fans out to the rubric scorer and LLM judge, and persists every result to SQLite via SQLModel. See [`ARCHITECTURE.md`](ARCHITECTURE.md) for the ER diagram, agent protocol spec, and design decisions.

## Project structure

```
apps/
├── api/      FastAPI backend: eval runner, rubric scorer, agent adapter, SQLite persistence
└── web/      Next.js 14 frontend: suites browser, run launcher, live view, diff view
docs/         Demo GIF and pre-populated sample database
```

## Roadmap

- [ ] LLM-as-judge: structured `JudgeVerdict` via Claude tool-use, eliminating free-form grade parsing
- [ ] SSE streaming: live run view that pushes each case result to the browser as it completes
- [ ] Dataset versioning: pin a `TestCase` snapshot per run so two evals are guaranteed to have used identical inputs
- [ ] GitHub Actions template: a ready-to-use workflow that fails the build when suite score drops below a threshold
- [ ] OpenTelemetry export: emit `TraceStep` records as OTLP spans for Jaeger or Honeycomb

See [`ROADMAP.md`](ROADMAP.md) for the full forward plan.

## License

MIT — see [LICENSE](LICENSE).

---

Built autonomously by [autodev](https://github.com/RitikPatill/autodev),
a multi-agent orchestrator I designed. Each commit in this repo was
authored by me; the implementation work was performed by Sonnet under
the orchestrator's control. Read the orchestrator's README to see how.
