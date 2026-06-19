from collections.abc import Generator
from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlmodel import SQLModel, Session, create_engine


def get_engine(url: str = "sqlite:///./rubriclab.db") -> Engine:
    engine = create_engine(url, connect_args={"check_same_thread": False})
    # Enable FK constraints in SQLite
    event.listen(
        engine,
        "connect",
        lambda conn, _: conn.execute("PRAGMA foreign_keys=ON"),
    )
    return engine


def create_db_and_tables(engine: Engine) -> None:
    SQLModel.metadata.create_all(engine)


def get_session(engine: Engine) -> Generator[Session, None, None]:
    with Session(engine) as session:
        yield session
