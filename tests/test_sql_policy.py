import pytest

from core.domain_values import ALL_COLUMNS, PARTIAL_MATCH_COLUMNS
from core.sql_policy import (
    UnsafeQueryError,
    paginate_sql,
    validate_and_bound_sql,
    validate_read_only_sql,
)


def test_existing_large_limit_is_reduced_to_the_configured_maximum():
    sql = validate_and_bound_sql(
        "SELECT title FROM art_data LIMIT 99999;",
        allowed_tables={"art_data", "artwork_images"},
        max_rows=100,
    )

    assert sql == "SELECT title FROM art_data LIMIT 100"


def test_existing_smaller_limit_is_preserved():
    sql = validate_and_bound_sql(
        "SELECT title FROM art_data LIMIT 10;",
        allowed_tables={"art_data", "artwork_images"},
        max_rows=100,
    )

    assert sql == "SELECT title FROM art_data LIMIT 10"


def test_pagination_adds_a_bounded_page_and_offset_to_validated_sql():
    base_sql, page_sql = paginate_sql(
        "SELECT title FROM art_data",
        allowed_tables={"art_data", "artwork_images"},
        page=3,
        page_size=100,
    )

    assert base_sql == "SELECT title FROM art_data"
    assert page_sql.endswith("LIMIT 101 OFFSET 200")


def test_pagination_revalidates_client_supplied_sql():
    with pytest.raises(UnsafeQueryError):
        paginate_sql(
            "SELECT * FROM mysql.user",
            allowed_tables={"art_data", "artwork_images"},
            page=2,
            page_size=100,
        )


def test_collection_equality_alias_becomes_canonical_partial_match():
    sql = validate_read_only_sql(
        "SELECT DISTINCT artist FROM art_data WHERE collection = 'David Weill'",
        allowed_tables={"art_data", "artwork_images"},
    )

    assert sql == (
        "SELECT DISTINCT artist FROM art_data "
        "WHERE collection LIKE '%David-Weill%'"
    )


@pytest.mark.parametrize(
    "column",
    sorted(PARTIAL_MATCH_COLUMNS),
)
def test_text_and_varchar_equalities_become_partial_matches(column):
    table = "artwork_images" if column == "image_url" else "art_data"
    value = "Félicien Rops" if column == "artist" else "search value"

    sql = validate_read_only_sql(
        f"SELECT * FROM {table} WHERE {column} = '{value}'",
        allowed_tables={"art_data", "artwork_images"},
    )

    assert f"{column} LIKE '%{value}%'" in sql


@pytest.mark.parametrize(
    "predicate",
    [
        "restituted = 'Yes'",
        "restitution_year = 1946",
        "artwork_id = 42",
    ],
)
def test_enum_and_numeric_equalities_remain_exact(predicate):
    sql = validate_read_only_sql(
        f"SELECT title FROM art_data WHERE {predicate}",
        allowed_tables={"art_data", "artwork_images"},
    )

    assert predicate in sql


def test_known_grouped_text_field_excludes_null_and_blank_values():
    base_sql, _ = paginate_sql(
        "SELECT artist, COUNT(*) AS artwork_count FROM art_data "
        "GROUP BY artist ORDER BY artwork_count DESC LIMIT 5",
        allowed_tables={"art_data", "artwork_images"},
        page=1,
        page_size=100,
        question="Tell me the top 5 known artists",
    )

    assert "NOT artist IS NULL" in base_sql
    assert "TRIM(artist) <> ''" in base_sql


def test_unknown_text_field_includes_null_and_blank_values():
    base_sql, _ = paginate_sql(
        "SELECT COUNT(*) FROM art_data",
        allowed_tables={"art_data", "artwork_images"},
        page=1,
        page_size=100,
        question="How many artworks have unknown titles?",
    )

    assert "title IS NULL" in base_sql
    assert "TRIM(title) = ''" in base_sql


def test_known_numeric_field_uses_null_check_without_trimming():
    base_sql, _ = paginate_sql(
        "SELECT COUNT(*) FROM art_data",
        allowed_tables={"art_data", "artwork_images"},
        page=1,
        page_size=100,
        question="How many records have known restitution years?",
    )

    assert "NOT restitution_year IS NULL" in base_sql
    assert "TRIM(restitution_year)" not in base_sql


@pytest.mark.parametrize("column", sorted(ALL_COLUMNS))
@pytest.mark.parametrize("mode", ["known", "unknown"])
def test_availability_semantics_cover_every_declared_field(column, mode):
    label = column.replace("_", " ")
    table = (
        "artwork_images"
        if column in {"id", "image_id", "image_url"}
        else "art_data"
    )
    base_sql, _ = paginate_sql(
        f"SELECT COUNT(*) FROM {table}",
        allowed_tables={"art_data", "artwork_images"},
        page=1,
        page_size=100,
        question=f"How many records have {mode} {label}s?",
    )

    assert column in base_sql
    assert "IS NULL" in base_sql
    if column in PARTIAL_MATCH_COLUMNS:
        assert f"TRIM({column})" in base_sql
    else:
        assert f"TRIM({column})" not in base_sql


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM art_data;",
        "SELECT SLEEP(10) FROM art_data;",
        "SELECT * FROM mysql.user;",
        "SELECT title FROM art_data; SELECT owner FROM art_data;",
    ],
)
def test_unsafe_or_out_of_scope_queries_are_rejected(sql):
    with pytest.raises(UnsafeQueryError):
        validate_and_bound_sql(
            sql,
            allowed_tables={"art_data", "artwork_images"},
            max_rows=100,
        )
