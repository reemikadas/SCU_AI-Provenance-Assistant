from __future__ import annotations

import sqlglot
from sqlglot import exp

from core.domain_values import apply_availability_semantics, canonicalize_domain_values


class UnsafeQueryError(ValueError):
    """Raised when generated SQL is outside the read only policy."""


BLOCKED_FUNCTIONS = {"benchmark", "load_file", "sleep"}


def validate_and_bound_sql(
    sql: str,
    *,
    allowed_tables: set[str],
    max_rows: int,
) -> str:
    statement = _validated_select(sql, allowed_tables=allowed_tables)

    requested_limit = max_rows
    limit_clause = statement.args.get("limit")
    if limit_clause and isinstance(limit_clause.expression, exp.Literal):
        try:
            requested_limit = min(int(limit_clause.expression.this), max_rows)
        except (TypeError, ValueError):
            requested_limit = max_rows

    statement.limit(requested_limit, copy=False)
    return statement.sql(dialect="mysql")


def validate_read_only_sql(
    sql: str,
    *,
    allowed_tables: set[str],
    question: str | None = None,
) -> str:
    """Validate a generated query and return normalized SQL without adding a row cap."""
    statement = _validated_select(sql, allowed_tables=allowed_tables)
    if question:
        statement = apply_availability_semantics(statement, question)
    return statement.sql(dialect="mysql")


def paginate_sql(
    sql: str,
    *,
    allowed_tables: set[str],
    page: int,
    page_size: int,
    question: str | None = None,
) -> tuple[str, str]:
    """Return a safe base query and a bounded page query.

    One extra row is fetched so callers can determine whether another page exists.
    The extra row is never returned to the browser.
    """
    if page < 1 or page_size < 1:
        raise UnsafeQueryError("Page and page size must be positive integers.")
    base_sql = validate_read_only_sql(
        sql, allowed_tables=allowed_tables, question=question
    )
    offset = (page - 1) * page_size
    fetch_size = page_size + 1
    paged_sql = (
        f"SELECT * FROM ({base_sql}) AS paginated_results "
        f"LIMIT {fetch_size} OFFSET {offset}"
    )
    return base_sql, paged_sql


def _validated_select(sql: str, *, allowed_tables: set[str]) -> exp.Select:
    try:
        statements = sqlglot.parse(sql, read="mysql")
    except (sqlglot.errors.ParseError, sqlglot.errors.TokenError) as exc:
        raise UnsafeQueryError("The generated query was not valid MySQL.") from exc

    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise UnsafeQueryError("Only one read only SELECT statement is allowed.")

    statement = statements[0]
    referenced_tables = {table.name.lower() for table in statement.find_all(exp.Table)}
    unexpected_tables = referenced_tables - {name.lower() for name in allowed_tables}
    if unexpected_tables:
        raise UnsafeQueryError("The query referenced a table that is not allowed.")

    for function in statement.find_all(exp.Anonymous):
        if function.name.lower() in BLOCKED_FUNCTIONS:
            raise UnsafeQueryError("The query used a blocked database function.")

    if statement.find(exp.Into):
        raise UnsafeQueryError("Queries that write files or tables are not allowed.")
    return canonicalize_domain_values(statement)
