import sys

import pytest


def test_tool_import():
    try:
        from modules.orchestration.runtime.tools import LarkCliTool, XhsMediaCrawlerTool

        assert XhsMediaCrawlerTool is not None
        assert LarkCliTool is not None
    except ImportError as e:
        pytest.fail(f"Failed to import tools: {e}")
