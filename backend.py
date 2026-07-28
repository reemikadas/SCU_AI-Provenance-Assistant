from __future__ import annotations

import csv
import io
import logging
from pathlib import Path
from collections.abc import Iterator
from typing import Any, Literal, Protocol

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, ConfigDict, Field

from core.config import Settings
from core.database import CsvDatabase, MySQLDatabase
from core.llm_client import CompatibleLLMClient
from core.service import ProvenanceService


LOGGER = logging.getLogger(__name__)


class QueryService(Protocol):
    def ask(
        self,
        question: str,
        history: list[dict[str, str]],
        previous_sql: str | None = None,
        page_size: int = 25,
    ) -> dict[str, Any]: ...

    def page(self, sql: str, page: int, page_size: int = 25) -> dict[str, Any]: ...

    def export(self, sql: str) -> dict[str, Any]: ...


class HistoryMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    role: str = Field(pattern="^(user|assistant)$")
    content: str = Field(min_length=1, max_length=2_000)


class QueryRequest(BaseModel):
    question: str = Field(min_length=2, max_length=1_000)
    history: list[HistoryMessage] = Field(default_factory=list, max_length=20)
    previous_sql: str | None = Field(default=None, max_length=20_000)
    page_size: Literal[25, 50, 100] = 25


class PageRequest(BaseModel):
    sql: str = Field(min_length=6, max_length=20_000)
    page: int = Field(ge=1, le=10_000)
    page_size: Literal[25, 50, 100] = 25


class ExportRequest(BaseModel):
    sql: str = Field(min_length=6, max_length=20_000)
    question: str = Field(default="Collection search", min_length=2, max_length=1_000)


def create_app(service: QueryService | None = None) -> FastAPI:
    app = FastAPI(title="AI Provenance API", version="2.0.0")
    app.state.query_service = service
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://127.0.0.1:5000",
            "http://localhost:5000",
            "http://127.0.0.1:5001",
            "http://localhost:5001",
        ],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/api/query")
    def query(payload: QueryRequest, request: Request) -> dict[str, Any]:
        query_service = request.app.state.query_service
        if query_service is None:
            try:
                settings = Settings.from_env()
                settings.validate_runtime()
                database = (
                    CsvDatabase(Path(settings.data_dir))
                    if settings.data_source == "csv"
                    else MySQLDatabase(settings)
                )
                query_service = ProvenanceService(
                    settings=settings,
                    llm=CompatibleLLMClient(settings),
                    database=database,
                )
                request.app.state.query_service = query_service
            except RuntimeError as exc:
                raise HTTPException(
                    status_code=503,
                    detail="The server is missing required configuration.",
                ) from exc
        safe_history = [message.model_dump() for message in payload.history[-6:]]
        try:
            return query_service.ask(
                payload.question.strip(),
                safe_history,
                payload.previous_sql,
                payload.page_size,
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail=(
                    "I could not safely translate that question. "
                    "Please rephrase it or add a filter."
                ),
            ) from exc
        except Exception as exc:
            LOGGER.exception("Query execution failed")
            raise HTTPException(
                status_code=502,
                detail=(
                    "The database or model provider is temporarily unavailable. "
                    "Please try again."
                ),
            ) from exc

    @app.post("/api/page")
    def page(payload: PageRequest, request: Request) -> dict[str, Any]:
        query_service = request.app.state.query_service
        if query_service is None:
            raise HTTPException(
                status_code=503,
                detail="Run one collection search before requesting another page.",
            )
        try:
            return query_service.page(payload.sql, payload.page, payload.page_size)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="The page request was not valid.") from exc
        except Exception as exc:
            LOGGER.exception("Page execution failed")
            raise HTTPException(
                status_code=502,
                detail="The database is temporarily unavailable. Please try again.",
            ) from exc

    @app.post("/api/export")
    def export(payload: ExportRequest, request: Request) -> StreamingResponse:
        query_service = request.app.state.query_service
        if query_service is None:
            raise HTTPException(
                status_code=503,
                detail="Run one collection search before exporting results.",
            )
        try:
            result = query_service.export(payload.sql)
            return StreamingResponse(
                _generate_csv(payload.question.strip(), result),
                media_type="text/csv",
                headers={
                    "Content-Disposition": (
                        'attachment; filename="provenance-results.csv"'
                    )
                },
            )
        except ValueError as exc:
            raise HTTPException(
                status_code=422,
                detail="The results could not be safely exported.",
            ) from exc
        except Exception as exc:
            LOGGER.exception("Export failed")
            raise HTTPException(
                status_code=502,
                detail="The database is temporarily unavailable. Please try again.",
            ) from exc

    return app


def _generate_csv(question: str, result: dict[str, Any]) -> Iterator[str]:
    output = io.StringIO(newline="")
    writer = csv.writer(output)

    def write_row(row: list[Any]) -> str:
        output.seek(0)
        output.truncate(0)
        writer.writerow(row)
        return output.getvalue()

    yield write_row([f"Research question: {question}"])
    yield write_row([f"Exported records: {result['row_count']:,}"])
    yield write_row([f"Executed SQL: {result['sql']}"])
    yield write_row([])
    yield write_row(result["columns"])
    rows = result["rows"]
    try:
        for row in rows:
            yield write_row(["" if value is None else value for value in row])
    finally:
        close = getattr(rows, "close", None)
        if close is not None:
            close()


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("backend:app", host="127.0.0.1", port=8000, reload=True)
