"""
SQLMesh Context 测试套件 - 使用真实 SQLMesh 代码

这个测试套件用于验证 SQLMesh Context 的 resolve_table() 方法在不同场景下的行为。
测试使用真实的 sqlmesh.core.context 模块来演示 Issue #2443 的 bug。
"""

import pytest
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sqlmesh.core.context import ExecutionContext, SQLMeshError
from sqlmesh.core.engine_adapter.base import EngineAdapter
from sqlmesh.core.dialect import normalize_model_name


class MockContext(ExecutionContext):
    """使用真实 SQLMesh ExecutionContext 来演示 bug"""
    
    def __init__(self, dialect: str = "duckdb", default_catalog=None):
        engine_adapter = EngineAdapter(dialect=dialect)
        super().__init__(
            engine_adapter=engine_adapter,
            snapshots={},
            default_dialect=dialect,
            default_catalog=default_catalog,
        )
    
    def add_model(self, model_name: str, physical_table: str):
        """添加模型到上下文"""
        normalized = normalize_model_name(
            model_name, self.default_catalog, self.default_dialect
        )
        self._model_tables[normalized] = physical_table


class TestResolveTableBasic:
    """基础测试：不涉及特殊字符的情况"""
    
    def test_simple_table_name(self):
        """测试简单的表名（无特殊字符）"""
        context = MockContext(dialect="duckdb")
        context.add_model("my_schema.my_table", "my_schema.my_table")
        
        result = context.resolve_table("my_schema.my_table")
        # DuckDB 使用双引号
        assert '"my_schema"."my_table"' in result or 'my_schema.my_table' in result
    
    def test_table_with_catalog(self):
        """测试带 catalog 的表名（无特殊字符）"""
        context = MockContext(dialect="postgres")
        context.add_model("catalog.schema.table", "catalog.schema.table")
        
        result = context.resolve_table("catalog.schema.table")
        # Postgres 使用双引号
        assert '"catalog"."schema"."table"' in result or 'catalog.schema.table' in result
    
    def test_nonexistent_table(self):
        """测试不存在的表名应该抛出异常"""
        context = MockContext(dialect="duckdb")
        
        with pytest.raises(SQLMeshError):
            context.resolve_table("nonexistent.table")


class TestResolveTablePostgreSQL:
    """PostgreSQL 方言测试"""
    
    def test_postgres_simple_table(self):
        """PostgreSQL: 简单表名"""
        context = MockContext(dialect="postgres")
        context.add_model("public.users", "public.users")
        
        result = context.resolve_table("public.users")
        # PostgreSQL 使用双引号
        assert '"public"."users"' in result or 'public.users' in result
    
    def test_postgres_quoted_identifiers(self):
        """PostgreSQL: 带引号的标识符"""
        context = MockContext(dialect="postgres")
        context.add_model('"MySchema"."MyTable"', '"MySchema"."MyTable"')
        
        result = context.resolve_table('"MySchema"."MyTable"')
        # PostgreSQL 使用双引号
        assert '"MySchema"."MyTable"' in result


