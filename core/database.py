from __future__ import annotations

from pathlib import Path
from collections.abc import Iterator
from typing import Any

import duckdb
import mysql.connector
import sqlglot

from core.config import Settings


class MySQLDatabase:
    def __init__(self, settings: Settings):
        self.settings = settings

    def execute(self, sql: str) -> tuple[list[str], list[list[Any]]]:
        connection = mysql.connector.connect(
            host=self.settings.db_host,
            port=self.settings.db_port,
            database=self.settings.db_name,
            user=self.settings.db_user,
            password=self.settings.db_password,
            connection_timeout=self.settings.db_connect_timeout,
            autocommit=True,
        )
        cursor = None
        try:
            cursor = connection.cursor()
            cursor.execute(
                f"SET SESSION MAX_EXECUTION_TIME = {self.settings.db_query_timeout_ms}"
            )
            cursor.execute(sql)
            rows = cursor.fetchall()
            columns = [description[0] for description in cursor.description or []]
            return columns, [list(row) for row in rows]
        finally:
            if cursor is not None:
                cursor.close()
            connection.close()

    def stream(
        self, sql: str, *, batch_size: int
    ) -> tuple[list[str], Iterator[list[Any]]]:
        connection = mysql.connector.connect(
            host=self.settings.db_host,
            port=self.settings.db_port,
            database=self.settings.db_name,
            user=self.settings.db_user,
            password=self.settings.db_password,
            connection_timeout=self.settings.db_connect_timeout,
            autocommit=True,
        )
        cursor = None
        try:
            cursor = connection.cursor(buffered=False)
            cursor.execute(
                f"SET SESSION MAX_EXECUTION_TIME = {self.settings.db_query_timeout_ms}"
            )
            cursor.execute(sql)
            columns = [description[0] for description in cursor.description or []]
        except Exception:
            if cursor is not None:
                cursor.close()
            connection.close()
            raise

        def rows() -> Iterator[list[Any]]:
            try:
                while batch := cursor.fetchmany(batch_size):
                    for row in batch:
                        yield list(row)
            finally:
                cursor.close()
                connection.close()

        return columns, rows()


class CsvDatabase:
    """Read only local database backed by the copied CSV files."""

    def __init__(self, data_dir: Path):
        self.data_dir = data_dir

    def execute(self, sql: str) -> tuple[list[str], list[list[Any]]]:
        art_path = _quoted_path(self.data_dir / "art_data.csv")
        image_path = _quoted_path(self.data_dir / "image_data.csv")
        duckdb_sql = sqlglot.transpile(sql, read="mysql", write="duckdb")[0]
        connection = duckdb.connect(":memory:")
        try:
            connection.execute(
                f"CREATE VIEW art_data AS "
                f"SELECT * FROM read_csv_auto("
                f"'{art_path}', header=true, sample_size=-1, nullstr='\\N')"
            )
            connection.execute(
                f"CREATE VIEW artwork_images AS "
                f"SELECT row_number() OVER () AS id, artwork_id, image_id, image_url "
                f"FROM read_csv_auto("
                f"'{image_path}', header=true, sample_size=-1, nullstr='\\N')"
            )
            cursor = connection.execute(duckdb_sql)
            columns = [description[0] for description in cursor.description or []]
            return columns, [list(row) for row in cursor.fetchall()]
        finally:
            connection.close()

    def stream(
        self, sql: str, *, batch_size: int
    ) -> tuple[list[str], Iterator[list[Any]]]:
        art_path = _quoted_path(self.data_dir / "art_data.csv")
        image_path = _quoted_path(self.data_dir / "image_data.csv")
        duckdb_sql = sqlglot.transpile(sql, read="mysql", write="duckdb")[0]
        connection = duckdb.connect(":memory:")
        try:
            connection.execute(
                f"CREATE VIEW art_data AS "
                f"SELECT * FROM read_csv_auto("
                f"'{art_path}', header=true, sample_size=-1, nullstr='\\N')"
            )
            connection.execute(
                f"CREATE VIEW artwork_images AS "
                f"SELECT row_number() OVER () AS id, artwork_id, image_id, image_url "
                f"FROM read_csv_auto("
                f"'{image_path}', header=true, sample_size=-1, nullstr='\\N')"
            )
            cursor = connection.execute(duckdb_sql)
            columns = [description[0] for description in cursor.description or []]
        except Exception:
            connection.close()
            raise

        def rows() -> Iterator[list[Any]]:
            try:
                while batch := cursor.fetchmany(batch_size):
                    for row in batch:
                        yield list(row)
            finally:
                connection.close()

        return columns, rows()


def _quoted_path(path: Path) -> str:
    resolved = path.resolve()
    if not resolved.is_file():
        raise FileNotFoundError(f"Required data file was not found: {resolved.name}")
    return str(resolved).replace("'", "''")
