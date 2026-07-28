from __future__ import annotations

import re

import sqlglot
from sqlglot import exp


COLLECTION_ALIASES = {
    "david weill": "David-Weill",
}

PARTIAL_MATCH_COLUMNS = {
    "archival_sources",
    "artist",
    "aussee_no",
    "collection",
    "description",
    "framed",
    "image_url",
    "intake_date",
    "intake_place",
    "inventory_no",
    "linz_no",
    "literature",
    "measurements",
    "medium",
    "munich_no",
    "owner",
    "provenance_and_comments",
    "repatriation_date",
    "restitution_date",
    "shipment_no",
    "signed",
    "title",
    "transfer_date",
    "transfer_place",
}

NON_TEXT_COLUMNS = {
    "artwork_id",
    "id",
    "image_id",
    "intake_month",
    "intake_year",
    "repatriated_to_belgium",
    "repatriated_to_france",
    "repatriated_to_holland",
    "repatriation_month",
    "repatriation_year",
    "restituted",
    "restitution_month",
    "restitution_year",
    "slated_for_destruction",
    "transfer_month",
    "transfer_year",
}

ALL_COLUMNS = PARTIAL_MATCH_COLUMNS | NON_TEXT_COLUMNS

FIELD_ALIASES = {
    "artists": "artist",
    "artist": "artist",
    "titles": "title",
    "title": "title",
    "media": "medium",
    "medium": "medium",
    "provenance comments": "provenance_and_comments",
    "provenance": "provenance_and_comments",
    "comments": "provenance_and_comments",
    "image urls": "image_url",
    "image url": "image_url",
}

for _column in ALL_COLUMNS:
    _label = _column.replace("_", " ")
    FIELD_ALIASES.setdefault(_label, _column)
    FIELD_ALIASES.setdefault(f"{_label}s", _column)


def canonicalize_domain_values(statement: exp.Select) -> exp.Select:
    """Canonicalize known values and enforce partial matching for string columns."""
    for predicate in list(statement.find_all(exp.Like)):
        canonical = _canonical_collection_value(predicate.this, predicate.expression)
        if canonical:
            predicate.set("expression", exp.Literal.string(f"%{canonical}%"))
        elif _is_partial_match_column(predicate.this) and _is_string(predicate.expression):
            predicate.set(
                "expression",
                exp.Literal.string(_with_wildcards(predicate.expression.this)),
            )

    for predicate in list(statement.find_all(exp.EQ)):
        canonical = _canonical_collection_value(predicate.this, predicate.expression)
        if canonical:
            predicate.replace(
                exp.Like(
                    this=predicate.this.copy(),
                    expression=exp.Literal.string(f"%{canonical}%"),
                )
            )
        elif _is_partial_match_column(predicate.this) and _is_string(predicate.expression):
            predicate.replace(
                exp.Like(
                    this=predicate.this.copy(),
                    expression=exp.Literal.string(
                        _with_wildcards(predicate.expression.this)
                    ),
                )
            )
    return statement


def apply_availability_semantics(statement: exp.Select, question: str) -> exp.Select:
    """Translate known or unknown field language into explicit missing-value filters."""
    mode = _availability_mode(question)
    if not mode:
        return statement

    column_name = _question_column(question) or _single_grouped_column(statement)
    if not column_name:
        return statement

    if mode == "known":
        condition_sql = f"{column_name} IS NOT NULL"
        if column_name in PARTIAL_MATCH_COLUMNS:
            condition_sql += f" AND TRIM({column_name}) <> ''"
    else:
        condition_sql = f"{column_name} IS NULL"
        if column_name in PARTIAL_MATCH_COLUMNS:
            condition_sql += f" OR TRIM({column_name}) = ''"

    condition = sqlglot.parse_one(condition_sql, read="mysql", into=exp.Condition)
    statement.where(condition, copy=False)
    return statement


def _availability_mode(question: str) -> str | None:
    normalized = question.casefold()
    if re.search(r"\bunknown\b", normalized):
        return "unknown"
    if re.search(r"\bknown\b", normalized):
        return "known"
    return None


def _question_column(question: str) -> str | None:
    normalized = re.sub(r"[^a-z0-9]+", " ", question.casefold()).strip()
    for alias in sorted(FIELD_ALIASES, key=len, reverse=True):
        if re.search(rf"\b{re.escape(alias)}\b", normalized):
            return FIELD_ALIASES[alias]
    return None


def _single_grouped_column(statement: exp.Select) -> str | None:
    group = statement.args.get("group")
    if not group:
        return None
    columns = {
        column.name.lower()
        for expression in group.expressions
        for column in expression.find_all(exp.Column)
        if column.name.lower() in ALL_COLUMNS
    }
    return next(iter(columns)) if len(columns) == 1 else None


def _is_partial_match_column(expression: exp.Expression) -> bool:
    return (
        isinstance(expression, exp.Column)
        and expression.name.lower() in PARTIAL_MATCH_COLUMNS
    )


def _is_string(expression: exp.Expression) -> bool:
    return isinstance(expression, exp.Literal) and expression.is_string


def _with_wildcards(value: str) -> str:
    return f"%{value.strip('%')}%"


def _canonical_collection_value(
    column_expression: exp.Expression,
    value_expression: exp.Expression,
) -> str | None:
    if not isinstance(column_expression, exp.Column) or column_expression.name.lower() != "collection":
        return None
    if not isinstance(value_expression, exp.Literal) or not value_expression.is_string:
        return None

    candidate = value_expression.this.strip("% ").casefold().replace("-", " ")
    candidate = re.sub(r"\s+", " ", candidate)
    candidate = re.sub(r"\s+collection$", "", candidate)
    return COLLECTION_ALIASES.get(candidate)
