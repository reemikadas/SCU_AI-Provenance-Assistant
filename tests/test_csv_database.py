from pathlib import Path

from core.database import CsvDatabase


def test_local_csv_data_can_power_the_application_without_mysql():
    database = CsvDatabase(Path(__file__).parents[1] / "data")

    columns, rows = database.execute("SELECT COUNT(*) AS artwork_count FROM art_data LIMIT 1")

    assert columns == ["artwork_count"]
    assert rows[0][0] > 40_000


def test_csv_null_markers_do_not_break_numeric_year_filters():
    database = CsvDatabase(Path(__file__).parents[1] / "data")

    columns, rows = database.execute(
        "SELECT artwork_id, title FROM art_data "
        "WHERE restituted = 'Yes' AND restitution_year = 1946 LIMIT 101"
    )

    assert columns == ["artwork_id", "title"]
    assert len(rows) == 101


def test_csv_results_can_be_consumed_as_a_batch_backed_stream():
    database = CsvDatabase(Path(__file__).parents[1] / "data")

    columns, rows = database.stream(
        "SELECT artwork_id, title FROM art_data LIMIT 3", batch_size=2
    )

    streamed_rows = list(rows)
    assert columns == ["artwork_id", "title"]
    assert len(streamed_rows) == 3
