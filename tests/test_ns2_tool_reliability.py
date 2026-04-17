import pytest

from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.python_execute import PythonExecute
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool


@pytest.mark.asyncio
async def test_python_execute_success():
    tool = PythonExecute()
    result = await tool.execute("print('hello world')")
    assert result.success is True
    assert "hello world" in result.user_visible_result


@pytest.mark.asyncio
async def test_python_execute_failure():
    tool = PythonExecute()
    result = await tool.execute("print(1/0)")
    assert result.success is False
    assert result.error_summary is not None
    assert "ZeroDivisionError" in result.error_summary
    assert "ZeroDivisionError" in result.debug_output


@pytest.mark.asyncio
async def test_command_execute_success():
    tool = CommandExecute()
    result = await tool.execute("echo 'hello shell'", allow_unsafe=True)
    assert result.success is True
    assert "hello shell" in result.user_visible_result


@pytest.mark.asyncio
async def test_command_execute_failure():
    tool = CommandExecute()
    result = await tool.execute("this_cmd_does_not_exist", allow_unsafe=True)
    assert result.success is False
    assert result.error_summary is not None
    assert (
        "not found" in result.error_summary.lower()
        or "missing" in result.error_summary.lower()
        or "failed" in result.error_summary.lower()
    )
