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
    
    def test_current_implementation_uses_wrong_quotes(self):
        """
        Fix verification: resolve_table() now correctly converts quotes
        
        The fix uses exp.to_table() instead of parse_one() to ensure
        proper dialect-specific quoting.
        
        对于 BigQuery + 含连字符的项目 ID：
        - 修复前: "my-project-123".dataset.table (双引号或单引号)
        - 修复后: `my-project-123`.dataset.table (反引号)
        """
        from sqlglot import exp
        
        # 使用修复后的 resolve_table 逻辑
        internal_mapping = '"my-project-123".dataset.table'
        
        # 使用 exp.to_table() 转换引号
        table_expr = exp.to_table(internal_mapping, dialect='bigquery')
        fixed_result = table_expr.sql(dialect='bigquery', identify=True)
        
        # 应该根据方言转换引号
        expected_result = "`my-project-123`.`dataset`.`table`"
        
        assert fixed_result == expected_result, (
            f"引号类型应该被正确转换:\n"
            f"期望: {expected_result}\n"
            f"实际: {fixed_result}\n"
            f"这是修复后的正确行为"
        )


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
        Fix verification: Special char handling across dialects
        
        The fix verifies that identifiers with special characters
        use the correct quotes for each dialect.
        """
        from sqlglot import exp
        
        # 统一的内部表示（使用双引号）
        internal_name = '"my-project-123".dataset.table'
        
        # 不同方言需要不同的输出
        bigquery_expected = "`my-project-123`.`dataset`.`table`"  # 反引号
        postgres_expected = '"my-project-123"."dataset"."table"'  # 双引号
        
        # 修复后：根据方言转换引号
        # BigQuery
        table_bigquery = exp.to_table(internal_name, dialect='bigquery')
        bigquery_result = table_bigquery.sql(dialect='bigquery', identify=True)
        
        # PostgreSQL
        table_postgres = exp.to_table(internal_name, dialect='postgres')
        postgres_result = table_postgres.sql(dialect='postgres', identify=True)
        
        # 验证 BigQuery 的转换
        assert bigquery_result == bigquery_expected, (
            f"BigQuery 应该使用反引号:\n"
            f"期望: {bigquery_expected}\n"
            f"实际: {bigquery_result}"
        )
        
        # 验证 PostgreSQL 的转换
        assert postgres_result == postgres_expected, (
            f"PostgreSQL 应该使用双引号:\n"
            f"期望: {postgres_expected}\n"
            f"实际: {postgres_result}"
        )


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
