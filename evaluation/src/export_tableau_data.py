from pathlib import Path
import sqlite3

import pandas as pd

from create_database import DATABASE_PATH


EVALUATION_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT_DIRECTORY = (
    EVALUATION_DIR / "data" / "processed"
)


def export_generation_metrics(
    database_path: Path | None = None,
    output_directory: Path | None = None,
) -> Path:
    target_database = database_path or DATABASE_PATH
    target_directory = (
        output_directory or DEFAULT_OUTPUT_DIRECTORY
    )

    if not target_database.exists():
        raise FileNotFoundError(
            f"Evaluation database not found: "
            f"{target_database}"
        )

    target_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    with sqlite3.connect(target_database) as connection:
        dataframe = pd.read_sql_query(
            """
            SELECT *
            FROM generation_metrics
            ORDER BY created_at, generation_id
            """,
            connection,
        )

    output_path = (
        target_directory / "generation_metrics.csv"
    )

    dataframe.to_csv(
        output_path,
        index=False,
    )

    print(
        f"Exported {len(dataframe)} generation records "
        f"to {output_path}"
    )

    return output_path

def export_model_datasets(
    database_path: Path | None = None,
    output_directory: Path | None = None,
) -> dict[str, Path]:
    target_database = database_path or DATABASE_PATH
    target_directory = (
        output_directory or DEFAULT_OUTPUT_DIRECTORY
    )

    if not target_database.exists():
        raise FileNotFoundError(
            f"Evaluation database not found: "
            f"{target_database}"
        )

    target_directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    dataset_queries = {
        "model_summary": """
            SELECT *
            FROM model_summary
            ORDER BY
                application_name,
                request_count DESC,
                model_permaslug
        """,
        "model_latency_percentiles": """
            SELECT *
            FROM model_latency_percentiles
            ORDER BY
                application_name,
                request_count DESC,
                model_permaslug
        """,
    }

    output_paths = {}

    with sqlite3.connect(target_database) as connection:
        for dataset_name, query in dataset_queries.items():
            dataframe = pd.read_sql_query(
                query,
                connection,
            )

            output_path = (
                target_directory
                / f"{dataset_name}.csv"
            )

            dataframe.to_csv(
                output_path,
                index=False,
            )

            output_paths[dataset_name] = output_path

            print(
                f"Exported {len(dataframe)} rows "
                f"to {output_path}"
            )

    return output_paths


def export_all_tableau_datasets() -> dict[str, Path]:
    generation_path = export_generation_metrics()
    model_paths = export_model_datasets()

    return {
        "generation_metrics": generation_path,
        **model_paths,
    }


if __name__ == "__main__":
    export_all_tableau_datasets()