from __future__ import annotations

import re
from collections.abc import Iterator
from typing import Any, Protocol

from core.config import Settings
from core.llm_client import LLMCompletion
from core.prompts import build_sql_messages
from core.sql_policy import paginate_sql


SUPPORTED_PAGE_SIZES = {25, 50, 100}
DEFAULT_PAGE_SIZE = 25


class LLM(Protocol):
    def complete(
        self, messages: list[dict[str, str]], *, max_tokens: int
    ) -> LLMCompletion: ...


class Database(Protocol):
    def execute(self, sql: str) -> tuple[list[str], list[list[Any]]]: ...

    def stream(
        self, sql: str, *, batch_size: int
    ) -> tuple[list[str], Iterator[list[Any]]]: ...


class ProvenanceService:
    def __init__(self, *, settings: Settings, llm: LLM, database: Database):
        self.settings = settings
        self.llm = llm
        self.database = database

    def ask(
        self,
        question: str,
        history: list[dict[str, Any]],
        previous_sql: str | None = None,
        page_size: int = DEFAULT_PAGE_SIZE,
    ) -> dict[str, Any]:
        page_size = self._validated_page_size(page_size)
        if previous_sql and _is_sql_follow_up(question):
            return {
                "answer": "Here is the SQL query used for the previous result.",
                "columns": [],
                "rows": [],
                "row_count": 0,
                "truncated": False,
                "has_more": False,
                "sql": previous_sql,
                "base_sql": None,
                "page": None,
                "page_size": page_size,
                "total_count": 0,
                "query_only": True,
            }

        safe_history = [
            {"role": item.get("role", ""), "content": item.get("content", "")}
            for item in history
            if item.get("role") in {"user", "assistant"} and item.get("content")
        ]
        messages = build_sql_messages(
            question,
            safe_history,
            max_history_messages=self.settings.max_history_messages,
            max_prompt_chars=self.settings.max_prompt_chars,
        )
        completion = self.llm.complete(
            messages, max_tokens=self.settings.llm_max_tokens
        )
        base_sql, _ = paginate_sql(
            _extract_sql(completion.content),
            allowed_tables={"art_data", "artwork_images"},
            page=1,
            page_size=page_size,
            question=question,
        )
        result = self._execute_page(base_sql, page=1, page_size=page_size)
        result["model_used"] = completion.model
        return result

    def page(
        self, sql: str, page: int, page_size: int = DEFAULT_PAGE_SIZE
    ) -> dict[str, Any]:
        return self._execute_page(
            sql, page=page, page_size=self._validated_page_size(page_size)
        )

    def export(self, sql: str) -> dict[str, Any]:
        base_sql, _ = paginate_sql(
            sql, allowed_tables={"art_data", "artwork_images"}, page=1, page_size=1
        )
        count_sql = (
            "SELECT COUNT(*) AS total_count FROM "
            f"({base_sql}) AS counted_results"
        )
        _, count_rows = self.database.execute(count_sql)
        row_count = int(count_rows[0][0]) if count_rows else 0
        if row_count > self.settings.max_export_rows:
            raise ValueError("The export is larger than the configured safety limit.")
        export_sql = (
            f"SELECT * FROM ({base_sql}) AS exported_results "
            f"LIMIT {self.settings.max_export_rows + 1}"
        )
        columns, rows = self.database.stream(export_sql, batch_size=1_000)
        return {
            "columns": columns,
            "rows": rows,
            "row_count": row_count,
            "sql": export_sql,
        }

    def _execute_page(
        self, sql: str, *, page: int, page_size: int
    ) -> dict[str, Any]:
        base_sql, executed_sql = paginate_sql(
            sql,
            allowed_tables={"art_data", "artwork_images"},
            page=page,
            page_size=page_size,
        )
        count_sql = (
            "SELECT COUNT(*) AS total_count FROM "
            f"({base_sql}) AS counted_results"
        )
        _, count_rows = self.database.execute(count_sql)
        total_count = int(count_rows[0][0]) if count_rows else 0
        columns, rows = self.database.execute(executed_sql)
        serializable_rows = [list(row) for row in rows[:page_size]]
        has_more = page * page_size < total_count

        if not serializable_rows:
            answer = "No matching records were found."
        elif len(serializable_rows) == 1 and len(columns) == 1 and page == 1 and not has_more:
            answer = f"The result is {serializable_rows[0][0]}."
        else:
            first_record = ((page - 1) * page_size) + 1
            last_record = first_record + len(serializable_rows) - 1
            answer = (
                f"Showing records {first_record} to {last_record} "
                f"of {total_count:,}."
            )

        return {
            "answer": answer,
            "columns": columns,
            "rows": serializable_rows,
            "row_count": len(serializable_rows),
            "truncated": has_more,
            "has_more": has_more,
            "sql": executed_sql,
            "base_sql": base_sql,
            "page": page,
            "page_size": page_size,
            "total_count": total_count,
            "query_only": False,
        }

    def _validated_page_size(self, page_size: int) -> int:
        if page_size not in SUPPORTED_PAGE_SIZES:
            raise ValueError("Page size must be 25, 50, or 100.")
        if page_size > self.settings.max_query_rows:
            raise ValueError("Page size exceeds the configured row limit.")
        return page_size


def _extract_sql(text: str) -> str:
    cleaned = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL | re.IGNORECASE)
    cleaned = cleaned.strip()
    if len(cleaned) >= 2 and cleaned[0] == cleaned[-1] and cleaned[0] in {"'", '"'}:
        cleaned = cleaned[1:-1].strip()
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fenced:
        return fenced.group(1).strip()
    match = re.search(r"\b(?:SELECT|WITH)\b.*", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if not match:
        raise ValueError("The model did not return a SQL SELECT statement.")
    return match.group(0).strip()


def _is_sql_follow_up(question: str) -> bool:
    normalized = question.lower()
    mentions_sql = bool(re.search(r"\b(sql|query)\b", normalized))
    refers_back = bool(
        re.search(r"\b(previous|above|last|executed|used|generated|provide|show)\b", normalized)
    )
    return mentions_sql and refers_back
