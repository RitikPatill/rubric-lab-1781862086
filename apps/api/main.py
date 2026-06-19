import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlmodel import create_engine
from sqlalchemy import event

from db.database import create_db_and_tables


def _make_engine():
    url = os.getenv("DATABASE_URL", "sqlite:///./rubriclab.db")
    eng = create_engine(url, connect_args={"check_same_thread": False})
    event.listen(eng, "connect", lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"))
    return eng


engine = _make_engine()


@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables(engine)
    yield


app = FastAPI(title="RubricLab API", version="0.1.0", lifespan=lifespan)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}
