import sqlite3

from create_database import create_database
from create_metric_views import create_metric_views

def insert_sample_generation(database_path,
                             generation_id="gen-metric-test-001",
                             generation_time_ms=2500,
                             time_to_first_token_ms=600,) -> None:
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            INSERT INTO openrouter_generations (
                generation_id,
                created_at,
                cost_total,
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
                finish_reason_normalized,
                generation_time_ms,
                time_to_first_token_ms,
                app_name,
                api_key_disabled,
                source_file,
                ingested_at
            )
            VALUES (
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?,
                ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
            )
            """,
            (
                generation_id,
                "2026-08-01T12:34:56+00:00",
                0.0025,
                0,
                500,
                100,
                25,
                200,
                "mistralai/devstral-2512",
                "Mistral",
                "standard",
                0,
                1,
                "stop",
                generation_time_ms,
                time_to_first_token_ms,
                "AI Provenance Assistant",
                0,
                "test_activity.csv",
                "2026-08-02T00:00:00+00:00",
            ),
        )

        connection.commit()

def test_creates_tableau_ready_generation_metrics(tmp_path,):
    database_path = tmp_path / "openrouter_metrics.db"

    create_database(database_path)
    insert_sample_generation(database_path)
    create_metric_views(database_path)

    with sqlite3.connect(database_path) as connection:
        metric = connection.execute(
            """
            SELECT
                request_date_utc,
                request_hour_utc,
                configured_model_role,
                total_tokens,
                non_reasoning_completion_tokens,
                generation_time_seconds,
                time_to_first_token_seconds,
                used_cache,
                cache_percentage,
                reached_token_limit,
                oversized_prompt
            FROM generation_metrics
            """
        ).fetchone()

        assert metric == (
            "2026-08-01",
            12,
            "Primary",
            600,
            75,
            2.5,
            0.6,
            1,
            40.0,
            0,
            0,
        )

def test_summarizes_metrics_by_model(
    tmp_path,
):
    database_path = tmp_path / "openrouter_metrics.db"

    create_database(database_path)
    insert_sample_generation(database_path)
    create_metric_views(database_path)

    with sqlite3.connect(database_path) as connection:
        summary = connection.execute(
            """
            SELECT
                application_name,
                model_permaslug,
                provider_name,
                configured_model_role,
                request_count,
                prompt_tokens_total,
                completion_tokens_total,
                reasoning_tokens_total,
                cached_tokens_total,
                total_tokens,
                total_cost,
                average_cost_per_request,
                average_generation_seconds,
                average_time_to_first_token_seconds,
                cache_request_rate_percentage,
                cached_prompt_percentage,
                token_limit_rate_percentage,
                oversized_prompt_rate_percentage
            FROM model_summary
            """
        ).fetchone()

    assert summary == (
        "AI Provenance Assistant",
        "mistralai/devstral-2512",
        "Mistral",
        "Primary",
        1,
        500,
        100,
        25,
        200,
        600,
        0.0025,
        0.0025,
        2.5,
        0.6,
        100.0,
        40.0,
        0.0,
        0.0,
    )

def test_calculates_median_and_p95_latency(tmp_path,):
    database_path = tmp_path / "openrouter_metrics.db"

    create_database(database_path)

    latency_values = [
        (1000, 100),
        (2000, 200),
        (3000, 300),
        (10000, 1000),
    ]

    for index, (
        generation_time_ms,
        time_to_first_token_ms,
    ) in enumerate(latency_values, start=1):
        insert_sample_generation(
            database_path=database_path,
            generation_id=f"gen-latency-{index}",
            generation_time_ms=generation_time_ms,
            time_to_first_token_ms=time_to_first_token_ms,
        )

    create_metric_views(database_path)

    with sqlite3.connect(database_path) as connection:
        percentiles = connection.execute(
            """
            SELECT
                request_count,
                median_generation_seconds,
                p95_generation_seconds,
                median_time_to_first_token_seconds,
                p95_time_to_first_token_seconds
            FROM model_latency_percentiles
            """
        ).fetchone()

    assert percentiles == (
        4,
        2.5,
        10.0,
        0.25,
        1.0,
    )