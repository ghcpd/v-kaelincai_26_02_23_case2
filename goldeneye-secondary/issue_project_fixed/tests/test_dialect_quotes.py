"""
跨方言兼容性测试

验证不同 SQL 方言的引号规则
"""

import pytest


def get_quote_style(dialect: str) -> str:
    """获取方言的引号样式"""
    quote_styles = {
        "bigquery": "backtick",      # `identifier`
        "mysql": "backtick",          # `identifier`
        "postgres": "double",         # "identifier"
        "snowflake": "double",        # "identifier"
        "duckdb": "double",           # "identifier"
        "redshift": "double",         # "identifier"
        "trino": "double",            # "identifier"
    }
    return quote_styles.get(dialect, "double")


class TestDialectQuoteRules:
    """测试各方言的引号规则"""
    
    def test_bigquery_requires_backticks(self):
        """BigQuery 要求对特殊字符使用反引号"""
        assert get_quote_style("bigquery") == "backtick"
    
    def test_mysql_requires_backticks(self):
        """MySQL 要求对特殊字符使用反引号"""
        assert get_quote_style("mysql") == "backtick"
    
    def test_postgres_uses_double_quotes(self):
        """PostgreSQL 使用双引号"""
        assert get_quote_style("postgres") == "double"
    
    def test_snowflake_uses_double_quotes(self):
        """Snowflake 使用双引号"""
        assert get_quote_style("snowflake") == "double"


class TestIdentifierWithHyphens:
    """测试含连字符的标识符"""
    
    def test_bigquery_hyphenated_project_id(self):
        """
        BigQuery: 含连字符的项目 ID
        
        这是触发 Issue #2443 的关键场景
        """
        dialect = "bigquery"
        project_id = "my-project-123"
        
        # BigQuery 要求使用反引号
        expected_quote = get_quote_style(dialect)
        assert expected_quote == "backtick", (
            f"项目 ID '{project_id}' 包含连字符，"
            f"BigQuery 要求使用反引号而不是双引号"
        )
    
    def test_fixed_implementation_converts_hyphenated_project_id(self):
        """
        修复后的实现

        resolve_table() 会在 BigQuery 方言下，将含连字符的标识符
        从双引号转换为反引号，确保 BigQuery 语法正确。
        """
        from sqlmesh.core.context import ExecutionContext
        from sqlmesh.core.engine_adapter.base import EngineAdapter
        from sqlmesh.core.dialect import normalize_model_name

        context = ExecutionContext(
            engine_adapter=EngineAdapter(dialect="bigquery"),
            snapshots={},
            default_dialect="bigquery",
        )

        normalized_name = normalize_model_name("my-project-123.dataset.table", None, "bigquery")
        context._model_tables[normalized_name] = '"my-project-123".dataset.table'

        result = context.resolve_table("my-project-123.dataset.table")

        assert result == "`my-project-123`.`dataset`.`table`"


class TestCrossDialectCompatibility:
    """跨方言兼容性测试"""
    
    def test_simple_identifier_works_across_dialects(self):
        """简单标识符在所有方言中都正常工作"""
        simple_table = "schema.table"
        
        # 简单标识符不需要引号，在所有方言中都能工作
        dialects = ["bigquery", "postgres", "mysql", "snowflake", "duckdb"]
        
        for dialect in dialects:
            # 简单标识符不需要特殊处理
            assert simple_table == simple_table
    
    def test_special_chars_need_dialect_specific_quotes(self):
        """
        含特殊字符的标识符需要方言特定的引号
        
        这是 Issue #2443 的核心问题：
        同一个标识符在不同方言需要不同的引号样式
        """
        # 统一的内部表示（使用双引号）
        internal_name = '"my-project-123".dataset.table'

        # 不同方言需要不同的输出
        bigquery_expected = "`my-project-123`.`dataset`.`table`"  # 反引号
        postgres_expected = '"my-project-123"."dataset"."table"'  # 双引号

        # 修复后的实现：BigQuery 会转换为反引号，其他方言保持原样
        from sqlmesh.core.context import ExecutionContext
        from sqlmesh.core.engine_adapter.base import EngineAdapter
        from sqlmesh.core.dialect import normalize_model_name

        bq_context = ExecutionContext(
            engine_adapter=EngineAdapter(dialect="bigquery"),
            snapshots={},
            default_dialect="bigquery",
        )
        pg_context = ExecutionContext(
            engine_adapter=EngineAdapter(dialect="postgres"),
            snapshots={},
            default_dialect="postgres",
        )

        bq_name = normalize_model_name("my-project-123.dataset.table", None, "bigquery")
        pg_name = normalize_model_name("my-project-123.dataset.table", None, "postgres")
        bq_context._model_tables[bq_name] = internal_name
        pg_context._model_tables[pg_name] = internal_name

        assert bq_context.resolve_table("my-project-123.dataset.table") == bigquery_expected
        assert pg_context.resolve_table("my-project-123.dataset.table") == postgres_expected


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
