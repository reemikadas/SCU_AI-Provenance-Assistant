import sqlite3
import pandas as pd
from export_tableau_data import export_generation_metrics

def test_exports_generation_metrics_for_tableau(tmp_path,):
    database_path = tmp_path / "openrouter_metrics.db"
    output_directory = tmp_path / "processed"

    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE generation_metrics (
                generation_id TEXT,
                created_at TEXT,
                application_name TEXT,
                model_permaslug TEXT,
                provider_name TEXT,
                configured_model_role TEXT,
                total_tokens INTEGER,
                cost_total REAL,
                generation_time_seconds REAL,
                reached_token_limit INTEGER
            )
            """
        )

        connection.execute(
            """
            INSERT INTO generation_metrics
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                "gen-export-test-001",
                "2026-08-01T12:00:00+00:00",
                "AI Provenance Assistant",
                "mistralai/devstral-2512",
                "Mistral",
                "Primary",
                600,
                0.0025,
                2.5,
                0,
            ),
        )

        connection.commit()

    output_path = export_generation_metrics(
        database_path=database_path,
        output_directory=output_directory,
    )

    exported_data = pd.read_csv(output_path)

    assert output_path.exists()
    assert output_path.name == "generation_metrics.csv"
    assert len(exported_data) == 1

    assert list(exported_data.columns) == [
        "generation_id",
        "created_at",
        "application_name",
        "model_permaslug",
        "provider_name",
        "configured_model_role",
        "total_tokens",
        "cost_total",
        "generation_time_seconds",
        "reached_token_limit",
    ]

    assert (
        exported_data.loc[0, "generation_id"]
        == "gen-export-test-001"
    )

    assert (
        exported_data.loc[0, "total_tokens"]
        == 600
    )

    assert not any(
        column.startswith("Unnamed:")
        for column in exported_data.columns
    )