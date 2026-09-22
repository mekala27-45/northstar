"""HTTP interface to the governed warehouse and a durable question ledger."""

from __future__ import annotations

import asyncio
import hashlib
import os
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

import structlog
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from packages.api.store import QuestionLog, make_engine, read_audit, record
from packages.assistant.service import answer

ROOT = Path(__file__).resolve().parents[2]
log = structlog.get_logger()
structlog.configure(
    processors=[structlog.processors.TimeStamper(fmt="iso"), structlog.processors.JSONRenderer()]
)


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=600)
    backend: str = Field(default="grammar", pattern="^(grammar|litellm)$")


class QuestionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    question: str = Field(min_length=1, max_length=600)
    audience: str = Field(default="analyst", max_length=80)


def create_app(root: Path = ROOT, database_url: str | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncIterator[None]:
        (root / "data").mkdir(parents=True, exist_ok=True)
        url = database_url or os.getenv("NORTHSTAR_DATABASE_URL") or f"sqlite:///{root / 'data/audit.db'}"
        application.state.engine = make_engine(url)
        application.state.query_lock = asyncio.Semaphore(2)
        yield
        application.state.engine.dispose()

    application = FastAPI(title="Northstar", version="0.1.0", lifespan=lifespan)
    origins = os.getenv("NORTHSTAR_ALLOWED_ORIGINS", "http://localhost:3007,http://127.0.0.1:3007,http://localhost:3000,http://localhost:4173").split(",")
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Northstar-Token"],
    )

    def require_token(x_northstar_token: str | None = Header(default=None)) -> None:
        configured = os.getenv("NORTHSTAR_API_TOKEN", "")
        if configured and not secrets.compare_digest(x_northstar_token or "", configured):
            raise HTTPException(status_code=401, detail="A valid Northstar API token is required.")

    @application.get("/health")
    async def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "warehouse_ready": (root / "data/warehouse.duckdb").exists(),
            "audit_backend": application.state.engine.dialect.name,
            "version": "0.1.0",
        }

    @application.post("/ask", dependencies=[Depends(require_token)])
    async def ask(request: AskRequest) -> dict[str, Any]:
        async with application.state.query_lock:
            try:
                result = await asyncio.to_thread(
                    answer, root, request.question, request.backend, application.state.engine
                )
            except Exception:
                # SQL and provider exceptions must not reveal local paths or credentials.
                result = {
                    "status": "error",
                    "backend": request.backend,
                    "sql": None,
                    "rows": [],
                    "columns": [],
                    "message": "The query could not run. Check the supported examples.",
                }
            audit_id = await asyncio.to_thread(record, application.state.engine, request.question, result)
            log.info(
                "analytical_query",
                question_hash=hashlib.sha256(request.question.encode()).hexdigest(),
                status=result["status"],
                audit_id=audit_id,
            )
            return {**result, "audit_id": audit_id}

    @application.get("/audit", dependencies=[Depends(require_token)])
    async def audit() -> dict[str, Any]:
        rows = await asyncio.to_thread(read_audit, application.state.engine)
        if not os.getenv("NORTHSTAR_API_TOKEN", ""):
            # Public demo requests may contain private text. Return only operational evidence.
            rows = [
                {
                    "id": row["id"],
                    "created_at": row["created_at"],
                    "backend": row["backend"],
                    "status": row["status"],
                    "row_count": row["row_count"],
                    "question_hash": hashlib.sha256(row["question"].encode()).hexdigest(),
                }
                for row in rows
            ]
        return {"rows": rows}

    @application.post("/questions", dependencies=[Depends(require_token)])
    async def question_log(request: QuestionRequest) -> dict[str, Any]:
        def persist() -> int:
            with Session(application.state.engine) as session:
                entry = QuestionLog(**request.model_dump())
                session.add(entry)
                session.commit()
                session.refresh(entry)
                assert entry.id is not None
                return entry.id

        return {"id": await asyncio.to_thread(persist), "status": "saved"}

    return application


app = create_app()
