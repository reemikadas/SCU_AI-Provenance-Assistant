import sqlite3

import pandas as pd

from import_openrouter_csv import import_csv


def test_imports_valid_openrouter_csv(tmp_path):
    csv_path = tmp_path / "openrouter_activity.csv"
    database_path = tmp_path / "openrouter_metrics.db"

    activity_record = {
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

    pd.DataFrame([activity_record]).to_csv(
        csv_path,
        index=False,
    )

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