"""
pytest 配置文件
"""

import sys
from pathlib import Path

# 添加项目根目录到 Python 路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


def pytest_configure(config):
    """Pytest 配置"""
    config.addinivalue_line(
        "markers", "xfail: 预期失败的测试（Issue #2443）"
    )
