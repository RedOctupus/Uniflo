import asyncio
from unittest.mock import MagicMock, patch

import pytest

from modules.orchestration.agents.manus import Manus
from modules.orchestration.runtime.tools import LarkCliTool, XhsMediaCrawlerTool


def test_tool_registration():
    manus = Manus()
    names = [t.name for t in manus.available_tools.tools]
    assert "xhs_mediacrawler" in names
    assert "lark_cli" in names


@pytest.mark.asyncio
async def test_lark_cli_tool_missing_binary():
    tool = LarkCliTool()
    # Mock shutil.which to return None and missing node modules
    with patch("shutil.which", return_value=None), patch(
        "os.path.isfile", return_value=False
    ), patch("os.access", return_value=False):
        result = await tool.execute("auth status")
        assert result.error is not None
        assert "lark-cli is not available" in result.error


@pytest.mark.asyncio
async def test_xhs_mediacrawler_tool_missing_dir():
    tool = XhsMediaCrawlerTool()
    with patch("pathlib.Path.exists", return_value=False):
        result = await tool.execute(mode="search", keywords="test")
        assert result.error is not None
        assert "MediaCrawler directory not found" in result.error


@pytest.mark.asyncio
async def test_xhs_mediacrawler_tool_missing_uv():
    tool = XhsMediaCrawlerTool()
    with patch("pathlib.Path.exists", return_value=True), patch(
        "shutil.which", return_value=None
    ):
        result = await tool.execute(mode="search", keywords="test")
        assert result.error is not None
        assert "`uv` not found in PATH" in result.error
