from __future__ import annotations

import argparse
import hashlib
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from create_database import DATABASE_PATH, create_database

REQUIRED_COLUMNS = {
    "generation_id",
    "created_at",
    "cost_total",
    "cost_web_search",
    "cost_cache",
    "cost_file_processing",
    "byok_usage_inference",
    "tokens_prompt",
    "tokens_completion",
    "tokens_reasoning",
    "tokens_cached",
    "model_permaslug",
    "provider_name",
    "variant",
    "cancelled",
    "streamed",
    "user",
    "finish_reason_raw",
    "finish_reason_normalized",
    "generation_time_ms",
    "time_to_first_token_ms",
    "app_name",
    "api_key_name",
    "api_key_disabled",
}

INSERT_SQL = """
INSERT OR IGNORE INTO openrouter_generations (
    generation_id,
    created_at,
    cost_total,
    cost_web_search,
    cost_cache,
    cost_file_processing,
    byok_usage_inference,
    tokens_prompt,
    tokens_completion,
    tokens_reasoning,
    tokens_cached,
    model_permaslug,
    provider_name,
    variant,
    cancelled,
    streamed,
    user_identifier,
    finish_reason_raw,
    finish_reason_normalized,
    generation_time_ms,
    time_to_first_token_ms,
    app_name,
    api_key_name,
    api_key_disabled,
    source_file,
    source_row_number,
    ingested_at
)
VALUES (
    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
    ?, ?, ?, ?, ?, ?, ?
)
"""

def calculate_sha256(file_path: Path) -> str:
    digest = hashlib.sha256()

    with file_path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)

    return digest.hexdigest()

def optional_text(value: Any) -> str | None:
    if pd.isna(value):
        return None
    
    text = str(value).strip()
    return text if text else None

def required_text (value: Any, field_name: str, row_number: int) -> str:
    text = optional_text(value)

    if text is None:
        raise ValueError(
            f"Row {row_number}: {field_name} cannot be empty."
        )
    
    return text

def optional_float(value: Any) -> float | None:
    if pd.isna(value):
        return None
    
    return float(value)

def required_float(value: Any, field_name: str, row_number: int,) -> float:
    if pd.isna(value):
        raise ValueError(
            f"Row {row_number}: {field_name} cannot be empty."
        )
    
    return float(value)

def optional_integer(value: Any) -> int | None:
    if pd.isna(value):
        return None

    return int(value)

def required_integer(value: Any, field_name: str, row_number: int,) -> int:
    if pd.isna(value):
        raise ValueError(
            f"Row {row_number}: {field_name} cannot be empty."
        )
    
    return int(value)

def normalize_boolean(value: Any, field_name: str, row_number: int,) -> int:
    if pd.isna(value):
        raise ValueError(
            f"Row {row_number}: {field_name} cannot be empty."
        )

    if isinstance(value, bool):
        return int(value)
    
    normalized = str(value).strip().lower()

    if normalized in {"true", "1", "yes"}:
        return 1
    
    if normalized in {"false", "0", "no"}:
        return 0
    
    raise ValueError(
        f"Row {row_number}: invalid Boolean value "
        f"for {field_name}: {value}"
    )

def normalize_timestamp(value: Any, row_number: int,) -> str:
    try:
        timestamp = pd.to_datetime(value, utc=True)
    except Exception as error:
        raise ValueError(
            f"Row {row_number}: invalid created_at value: {value}"
        ) from error
    
    if pd.isna(timestamp):
        raise ValueError(
            f"Row {row_number}: created_at cannot be empty."
        )

    return timestamp.isoformat()

def validate_dataframe(dataframe: pd.DataFrame) -> None:
    missing_columns = REQUIRED_COLUMNS - set(dataframe.columns)

    if missing_columns:
        missing_list = ", ".join(sorted(missing_columns))
        raise ValueError(
            f"CSV is missing required columns: {missing_list}"
        )

    if dataframe.empty:
        raise ValueError("The CSV contains no generation records.")
    
    if dataframe["generation_id"].isna().any():
        raise ValueError("One or more generation IDs are missing.")
    
    duplicate_count = int(
        dataframe["generation_id"].duplicated().sum()
    )

    if duplicate_count:
        raise ValueError(
            f"The CSV contains {duplicate_count} duplicate "
            "generation IDs."
        )

