#!/usr/bin/env python3
"""Run all three demo suites and export the database."""
from __future__ import annotations

import asyncio
import os
import shutil
import sys
from pathlib import Path

# Mirror seed.py's path fix so this script works from any cwd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env")

from sqlmodel import Session

from agents.calculator import CalculatorAgent
from agents.planner import PlannerAgent
from agents.rag import RagAgent
from db.database import create_db_and_tables, get_engine
from db.repository import create_run, list_case_results, list_suites
from runner.eval_runner import EvalRunner
from seed import seed_database

AGENT_MAP = {
    "rag-faq": RagAgent,
    "calculator-tools": CalculatorAgent,
    "multi-step-planner": PlannerAgent,
}

# Use an absolute path so the DB lands at apps/api/rubriclab.db regardless of cwd
_DB_PATH = Path(__file__).parent / "rubriclab.db"
_DB_URL = f"sqlite:///{_DB_PATH}"


async def main() -> None:
    engine = get_engine(url=_DB_URL)
    create_db_and_tables(engine)

    with Session(engine) as session:
        created = seed_database(session)
        if created:
            print("Seeded database:")
            for name, n in created.items():
                print(f"  seeded {name}: {n} cases")
        else:
            print("Database already seeded.")

    print("\nRunning suites...\n")

    with Session(engine) as session:
        suites = list_suites(session)

    for suite in suites:
        agent_cls = AGENT_MAP.get(suite.name)
        if agent_cls is None:
            print(f"  [SKIP] {suite.name} — no agent mapped")
            continue
        agent = agent_cls()
        with Session(engine) as session:
            run = create_run(session, suite_id=suite.id, config="{}")
            runner = EvalRunner(agent=agent, session=session)
            finished = await runner.run_suite(run.id)
            results = list_case_results(session, run_id=finished.id)
        passed = sum(1 for r in results if r.passed)
        total = len(results)
        bar = "█" * passed + "░" * (total - passed)
        print(f"  {suite.name:<30} {passed:>2}/{total}  {bar}")

    # Export DB for docs
    if _DB_PATH.exists():
        dest = Path(__file__).parent.parent.parent / "docs" / "sample.db"
        dest.parent.mkdir(exist_ok=True)
        shutil.copy(_DB_PATH, dest)
        print(f"\nExported database → docs/sample.db")

    print("\nDone.")


if __name__ == "__main__":
    asyncio.run(main())
