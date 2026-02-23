"""
Python 模型集成测试

测试 Python 模型中使用 resolve_table() 和 fetchdf() 的场景
"""

import pytest
import sys
import os

# 添加项目根目录到 Python 路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import Mock, MagicMock
from sqlmesh.core.context import ExecutionContext
from sqlmesh.core.engine_adapter.base import EngineAdapter
from sqlmesh.core.dialect import normalize_model_name


class MockExecutionContext(ExecutionContext):
    """使用真实的 ExecutionContext 来测试 fixed resolve_table"""
    
    def __init__(self, dialect: str = "duckdb"):
        engine_adapter = EngineAdapter(dialect=dialect)
        super().__init__(
            engine_adapter=engine_adapter,
            snapshots={},
            default_dialect=dialect,
            default_catalog=None,
        )
    
    def add_model(self, model_name: str, physical_table: str):
        """添加模型映射"""
        # 确保 cache 已初始化
        if self._model_tables_cache is None:
            self._model_tables_cache = {}
        # 标准化模型名以匹配 resolve_table 的查找逻辑
        normalized_name = normalize_model_name(
            model_name, self.default_catalog, self.default_dialect
        )
        # 访问底层的 cache 而不是 property
        self._model_tables_cache[normalized_name] = physical_table
    
    def fetchdf(self, sql: str):
        """模拟执行 SQL 查询"""
        # 检查 SQL 中是否有 BigQuery 不接受的双引号项目 ID
        if self.default_dialect == "bigquery":
            # 检查是否有带双引号的项目 ID 模式
            if ('"' in sql and '-' in sql and 
                ('"my-prod-project"' in sql or 
                 '"my-project-123"' in sql or 
                 '"prod-analytics-2024"' in sql or
                 '"data-warehouse-prod"' in sql or
                 '"company-analytics-prod"' in sql)):
                # 模拟 BigQuery 错误
                raise Exception(
                    'google.api_core.exceptions.BadRequest: 400 '
                    'Syntax error: Unexpected string literal at [1:XX]'
                )
        
        # 模拟返回数据
        return Mock(data=[{"col": "value"}])


class TestPythonModelDuckDB:
    """DuckDB 引擎的 Python 模型测试"""
    
    def test_simple_model_reference(self):
        """DuckDB: 引用简单的上游模型"""
        context = MockExecutionContext(dialect="duckdb")
        context.add_model("upstream_model", "schema.upstream_model")
        
        # 模拟 Python 模型中的代码
        table = context.resolve_table("upstream_model")
        result = context.fetchdf(f"SELECT * FROM {table}")
        
        assert result is not None


class TestPythonModelPostgreSQL:
    """PostgreSQL 引擎的 Python 模型测试"""
    
    def test_model_with_schema(self):
        """PostgreSQL: 引用带 schema 的上游模型"""
        context = MockExecutionContext(dialect="postgres")
        context.add_model("public.users", "public.users")
        
        table = context.resolve_table("public.users")
        result = context.fetchdf(f"SELECT * FROM {table}")
        
        assert result is not None


class TestPythonModelBigQuery:
    """BigQuery 引擎的 Python 模型测试"""
    
    def test_simple_dataset_table(self):
        """BigQuery: 引用简单的数据集.表"""
        context = MockExecutionContext(dialect="bigquery")
        context.add_model("analytics.users", "analytics.users")
        
        table = context.resolve_table("analytics.users")
        result = context.fetchdf(f"SELECT * FROM {table}")
        
        assert result is not None
    
    def test_project_without_special_chars(self):
        """BigQuery: 项目 ID 不含特殊字符"""
        context = MockExecutionContext(dialect="bigquery")
        context.add_model("myproject.dataset.table", "myproject.dataset.table")
        
        table = context.resolve_table("myproject.dataset.table")
        result = context.fetchdf(f"SELECT * FROM {table}")
        
        assert result is not None
    
    def test_project_with_hyphen_fails(self):
        """
        BigQuery: 项目 ID 含连字符
        
        这是实际使用场景：
        1. Python 模型调用 resolve_table() 获取表名
        2. 使用返回的表名构造 SQL
        3. 调用 fetchdf() 执行 SQL
        4. BigQuery 拒绝双引号语法，返回错误
        """
        context = MockExecutionContext(dialect="bigquery")
        context.add_model("my-prod-project.analytics.users", '"my-prod-project".analytics.users')
        
        # 步骤 1: 获取表名
        table = context.resolve_table("my-prod-project.analytics.users")
        
        # 步骤 2: 构造 SQL
        sql = f"SELECT user_id, name FROM {table}"
        
        # 步骤 3: 执行查询 - 这里会失败
        # 预期: 不应该抛出异常
        # 实际: 会抛出 BigQuery 语法错误
        result = context.fetchdf(sql)
        assert result is not None
    
    def test_complex_query_with_hyphenated_project(self):
        """
        BigQuery: 复杂查询中使用含连字符的项目 ID
        
        模拟真实的数据转换场景
        """
        context = MockExecutionContext(dialect="bigquery")
        context.add_model("data-warehouse-prod.raw.events", '"data-warehouse-prod".raw.events')
        context.add_model("data-warehouse-prod.staging.users", '"data-warehouse-prod".staging.users')
        
        # Python 模型中的复杂逻辑
        events_table = context.resolve_table("data-warehouse-prod.raw.events")
        users_table = context.resolve_table("data-warehouse-prod.staging.users")
        
        sql = f"""
        SELECT 
            e.event_id,
            e.user_id,
            u.user_name,
            e.event_time
        FROM {events_table} e
        JOIN {users_table} u ON e.user_id = u.user_id
        WHERE e.event_time >= CURRENT_DATE() - 7
        """
        
        # 这会失败，因为 SQL 中包含双引号的项目 ID
        result = context.fetchdf(sql)
        assert result is not None


class TestPythonModelRealWorldScenarios:
    """真实场景测试"""
    
    def test_data_pipeline_with_gcp_project(self):
        """
        真实场景: GCP 数据管道
        
        公司使用的 GCP 项目 ID 通常包含连字符，例如:
        - company-analytics-prod
        - data-warehouse-2024
        - ml-models-staging
        """
        context = MockExecutionContext(dialect="bigquery")
        context.add_model("company-analytics-prod.dw.fact_sales", '"company-analytics-prod".dw.fact_sales')
        context.add_model("company-analytics-prod.dw.dim_products", '"company-analytics-prod".dw.dim_products')
        
        # 典型的 Python 模型：计算销售指标
        sales_table = context.resolve_table("company-analytics-prod.dw.fact_sales")
        products_table = context.resolve_table("company-analytics-prod.dw.dim_products")
        
        sql = f"""
        SELECT 
            p.product_category,
            SUM(s.sales_amount) as total_sales,
            COUNT(DISTINCT s.order_id) as order_count
        FROM {sales_table} s
        JOIN {products_table} p ON s.product_id = p.product_id
        GROUP BY p.product_category
        """
        
        # 这个查询会失败，影响生产环境的数据管道
        result = context.fetchdf(sql)
        assert result is not None


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
