import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from import_openrouter_csv import import_csv


SAMPLE_ACTIVITY_RECORD = {
    "generation_id": "gen-test-001",
    "created_at": "2026-08-01T12:00:00Z",
    "cost_total": 0.0025,
    "cost_web_search": None,
    "cost_cache": -0.0005,
    "cost_file_processing": None,
    "byok_usage_inference": 0,
    "tokens_prompt": 500,
    "tokens_completion": 100,
    "tokens_reasoning": 25,
    "tokens_cached": 200,
    "model_permaslug": "mistralai/devstral-2512",
    "provider_name": "Mistral",
    "variant": "standard",
    "cancelled": False,
    "streamed": True,
    "user": None,
    "finish_reason_raw": "stop",
    "finish_reason_normalized": "stop",
    "generation_time_ms": 2500,
    "time_to_first_token_ms": 600,
    "app_name": "AI Provenance Assistant",
    "api_key_name": "evaluation-test-key",
    "api_key_disabled": False,
}


def write_sample_csv(csv_path: Path) -> None:
    pd.DataFrame([SAMPLE_ACTIVITY_RECORD]).to_csv(
        csv_path,
        index=False,
    )


def test_imports_valid_openrouter_csv(tmp_path):
    csv_path = tmp_path / "openrouter_activity.csv"
    database_path = tmp_path / "openrouter_metrics.db"

    write_sample_csv(csv_path)

    import_csv(
        csv_path,
        database_path=database_path,
    )

    with sqlite3.connect(database_path) as connection:
        generation = connection.execute(
            """
            SELECT
                generation_id,
                model_permaslug,
                tokens_prompt,
                tokens_completion,
                finish_reason_normalized
            FROM openrouter_generations
            """
        ).fetchone()

        import_run = connection.execute(
            """
            SELECT
                rows_read,
                rows_inserted,
                rows_skipped,
                status
            FROM import_runs
            """
        ).fetchone()

    assert generation == (
        "gen-test-001",
        "mistralai/devstral-2512",
        500,
        100,
        "stop",
    )

    assert import_run == (
        1,
        1,
        0,
        "completed",
    )


def test_skips_an_exact_file_already_imported(
    tmp_path,
    capsys,
):
    csv_path = tmp_path / "openrouter_activity.csv"
    database_path = tmp_path / "openrouter_metrics.db"

    write_sample_csv(csv_path)

    import_csv(
        csv_path,
        database_path=database_path,
    )

    import_csv(
        csv_path,
        database_path=database_path,
    )

    captured_output = capsys.readouterr().out

    with sqlite3.connect(database_path) as connection:
        generation_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM openrouter_generations
            """
        ).fetchone()[0]

        import_run_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM import_runs
            """
        ).fetchone()[0]

    assert generation_count == 1
    assert import_run_count == 1

    assert (
        "Import skipped: this exact file was "
        "already imported successfully."
        in captured_output
    )

def test_rejects_csv_missing_a_required_column(tmp_path,):
    csv_path = tmp_path / "invalid_activity.csv"
    database_path = tmp_path/ "openrouter_metrics.db"

    invalid_record = SAMPLE_ACTIVITY_RECORD.copy()
    invalid_record.pop("generation_id")

    pd.DataFrame([invalid_record]).to_csv(csv_path, index=False,)

    with pytest.raises(ValueError, match="missing required columns: generation_id",):
        import_csv(csv_path, database_path=database_path,)
    
    with sqlite3.connect(database_path) as connection:
        generation_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM openrouter_generations
            """
        ).fetchone()[0]

        import_run = connection.execute(
            """
            SELECT
                rows_read,
                rows_inserted,
                rows_skipped,
                status,
                error_message
            FROM import_runs
            """
        ).fetchone()
    
    assert generation_count == 0

    assert import_run[:4] == (
        0,
        0,
        0,
        "failed",
    )

    assert (
        "missing required columns: generation_id"
        in import_run[4]
    )

def test_imports_only_new_generations_from_overlapping_exports(tmp_path,):
    first_csv_path = tmp_path / "first_activity_export.csv"
    second_csv_path = tmp_path / "second_activity_export.csv"
    database_path = tmp_path / "openrouter_metrics.db"

    first_record = SAMPLE_ACTIVITY_RECORD.copy()

    second_record = SAMPLE_ACTIVITY_RECORD.copy()
    second_record["generation_id"] = "gen-test-002"
    second_record["created_at"] = "2026-08-01T12:05:00Z"
    second_record["tokens_prompt"] = 600
    second_record["tokens_completion"] = 120

    pd.DataFrame([first_record]).to_csv(
        first_csv_path,
        index=False,
    )

    pd.DataFrame(
        [
            first_record,
            second_record,
        ]
    ).to_csv(
        second_csv_path,
        index=False,
    )

    import_csv(
        first_csv_path,
        database_path=database_path,
    )

    import_csv(
        second_csv_path,
        database_path=database_path,
    )

    with sqlite3.connect(database_path) as connection:
        generation_ids = connection.execute(
            """
            SELECT generation_id
            FROM openrouter_generations
            ORDER BY generation_id
            """
        ).fetchall()

        import_runs = connection.execute(
            """
            SELECT
                source_file,
                rows_read,
                rows_inserted,
                rows_skipped,
                status
            FROM import_runs
            ORDER BY run_id
            """
        ).fetchall()

    assert generation_ids == [
        ("gen-test-001",),
        ("gen-test-002",),
    ]

    assert import_runs == [
        (
            "first_activity_export.csv",
            1,
            1,
            0,
            "completed",
        ),
        (
            "second_activity_export.csv",
            2,
            1,
            1,
            "completed",
        ),
    ]