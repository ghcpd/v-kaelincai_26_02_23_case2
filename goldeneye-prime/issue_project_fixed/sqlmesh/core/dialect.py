"""SQLMesh Dialect utilities."""
from __future__ import annotations

import typing as t

from sqlglot import exp, parse_one as sqlglot_parse_one
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers


def parse_one(
    sql: str, dialect: t.Optional[str] = None, into: t.Optional[exp.IntoType] = None
) -> exp.Expression:
    """Parse a single SQL statement.
    
    Args:
        sql: SQL string to parse
        dialect: SQL dialect to use
        into: Expression type to parse into
        
    Returns:
        Parsed expression
    """
    return sqlglot_parse_one(sql, dialect=dialect, into=into)


# ---------------------------------------------------------------------------
# Identifier quoting utilities
# ---------------------------------------------------------------------------
# A tiny helper to centralize the quoting style per dialect. This avoids relying
# on sqlglot's `identify=True` rendering, which currently produces single quotes
# for BigQuery (and others) when fed a double-quoted input. BigQuery, MySQL, and
# some other engines require backticks for identifiers containing special chars
# such as hyphens. PostgreSQL/Snowflake/DuckDB/Redshift/Trino prefer double
# quotes. Anything else falls back to double quotes.
QUOTE_STYLES: dict[str, str] = {
    "bigquery": "`",
    "mysql": "`",
    # Defaults for the remainder (explicit for clarity)
    "postgres": '"',
    "snowflake": '"',
    "duckdb": '"',
    "redshift": '"',
    "trino": '"',
}


def quote_style_for(dialect: t.Optional[str]) -> str:
    """Return the quoting character for a dialect."""
    if dialect:
        dialect = dialect.lower()
    return QUOTE_STYLES.get(dialect or "", '"')


def strip_identifier_quotes(identifier: str) -> str:
    """Strip any surrounding quotes/backticks/single quotes from an identifier.

    This is intentionally conservative: it only strips a single pair of matching
    quote characters at the string boundaries.
    """
    if not identifier:
        return identifier
    if len(identifier) >= 2 and identifier[0] == identifier[-1] and identifier[0] in {"`", "'", '"'}:
        return identifier[1:-1]
    return identifier


def quote_identifier(identifier: str | exp.Identifier, dialect: t.Optional[str]) -> str:
    """Quote an identifier using the dialect-specific style, removing any existing quotes."""
    if isinstance(identifier, exp.Identifier):
        identifier = identifier.name or identifier.this or ""
    if identifier is None:
        return ""
    unquoted = strip_identifier_quotes(str(identifier))
    quote_char = quote_style_for(dialect)
    return f"{quote_char}{unquoted}{quote_char}"


def quote_table(  # pragma: no cover - exercised via tests indirectly
    table: str | exp.Table | exp.Column,
    default_catalog: t.Optional[str],
    dialect: t.Optional[str] = None,
) -> str:
    """Normalize & quote a table-like identifier for a dialect.

    This function is resilient to different input styles (quoted/unquoted) and
    re-emits identifiers using the correct dialect-specific quoting style.
    """
    if isinstance(table, exp.Column):
        table = exp.table_(
            table.this, db=table.args.get("table"), catalog=table.args.get("db")
        )
    else:
        table = exp.to_table(table, dialect=dialect)

    # Add default catalog if not present
    if default_catalog and not table.catalog:
        table.set("catalog", default_catalog)

    # Normalize identifiers according to dialect (case handling, etc.)
    table = normalize_identifiers(table, dialect=dialect)

    # Compose quoted parts. `table.catalog`, `table.db`, and `table.name` are
    # already dequoted by sqlglot; we re-quote them using our target dialect
    # styles (e.g., BigQuery -> backtick) instead of relying on identify=True.
    parts = [p for p in (table.catalog, table.db, table.name) if p]
    quoted_parts = [quote_identifier(part, dialect) for part in parts]
    return ".".join(quoted_parts)


def normalize_model_name(
    table: str | exp.Table | exp.Column,
    default_catalog: t.Optional[str],
    dialect: t.Optional[str] = None,
) -> str:
    """Normalize a model/table name to its fully qualified form.

    This wraps :func:`quote_table` for backward compatibility.
    """
    return quote_table(table, default_catalog=default_catalog, dialect=dialect)
