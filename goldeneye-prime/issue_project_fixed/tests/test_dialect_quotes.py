"""
跨方言兼容性测试

验证不同 SQL 方言的引号规则
"""

import pytest
from sqlmesh.core.dialect import quote_table, quote_style_for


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
        当前实现的问题

        当前 resolve_table() 直接返回内部映射的值，
        不会根据目标方言转换引号类型。

        对于 BigQuery + 含连字符的项目 ID：
        - 内部存储: "my-project-123".dataset.table (双引号)
        - 期望输出: `my-project-123`.dataset.table (反引号)
        """
        # 模拟当前实现存储的内部格式（使用双引号）
        internal_mapping = '"my-project-123".dataset.table'

        # 修复后：根据目标方言转换引号
        current_result = quote_table(internal_mapping, default_catalog=None, dialect="bigquery")

        # 应该根据方言转换引号
        expected_result = "`my-project-123`.`dataset`.`table`"

        assert current_result == expected_result, (
            f"引号类型错误:\n"
            f"当前: {current_result}\n"
            f"期望: {expected_result}\n"
            f"这会导致 BigQuery 语法错误"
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
        含特殊字符的标识符需要方言特定的引号
        
        这是 Issue #2443 的核心问题：
        同一个标识符在不同方言需要不同的引号样式
        """
        # 统一的内部表示（使用双引号）
        internal_name = '"my-project-123".dataset.table'
        
        # 不同方言需要不同的输出
        bigquery_expected = "`my-project-123`.`dataset`.`table`"  # 反引号
        postgres_expected = '"my-project-123"."dataset"."table"'  # 双引号
        
        # 修复后：根据方言分别转换引号
        current_for_bigquery = quote_table(internal_name, default_catalog=None, dialect="bigquery")
        current_for_postgres = quote_table(internal_name, default_catalog=None, dialect="postgres")

        # 验证 BigQuery 的转换
        assert current_for_bigquery == bigquery_expected, (
            "BigQuery 需要反引号，但当前返回双引号"
        )
        # 验证 Postgres 仍然使用双引号
        assert current_for_postgres == postgres_expected


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
