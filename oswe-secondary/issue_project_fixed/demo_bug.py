#!/usr/bin/env python3
"""
演示 SQLMesh Issue #2443 的脚本

这个脚本展示 BigQuery 项目 ID 引号错误导致的语法错误问题。

使用方法:
    python demo_bug.py
"""

from typing import Dict


def simulate_bug_version(model_name: str) -> str:
    """
    模拟当前的 resolve_table() 行为
    直接返回内部的表映射，不进行方言转换
    """
    # 模拟内部 _model_tables 映射
    model_tables = {
        '"my-project-123"."dataset"."table"': '"my-project-123".dataset.table'
    }
    
    # 直接返回，保留双引号
    return model_tables.get(model_name, model_name)


def generate_sql(table_name: str) -> str:
    """生成 fetchdf 会执行的 SQL 查询"""
    return f"SELECT * FROM {table_name}"


def check_bigquery_syntax(sql: str) -> tuple[bool, str]:
    """
    简单检查 SQL 是否符合 BigQuery 语法
    （实际上应该真正连接 BigQuery，这里只是演示）
    """
    # 检查是否有带连字符的项目 ID 被双引号包裹
    if '"my-project-' in sql or '"project-id"' in sql:
        return False, "❌ 语法错误：BigQuery 不接受用双引号包裹项目 ID"
    
    return True, "✅ 语法正确"


def print_section(title: str):
    """打印章节标题"""
    print("\n" + "=" * 70)
    print(f"  {title}")
    print("=" * 70)


def demo_bug():
    """演示 bug 的完整流程"""
    model_name = '"my-project-123"."dataset"."table"'
    
    print("\n" + "🐛" * 35)
    print("  SQLMesh Issue #2443 Bug 演示")
    print("  BigQuery 项目 ID 引号问题")
    print("🐛" * 35)
    
    # 场景设置
    print_section("📋 场景设置")
    print(f"模型名称: {model_name}")
    print(f"执行引擎: BigQuery")
    print(f"问题原因: 项目 ID 包含连字符 (my-project-123)")
    
    # Bug 行为
    print_section("❌ 当前的错误行为")
    print("\n1️⃣ Python 模型调用 resolve_table():")
    print(f"   table = context.resolve_table('{model_name}')")
    
    bug_table_name = simulate_bug_version(model_name)
    print(f"\n2️⃣ 返回的表名:")
    print(f"   {bug_table_name}")
    print(f"   └─ 注意：使用了双引号 \" 包裹项目 ID")
    
    bug_sql = generate_sql(bug_table_name)
    print(f"\n3️⃣ 生成的 SQL 查询:")
    print(f"   {bug_sql}")
    
    is_valid, message = check_bigquery_syntax(bug_sql)
    print(f"\n4️⃣ BigQuery 验证结果:")
    print(f"   {message}")
    if not is_valid:
        print(f"\n   错误详情:")
        print(f"   google.api_core.exceptions.BadRequest: 400")
        print(f"   Syntax error: Unexpected string literal \"my-project-123\" at [1:19]")
        print(f"   reason: invalidQuery")
    
    # 影响范围
    print_section("🎯 触发条件")
    print("""
这个 bug 在以下条件同时满足时会触发:
✅ 使用 BigQuery 执行引擎
✅ 项目 ID 包含连字符（如 my-project-123）
✅ 在 Python 模型中调用 context.resolve_table()
✅ 使用 context.fetchdf() 执行查询

缺少任何一个条件，bug 不会出现。
    """)
    
    print("\n" + "=" * 70)
    print("  演示完成！")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    try:
        # 检查是否安装了 sqlglot
        import sqlglot
        
        # 运行演示
        demo_bug()
        
    except ImportError:
        print("\n⚠️ 警告: 需要安装 sqlglot 才能运行完整演示")
        print("\n安装命令:")
        print("   pip install sqlglot")
        print("\n现在只运行简化版演示...\n")
        
        # 简化版演示
        print("=" * 70)
        print("  简化版演示（不需要 sqlglot）")
        print("=" * 70)
        
        print("\n当前行为:")
        print('  表名: "my-project-123".dataset.table')
        print("  结果: ❌ BigQuery 语法错误")
        print("\n错误信息:")
        print('  Syntax error: Unexpected string literal "my-project-123"')
        
        print("\n要查看完整演示，请安装 sqlglot:")
        print("  pip install sqlglot")
        print()
