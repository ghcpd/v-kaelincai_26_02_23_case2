"""SQLMesh Context - Contains the resolve_table method with the bug."""
from __future__ import annotations

import typing as t
import abc
import logging

from sqlglot import exp, parse_one
from sqlglot.optimizer.normalize_identifiers import normalize_identifiers

if t.TYPE_CHECKING:
    from sqlmesh.core.engine_adapter.base import EngineAdapter

logger = logging.getLogger(__name__)


class SQLMeshError(Exception):
    """Base exception for SQLMesh errors."""
    pass


def normalize_model_name(
    table: str | exp.Table,
    default_catalog: t.Optional[str],
    dialect: t.Optional[str] = None,
) -> str:
    """Normalize a model name to its fully qualified form."""
    if isinstance(table, str):
        table = exp.to_table(table, dialect=dialect)
    
    # Add default catalog if not present
    if default_catalog and not table.catalog:
        table.set("catalog", default_catalog)
    
    # Normalize identifiers according to dialect
    table = normalize_identifiers(table, dialect=dialect)
    
    # Return the table name with quotes
    return exp.table_name(table, identify=True)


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

        # BUG IS HERE: When identify=True, sqlglot uses the dialect's default quotes
        # For BigQuery, this means double quotes (")
        # But BigQuery requires backticks (`) for identifiers with special chars like hyphens
        #
        # IMPORTANT: parse_one needs the dialect parameter to correctly parse the stored table name
        #
        # For most dialects we can rely on sqlglot to re-generate a properly
        # quoted identifier by parsing the stored value and re-serializing it
        # with `identify=True`.
        #
        # BigQuery is the exception: sqlglot's BigQuery generator currently
        # uses single quotes for identifiers (and the dialect's default
        # quote character is `"`), which not only looks wrong but also
        # breaks when identifiers contain hyphens.  To work around this we
        # bypass sqlglot entirely for BigQuery and manually transform the
        # stored name into a backtick-quoted form.  This keeps the fix
        # localized and avoids relying on unexpected behavior from the
        # parser.
        if self.default_dialect == "bigquery":
            # Start with the raw stored table string. It may already include
            # double quotes, single quotes, or no quotes at all.  We convert
            # any of those variants into backticks, which is the only
            # quoting style BigQuery accepts for identifiers with special
            # characters.
            table_sql = self._model_tables[model_name]
            # Replace both types of quotes just in case; unquoted names are
            # unaffected.
            table_sql = table_sql.replace('"', "`").replace("'", "`")
            return table_sql

        # Non-BigQuery dialects can use sqlglot normally
        table_sql = parse_one(
            self._model_tables[model_name], dialect=self.default_dialect
        ).sql(dialect=self.default_dialect, identify=True)
        return table_sql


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