class TestResolveTableBigQuery:
    """BigQuery 方言测试"""
    
    def test_bigquery_simple_table(self):
        """BigQuery: 简单的表名（无特殊字符）"""
        context = MockContext(dialect="bigquery")
        context.add_model("dataset.table", "dataset.table")
        
        result = context.resolve_table("dataset.table")
        # BigQuery 可以接受简单标识符
        assert 'dataset' in result and 'table' in result
    
    def test_bigquery_project_without_hyphen(self):
        """BigQuery: 不含连字符的项目 ID"""
        context = MockContext(dialect="bigquery")
        context.add_model("myproject.dataset.table", "myproject.dataset.table")
        
        result = context.resolve_table("myproject.dataset.table")
        # 不含连字符的项目 ID 可以使用任何引号
        assert 'myproject' in result and 'dataset' in result and 'table' in result
    
    def test_bigquery_project_with_hyphen(self):
        """
        BigQuery: 含连字符的项目 ID - 演示 BUG
        
        这个测试会失败，因为当前实现返回双引号，
        但 BigQuery 要求使用反引号。
        """
        context = MockContext(dialect="bigquery")
        # _model_tables 存储双引号格式（默认标准化格式）
        normalized_name = normalize_model_name(
            "my-project-123.dataset.table",
            None,
            "bigquery"
        )
        # 存储双引号格式 - 这是 SQLMesh 的默认行为
        context._model_tables[normalized_name] = '"my-project-123"."dataset"."table"'
        
        result = context.resolve_table("my-project-123.dataset.table")
        
        # BUG: 期望反引号，但实际返回双引号
        # 期望: `my-project-123`.`dataset`.`table`
        # 实际: "my-project-123"."dataset"."table"
        assert '`my-project-123`' in result, (
            f"BigQuery 要求使用反引号包裹含连字符的项目 ID\n"
            f"期望包含: `my-project-123`\n"
            f"实际得到: {result}\n"
            f"双引号会导致 BigQuery 语法错误: "
            f'Unexpected string literal "my-project-123"'
        )
    
    def test_bigquery_fetchdf_with_hyphenated_project(self):
        """
        BigQuery: 在 fetchdf 中使用含连字符的项目 ID - 演示实际使用场景
        
        模拟实际使用场景：Python 模型调用 resolve_table 后使用 fetchdf
        """
        context = MockContext(dialect="bigquery")
        # _model_tables 存储双引号格式
        normalized_name = normalize_model_name(
            "prod-analytics-2024.warehouse.sales",
            None,
            "bigquery"
        )
        # 存储双引号格式（默认）
        context._model_tables[normalized_name] = '"prod-analytics-2024"."warehouse"."sales"'
        
        # 模拟 Python 模型中的调用
        table = context.resolve_table("prod-analytics-2024.warehouse.sales")
        sql = f"SELECT * FROM {table}"
        
        # BUG: 检查生成的 SQL - 会包含双引号而不是反引号
        assert '`prod-analytics-2024`' in sql, (
            f"生成的 SQL 包含错误的引号类型:\n{sql}\n"
            f"BigQuery 会报错: Syntax error: Unexpected string literal"
        )


class TestResolveTableMySQL:
    """MySQL 方言测试"""
    
    def test_mysql_simple_table(self):
        """MySQL: 简单表名"""
        context = MockContext(dialect="mysql")
        context.add_model("mydb.users", "mydb.users")
        
        result = context.resolve_table("mydb.users")
        assert 'mydb' in result and 'users' in result
    
    def test_mysql_with_special_chars(self):
        """MySQL: 含特殊字符的标识符"""
        context = MockContext(dialect="mysql")
        # MySQL 使用反引号，测试应该通过
        normalized_name = normalize_model_name(
            "my-database.my-table",
            None,
            "mysql"
        )
        context._model_tables[normalized_name] = "`my-database`.`my-table`"
        
        result = context.resolve_table("my-database.my-table")
        # MySQL 使用反引号处理特殊字符，这个应该正常
        assert '`my-database`' in result and '`my-table`' in result


class TestResolveTableSnowflake:
    """Snowflake 方言测试"""
    
    def test_snowflake_simple_table(self):
        """Snowflake: 简单表名"""
        context = MockContext(dialect="snowflake")
        context.add_model("DATABASE.SCHEMA.TABLE", "DATABASE.SCHEMA.TABLE")
        
        result = context.resolve_table("DATABASE.SCHEMA.TABLE")
        assert 'DATABASE' in result and 'SCHEMA' in result and 'TABLE' in result
    
    def test_snowflake_quoted_identifiers(self):
        """Snowflake: 带引号的标识符（大小写敏感）"""
        context = MockContext(dialect="snowflake")
        context.add_model('"MyDatabase"."MySchema"."MyTable"', '"MyDatabase"."MySchema"."MyTable"')
        
        result = context.resolve_table('"MyDatabase"."MySchema"."MyTable"')
        # Snowflake 使用双引号处理大小写敏感的标识符
        assert '"MyDatabase"' in result and '"MySchema"' in result and '"MyTable"' in result


if __name__ == "__main__":
    # 运行测试
    pytest.main([__file__, "-v", "--tb=short"])
