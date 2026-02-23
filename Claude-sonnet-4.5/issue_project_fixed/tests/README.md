# SQLMesh Issue #2443 - 测试套件

这个目录包含用于演示 Issue #2443 的测试用例。

## 测试文件

### 1. `test_resolve_table.py`
**基础 resolve_table() 方法测试**

测试不同方言下 `resolve_table()` 的行为：
- ✅ 简单表名（通过）
- ✅ PostgreSQL 带引号标识符（通过）
- ✅ BigQuery 简单表名（通过）
- ❌ **BigQuery 含连字符的项目 ID（失败）** ← Issue #2443

### 2. `test_python_models.py`
**Python 模型集成测试**

测试 Python 模型中使用 `resolve_table()` 和 `fetchdf()` 的真实场景：
- ✅ DuckDB 和 PostgreSQL 场景（通过）
- ❌ **BigQuery 含连字符项目 ID 场景（失败）** ← Issue #2443
- ❌ **真实 GCP 数据管道场景（失败）** ← Issue #2443

### 3. `test_dialect_quotes.py`
**跨方言引号兼容性测试**

测试不同 SQL 方言的引号规则：
- ✅ 引号规则验证（通过）
- ❌ **当前实现使用错误引号（失败）** ← Issue #2443
- ❌ **跨方言兼容性（失败）** ← Issue #2443

## 运行测试

### 运行所有测试
```bash
pytest tests/ -v
```

### 运行特定测试文件
```bash
pytest tests/test_resolve_table.py -v
pytest tests/test_python_models.py -v
pytest tests/test_dialect_quotes.py -v
```

### 只显示失败的测试
```bash
pytest tests/ -v --tb=short
```

### 显示详细错误信息
```bash
pytest tests/ -v --tb=long
```

## 预期结果

运行测试后，你会看到：

✅ **通过的测试** (约 10-12 个):
- 不涉及特殊字符的基础场景
- PostgreSQL, MySQL, Snowflake 等使用双引号的方言
- 简单的 BigQuery 表名（无连字符）

❌ **失败的测试** (约 5-7 个):
- 所有涉及 BigQuery + 含连字符项目 ID 的场景
- 这些测试标记为 `@pytest.mark.xfail`，表明是已知问题

## 失败原因

所有失败的测试都指向同一个问题（Issue #2443）：

**问题**: 当前的 `resolve_table()` 实现直接返回内部表映射的值，不会根据目标方言转换引号类型。

**影响**: 
- BigQuery 项目 ID 如 `my-project-123` 返回双引号：`"my-project-123".dataset.table`
- 但 BigQuery 要求反引号：`` `my-project-123`.dataset.table ``
- 导致 BigQuery 拒绝执行，返回语法错误

**错误信息**:
```
google.api_core.exceptions.BadRequest: 400 
Syntax error: Unexpected string literal "my-project-123" at [1:XX]
```

## 相关链接

- Issue: https://github.com/TobikoData/sqlmesh/issues/2443
- 仓库: https://github.com/TobikoData/sqlmesh
