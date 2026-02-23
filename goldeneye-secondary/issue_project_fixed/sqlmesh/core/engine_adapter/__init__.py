"""Mock Engine Adapter for testing."""
from __future__ import annotations

import typing as t


class EngineAdapter:
    """Mock engine adapter."""
    
    def __init__(self, dialect: str = "bigquery"):
        self.dialect = dialect
    
    def fetchdf(self, query: t.Any, quote_identifiers: bool = False):
        """Mock fetchdf method."""
        # In real implementation, this would execute the query and return a DataFrame
        pass
