"""SQLMesh Context - Contains the resolve_table method with the bug."""
from __future__ import annotations

import typing as t
import abc
import logging

from sqlglot import exp, parse_one
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers
from sqlmesh.core import dialect as dialect_utils

if t.TYPE_CHECKING:
    from sqlmesh.core.engine_adapter.base import EngineAdapter

logger = logging.getLogger(__name__)


class SQLMeshError(Exception):
    """Base exception for SQLMesh errors."""
    pass


# Re-export for backward compatibility (tests import this symbol directly)
def normalize_model_name(
    table: str | exp.Table,
    default_catalog: t.Optional[str],
    dialect: t.Optional[str] = None,
) -> str:
    """Normalize a model name to its fully qualified form.

    Uses the shared dialect utilities to ensure that identifiers are re-quoted
    using the dialect-specific quoting style (e.g., backticks for BigQuery).
    """
    return dialect_utils.normalize_model_name(table, default_catalog, dialect)


class BaseContext(abc.ABC):
    """The base context which defines methods to execute a model."""

    @property
    @abc.abstractmethod
    def default_dialect(self) -> t.Optional[str]:
        """Returns the default dialect."""

    @property
    @abc.abstractmethod
    def _model_tables(self) -> t.Dict[str, str]:
        """Returns a mapping of model names to tables."""

    @property
    @abc.abstractmethod
    def engine_adapter(self) -> EngineAdapter:
        """Returns an engine adapter."""

    @property
    def default_catalog(self) -> t.Optional[str]:
        """Returns the default catalog."""
        raise NotImplementedError

    def resolve_table(self, model_name: str) -> str:
        """Gets the physical table name for a given model.

        Args:
            model_name: The model name.

        Returns:
            The physical table name.

        THIS IS WHERE THE BUG EXISTS:
        The method uses parse_one().sql(dialect=..., identify=True)
        which generates double quotes for BigQuery.
        
        However, BigQuery project IDs containing hyphens MUST use backticks.
        Using double quotes causes SQL syntax errors in BigQuery.
        """
        model_name = normalize_model_name(
            model_name, self.default_catalog, self.default_dialect
        )

        if model_name not in self._model_tables:
            model_name_list = "\n".join(list(self._model_tables))
            logger.debug(
                f"'{model_name}' not found in model to table mapping. "
                f"Available model names: \n{model_name_list}"
            )
            raise SQLMeshError(
                f"Unable to find a table mapping for model '{model_name}'. "
                f"Has it been spelled correctly?"
            )

        # BUGFIX: Re-quote the stored table using dialect-specific quote style.
        # We rely on the shared dialect utils instead of `identify=True`, which
        # produced single quotes for BigQuery in the failing tests. This ensures
        # project IDs with hyphens get backticks, while Postgres/Snowflake still
        # use double quotes.
        raw_physical_table = self._model_tables[model_name]
        return dialect_utils.quote_table(
            raw_physical_table,
            default_catalog=self.default_catalog,
            dialect=self.default_dialect,
        )


class ExecutionContext(BaseContext):
    """Execution context for running models and Python code."""

    def __init__(
        self,
        *,
        engine_adapter: EngineAdapter,
        snapshots: t.Dict[str, t.Any],
        default_dialect: t.Optional[str] = None,
        default_catalog: t.Optional[str] = None,
    ):
        self._engine_adapter = engine_adapter
        self._snapshots = snapshots
        self._default_dialect = default_dialect
        self._default_catalog = default_catalog
        self._model_tables_cache: t.Optional[t.Dict[str, str]] = None

    @property
    def default_dialect(self) -> t.Optional[str]:
        return self._default_dialect

    @property
    def default_catalog(self) -> t.Optional[str]:
        return self._default_catalog

    @property
    def engine_adapter(self) -> EngineAdapter:
        """Returns an engine adapter."""
        return self._engine_adapter

    @property
    def _model_tables(self) -> t.Dict[str, str]:
        """Returns a mapping of model names to tables."""
        if self._model_tables_cache is None:
            self._model_tables_cache = {}
            # In a real implementation, this would be populated from snapshots
            # For demonstration, we'll populate it in tests
        return self._model_tables_cache

    def fetchdf(
        self, query: t.Union[exp.Expression, str], quote_identifiers: bool = False
    ):
        """Fetches a dataframe given a sql string or sqlglot expression.

        Args:
            query: SQL string or sqlglot expression.
            quote_identifiers: Whether to quote all identifiers in the query.

        Returns:
            A Pandas dataframe.
        """
        return self.engine_adapter.fetchdf(query, quote_identifiers=quote_identifiers)
