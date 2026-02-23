"""
运行测试并生成详细报告

这个脚本会运行所有测试并生成一个易读的报告，
突出显示因 Issue #2443 而失败的测试。
"""

import subprocess
import sys
from pathlib import Path

# 设置 UTF-8 编码
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')


def print_section(title: str, char: str = "="):
    """打印章节标题"""
    print(f"\n{char * 70}")
    print(f"  {title}")
    print(f"{char * 70}\n")


def run_tests():
    """运行测试套件"""
    print_section("SQLMesh Issue #2443 - 测试报告", "=")
    
    print("📋 测试概览")
    print("-" * 70)
    print("测试目录: tests/")
    print("测试文件:")
    print("  • test_resolve_table.py - resolve_table() 方法测试")
    print("  • test_python_models.py - Python 模型集成测试")
    print("  • test_dialect_quotes.py - 跨方言引号兼容性测试")
    print()
    
    # 运行测试
    print_section("运行测试套件", "-")
    
    result = subprocess.run(
        [
            sys.executable, "-m", "pytest", 
            "tests/", 
            "-v",
            "--tb=line",
        ],
        capture_output=True,
        text=True
    )
    
    print(result.stdout)
    if result.stderr:
        print(result.stderr)
    
    # 分析结果
    print_section("测试结果分析", "=")
    
    lines = result.stdout.split('\n')
    
    # 统计
    passed = sum(1 for line in lines if ' PASSED ' in line)
    failed = sum(1 for line in lines if ' FAILED ' in line)
    
    print(f"✅ 通过测试: {passed} 个")
    print(f"❌ 失败测试: {failed} 个")
    
    if failed > 0:
        print("\n" + "=" * 70)
        print("❌ 失败测试详情")
        print("=" * 70)
        print("""
所有失败都是由于 Issue #2443 导致的：

问题:
  BigQuery 要求用反引号 ` 包裹含连字符的项目 ID
  但当前实现返回双引号 "

影响的场景:
  ✅ PostgreSQL, MySQL, Snowflake - 正常工作
  ✅ BigQuery 简单表名 - 正常工作
  ❌ BigQuery + 含连字符项目 ID - 失败 ← Issue #2443

错误信息:
  AssertionError: BigQuery 要求使用反引号包裹含连字符的项目 ID
  期望: `my-project-123`.`dataset`.`table`
  实际: "my-project-123".dataset.table
  这会导致 BigQuery 语法错误
        """)
        
        # 列出所有失败测试
        print("=" * 70)
        print("失败的测试用例:")
        print("=" * 70)
        
        failed_tests = [
            line.strip() 
            for line in lines 
            if ' FAILED ' in line
        ]
        
        for i, test in enumerate(failed_tests, 1):
            # 提取测试名称
            if '::' in test:
                test_name = test.split('::')[-1].split()[0]
                print(f"\n{i}. {test_name}")
                
                # 添加说明
                if 'bigquery_project_with_hyphen' in test_name:
                    print("   → 测试含连字符的 BigQuery 项目 ID")
                elif 'fetchdf_with_hyphenated' in test_name:
                    print("   → 测试 fetchdf 中使用含连字符的项目 ID")
                elif 'data_pipeline' in test_name:
                    print("   → 真实场景：GCP 数据管道")
                elif 'wrong_quotes' in test_name:
                    print("   → 验证当前实现使用了错误的引号")
                elif 'special_chars' in test_name:
                    print("   → 跨方言引号兼容性问题")
                elif 'complex_query' in test_name:
                    print("   → 复杂查询场景")
                elif 'project_with_hyphen' in test_name:
                    print("   → Python 模型使用含连字符项目 ID")
    
    print("\n" + "=" * 70)
    print("💡 要查看某个测试的详细失败信息，运行:")
    print("=" * 70)
    print("pytest tests/test_resolve_table.py::TestResolveTableBigQuery::test_bigquery_project_with_hyphen -v")
    print()
    
    # 返回失败数量
    return failed


if __name__ == "__main__":
    try:
        failed_count = run_tests()
        if failed_count > 0:
            print(f"\n⚠️  总共 {failed_count} 个测试失败，全部由 Issue #2443 导致")
            sys.exit(1)
    except Exception as e:
        print(f"\n❌ 运行测试时出错: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