def convert_rows(dataframe: pd.DataFrame, source_file: str,
                 ingested_at: str,) -> list[tuple[Any, ...]]:
    converted_rows = []

    for dataframe_index, record in dataframe.iterrows():
        csv_row_number = int(dataframe_index) + 2

        converted_rows.append(
            (
                required_text(
                    record["generation_id"],
                    "generation_id",
                    csv_row_number,
                ),
                normalize_timestamp(
                    record["created_at"],
                    csv_row_number,
                ),
                required_float(
                    record["cost_total"],
                    "cost_total",
                    csv_row_number,
                ),
                optional_float(record["cost_web_search"]),
                optional_float(record["cost_cache"]),
                optional_float(record["cost_file_processing"]),
                required_float(
                    record["byok_usage_inference"],
                    "byok_usage_inference",
                    csv_row_number,
                ),
                required_integer(
                    record["tokens_prompt"],
                    "tokens_prompt",
                    csv_row_number,
                ),
                required_integer(
                    record["tokens_completion"],
                    "tokens_completion",
                    csv_row_number,
                ),
                required_integer(
                    record["tokens_reasoning"],
                    "tokens_reasoning",
                    csv_row_number,
                ),
                required_integer(
                    record["tokens_cached"],
                    "tokens_cached",
                    csv_row_number,
                ),
                required_text(
                    record["model_permaslug"],
                    "model_permaslug",
                    csv_row_number,
                ),
                required_text(
                    record["provider_name"],
                    "provider_name",
                    csv_row_number,
                ),
                optional_text(record["variant"]),
                normalize_boolean(
                    record["cancelled"],
                    "cancelled",
                    csv_row_number,
                ),
                normalize_boolean(
                    record["streamed"],
                    "streamed",
                    csv_row_number,
                ),
                optional_text(record["user"]),
                optional_text(record["finish_reason_raw"]),
                optional_text(record["finish_reason_normalized"]),
                optional_integer(record["generation_time_ms"]),
                optional_integer(record["time_to_first_token_ms"]),
                optional_text(record["app_name"]),
                optional_text(record["api_key_name"]),
                normalize_boolean(
                    record["api_key_disabled"],
                    "api_key_disabled",
                    csv_row_number,
                ),
                source_file,
                csv_row_number,
                ingested_at,
            )
        )

    return converted_rows

def begin_import(
        connection: sqlite3.Connection,
        source_file: str,
        source_sha256: str,
        started_at: str,
) -> int | None:
    previous_run = connection.execute(
        """
        SELECT run_id, status
        FROM import_runs
        WHERE source_sha256 = ?
        """,
        (source_sha256,),
    ).fetchone()

    if previous_run and previous_run[1] == "completed":
        return None
    
    if previous_run:
        run_id = int(previous_run[0])

        connection.execute(
            """
            UPDATE import_runs
            SET
                source_file = ?,
                started_at = ?,
                completed_at = NULL,
                rows_read = 0,
                rows_inserted = 0,
                rows_skipped = 0,
                status = 'running',
                error_message = Null
            WHERE run_id = ?
            """,
            (source_file, started_at, run_id),
        )
    else:
        cursor = connection.execute(
            """
            INSERT INTO import_runs (
                source_file,
                source_sha256,
                started_at,
                status
            )
            VALUES (?, ?, ?, 'running')
            """,
                (source_file, source_sha256, started_at),
        )

        run_id = int(cursor.lastrowid)
    
    connection.commit()
    return run_id

def import_csv(file_path: Path, database_path: Path | None = None,) -> None:
    resolved_path = file_path.expanduser().resolve()

    if not resolved_path.exists():
        raise FileNotFoundError(
            f"CSV file not found: {resolved_path}"
        )
    
    if resolved_path.suffix.lower() != ".csv":
        raise ValueError("The input file must use the .csv extension.")
    
    target_database_path = database_path or DATABASE_PATH
    create_database(target_database_path)

    source_sha256 = calculate_sha256(resolved_path)
    started_at = datetime.now(timezone.utc).isoformat()

    with sqlite3.connect(target_database_path) as connection:
        run_id = begin_import(
            connection=connection,
            source_file=resolved_path.name,
            source_sha256=source_sha256,
            started_at=started_at,
        )

        if run_id is None:
            print(
                "Import skipped: this exact file was "
                "already imported successfully."
            )
            return
        
        try:
            dataframe = pd.read_csv(resolved_path)
            validate_dataframe(dataframe)

            ingested_at = datetime.now(timezone.utc).isoformat()

            converted_rows = convert_rows(
                dataframe=dataframe,
                source_file=resolved_path.name,
                ingested_at=ingested_at,
            )

            changes_before = connection.total_changes

            connection.executemany(
                INSERT_SQL,
                converted_rows,
            )

            rows_inserted = (
                connection.total_changes - changes_before
            )
            rows_read = len(converted_rows)
            rows_skipped = rows_read - rows_inserted
            completed_at = datetime.now(timezone.utc).isoformat()

            connection.execute(
                """
                UPDATE import_runs
                SET
                    completed_at = ?,
                    rows_read = ?,
                    rows_inserted = ?,
                    rows_skipped = ?,
                    status = 'completed',
                    error_message = NULL
                WHERE run_id = ?
                """,
                (
                    completed_at,
                    rows_read,
                    rows_inserted,
                    rows_skipped,
                    run_id,
                ),
            )

            connection.commit()
        
        except Exception as error:
            connection.rollback()

            connection.execute(
                """
                UPDATE import_runs
                SET
                    completed_at = ?,
                    status = 'failed',
                    error_message = ?
                WHERE run_id = ?
                """,
                (
                    datetime.now(timezone.utc).isoformat(),
                    str(error),
                    run_id,
                ),
            )

            connection.commit()
            raise
    
    print("Import completed successfully.")
    print(f"Rows read: {rows_read}")
    print(f"Rows inserted: {rows_inserted}")
    print(f"Rows skipped as duplicates: {rows_skipped}")
    print(f"Database: {target_database_path}")

def parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import an OpenRouter activity CSV into SQLite."
    )

    parser.add_argument(
        "csv_file",
        type=Path,
        help="Path to the OpenRouter activity CSV file.",
    )

    return parser.parse_args()

if __name__ == "__main__":
    arguments = parse_arguments()
    import_csv(arguments.csv_file)