from pathlib import Path
import sqlite3

from create_database import DATABASE_PATH

VIEW_SQL = """
DROP VIEW IF EXISTS model_summary;
DROP VIEW IF EXISTS model_latency_percentiles;
DROP VIEW IF EXISTS generation_metrics;

CREATE VIEW generation_metrics AS
SELECT
    generation_id,
    created_at,

    DATE(created_at) AS request_date_utc,
    CAST(STRFTIME('%H', created_at) AS INTEGER) AS request_hour_utc,

    COALESCE(app_name, 'Unattributed') AS application_name,

    model_permaslug,
    provider_name,
    variant,

    CASE
        WHEN model_permaslug = 'mistralai/devstral-2512' THEN 'Primary'
        WHEN model_permaslug LIKE 'cohere/north-mini-code%' THEN 'Fallback'
        ELSE 'Other'
    END AS configured_model_role,

    tokens_prompt,
    tokens_completion,
    tokens_reasoning,
    tokens_cached,

    tokens_prompt + tokens_completion AS total_tokens,

    MAX(
        tokens_completion - tokens_reasoning,
        0    
    ) AS non_reasoning_completion_tokens,

    cost_total,
    cost_cache,

    generation_time_ms,
    generation_time_ms / 1000.0 AS generation_time_seconds,

    time_to_first_token_ms,
    time_to_first_token_ms / 1000.0 AS time_to_first_token_seconds,

    CASE
        WHEN tokens_cached > 0 THEN 1
        ELSE 0
    END AS used_cache,

    CASE
        WHEN tokens_prompt > 0
            THEN ROUND(
                tokens_cached * 100.0 / tokens_prompt,
                2
            )
        ELSE 0
    END AS cache_percentage,

    CASE
        WHEN finish_reason_normalized = 'length'
            THEN 1
        ELSE 0
    END AS reached_token_limit,

    CASE
        WHEN tokens_prompt > 32000 THEN 1
        ELSE 0
    END AS oversized_prompt,

    finish_reason_raw,
    finish_reason_normalized,
    cancelled,
    streamed,

    source_file,
    ingested_at
FROM openrouter_generations;

CREATE VIEW model_summary AS
SELECT
    application_name,
    model_permaslug,
    provider_name,
    configured_model_role,

    COUNT(*) AS request_count,

    SUM(tokens_prompt) AS prompt_tokens_total,
    SUM(tokens_completion) AS completion_tokens_total,
    SUM(tokens_reasoning) AS reasoning_tokens_total,
    SUM(tokens_cached) AS cached_tokens_total,
    SUM(total_tokens) AS total_tokens,

    ROUND(
        SUM(cost_total),
        6
    ) AS total_cost,

    ROUND(
        AVG(cost_total),
        6
    ) AS average_cost_per_request,

    ROUND(
        AVG(generation_time_seconds),
        3
    ) AS average_generation_seconds,

    ROUND(
        AVG(time_to_first_token_seconds),
        3
    ) AS average_time_to_first_token_seconds,

    ROUND(
        AVG(used_cache) * 100.0,
        2
    ) AS cache_request_rate_percentage,

    CASE
        WHEN SUM(tokens_prompt) > 0
            THEN ROUND(
                SUM(tokens_cached) * 100.0
                    / SUM(tokens_prompt),
                2
            )
        ELSE 0
    END AS cached_prompt_percentage,

    ROUND(
        AVG(reached_token_limit) * 100.0,
        2
    ) AS token_limit_rate_percentage,

    ROUND(
        AVG(oversized_prompt) * 100.0,
        2
    ) AS oversized_prompt_rate_percentage

FROM generation_metrics

GROUP BY
    application_name,
    model_permaslug,
    provider_name,
    configured_model_role;

CREATE VIEW model_latency_percentiles AS
WITH ranked_metrics AS (
    SELECT
        application_name,
        model_permaslug,
        provider_name,
        configured_model_role,

        generation_time_seconds,
        time_to_first_token_seconds,

        ROW_NUMBER() OVER (
            PARTITION BY
                application_name,
                model_permaslug,
                provider_name,
                configured_model_role
            ORDER BY generation_time_seconds
        ) AS generation_rank,

        ROW_NUMBER() OVER (
            PARTITION BY
                application_name,
                model_permaslug,
                provider_name,
                configured_model_role
            ORDER BY time_to_first_token_seconds
        ) AS first_token_rank,

        COUNT(*) OVER (
            PARTITION BY
                application_name,
                model_permaslug,
                provider_name,
                configured_model_role
        ) AS request_count

    FROM generation_metrics

    WHERE generation_time_seconds IS NOT NULL
      AND time_to_first_token_seconds IS NOT NULL
)

SELECT
    application_name,
    model_permaslug,
    provider_name,
    configured_model_role,
    request_count,

    ROUND(
        AVG(
            CASE
                WHEN generation_rank IN (
                    (request_count + 1) / 2,
                    (request_count + 2) / 2
                )
                THEN generation_time_seconds
            END
        ),
        3
    ) AS median_generation_seconds,

    ROUND(
        MAX(
            CASE
                WHEN generation_rank =
                    (95 * request_count + 99) / 100
                THEN generation_time_seconds
            END
        ),
        3
    ) AS p95_generation_seconds,

    ROUND(
        AVG(
            CASE
                WHEN first_token_rank IN (
                    (request_count + 1) / 2,
                    (request_count + 2) / 2
                )
                THEN time_to_first_token_seconds
            END
        ),
        3
    ) AS median_time_to_first_token_seconds,

    ROUND(
        MAX(
            CASE
                WHEN first_token_rank =
                    (95 * request_count + 99) / 100
                THEN time_to_first_token_seconds
            END
        ),
        3
    ) AS p95_time_to_first_token_seconds

FROM ranked_metrics

GROUP BY
    application_name,
    model_permaslug,
    provider_name,
    configured_model_role,
    request_count;
"""

def create_metric_views(database_path: Path | None = None,) -> Path:
    target_path = database_path or DATABASE_PATH

    if not target_path.exists():
        raise FileNotFoundError(
            f"Evaluation database not found: {target_path}"
        )
    
    with sqlite3.connect(target_path) as connection:
        connection.executescript(VIEW_SQL)
        connection.commit()

    print(f"Metric views created successfully: {target_path}")
    return target_path

if __name__ == "__main__":
    create_metric_views()