"""SQLModel persistence observed across independent connections."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import Engine
from sqlmodel import Field, Session, SQLModel, create_engine, select


class Audit(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    question: str
    sql: str | None = None
    backend: str
    status: str
    row_count: int = 0
    message: str = ""


class QuestionLog(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    question: str
    audience: str = "analyst"


class SpendBudget(SQLModel, table=True):
    """Cumulative conservative provider reservations, shared by API workers."""

    budget_key: str = Field(primary_key=True)
    reserved_microusd: int = 0
    request_count: int = 0


def make_engine(url: str) -> Engine:
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    args: dict[str, Any] = {"check_same_thread": False, "timeout": 20} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=args, pool_pre_ping=True)
    SQLModel.metadata.create_all(engine)
    return engine


def record(engine: Engine, question: str, result: dict[str, Any]) -> int:
    entry = Audit(
        question=question,
        sql=result.get("sql"),
        backend=result["backend"],
        status=result["status"],
        row_count=len(result.get("rows", [])),
        message=result.get("message", ""),
    )
    with Session(engine) as session:
        session.add(entry)
        session.commit()
        session.refresh(entry)
        assert entry.id is not None
        return entry.id


def read_audit(engine: Engine, limit: int = 30) -> list[dict[str, Any]]:
    with Session(engine) as session:
        entries = session.exec(select(Audit).order_by(Audit.id.desc()).limit(min(limit, 100))).all()  # type: ignore[union-attr]
        return [json.loads(entry.model_dump_json()) for entry in entries]
