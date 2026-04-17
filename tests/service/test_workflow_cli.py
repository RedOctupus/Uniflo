import asyncio

import pytest

from modules.orchestration.cli import run_workflow


def test_workflow_cli_help_exits_before_prompt(monkeypatch):
    monkeypatch.setattr("sys.argv", ["run_workflow.py", "--help"])

    def fail_input(prompt: str) -> str:
        raise AssertionError(f"input() should not be called for --help: {prompt}")

    monkeypatch.setattr("builtins.input", fail_input)

    with pytest.raises(SystemExit) as exc_info:
        asyncio.run(run_workflow.main())

    assert exc_info.value.code == 0
