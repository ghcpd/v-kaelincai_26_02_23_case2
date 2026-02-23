"""Mock Engine Adapter Base."""
from __future__ import annotations

import typing as t


class EngineAdapter:
    """Base engine adapter for database operations."""
    
    def __init__(self, dialect: str = "bigquery"):
        self.dialect = dialect
        self.spark = None
        self.snowpark = None
        self.bigframe = None
    
    def fetchdf(self, query: t.Any, quote_identifiers: bool = False):
        """Fetch a DataFrame from a query.
        
        Args:
            query: SQL query string or expression
            quote_identifiers: Whether to quote identifiers
            
        Returns:
            A DataFrame (pandas by default)
        """
        # In real implementation, this would execute the query
        # For testing, we just return None or mock data
        pass
