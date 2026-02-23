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



# helper copied from context; keep in sync with that implementation
import re

def _quote_for_bigquery(sql: str) -> str:
    """Convert quoted identifiers to backticks for BigQuery."""
    return re.sub(r"([\'\"])([^\'\".]+?)\1", r"`\2`", sql)


def normalize_model_name(
    table: str | exp.Table | exp.Column,
    default_catalog: t.Optional[str],
    dialect: t.Optional[str] = None,
) -> str:
    """Normalize a model/table name to its fully qualified form.
    
    Args:
        table: Table name or expression
        default_catalog: Default catalog to use if not specified
        dialect: SQL dialect for normalization
        
    Returns:
        Normalized table name as a string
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
    
    # Normalize identifiers according to dialect
    table = normalize_identifiers(table, dialect=dialect)
    
    # Return the table name with quotes
    name = exp.table_name(table, identify=True)

    if dialect == "bigquery":
        name = _quote_for_bigquery(name)

    return name
