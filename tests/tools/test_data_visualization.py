import pytest

from modules.orchestration.chart_visualization.data_visualization import DataVisualization


class _FakeProcess:
    def __init__(self, *, returncode: int, stdout: str, stderr: str = ""):
        self.returncode = returncode
        self._stdout = stdout.encode("utf-8")
        self._stderr = stderr.encode("utf-8")

    async def communicate(self, _input):
        return self._stdout, self._stderr


@pytest.mark.asyncio
async def test_invoke_vmind_accepts_valid_json_object(monkeypatch):
    async def fake_create_subprocess_exec(*args, **kwargs):
        return _FakeProcess(
            returncode=0,
            stdout='{"chart_path":"workspace/visualization/chart.html","insight_path":null}',
        )

    monkeypatch.setattr(
        "modules.orchestration.chart_visualization.data_visualization.asyncio.create_subprocess_exec",
        fake_create_subprocess_exec,
    )

    tool = DataVisualization()
    result = await tool.invoke_vmind(
        file_name="chart",
        output_type="html",
        task_type="visualization",
        dict_data=[],
        chart_description="Show dining options",
    )

    assert result["chart_path"] == "workspace/visualization/chart.html"
    assert "error" not in result


@pytest.mark.asyncio
async def test_invoke_vmind_returns_stable_error_for_invalid_json(monkeypatch):
    async def fake_create_subprocess_exec(*args, **kwargs):
        return _FakeProcess(returncode=0, stdout="not-json")

    monkeypatch.setattr(
        "modules.orchestration.chart_visualization.data_visualization.asyncio.create_subprocess_exec",
        fake_create_subprocess_exec,
    )

    tool = DataVisualization()
    result = await tool.invoke_vmind(
        file_name="chart",
        output_type="html",
        task_type="visualization",
        dict_data=[],
        chart_description="Show dining options",
    )

    assert result == {"error": "Subprocess Error: invalid vmind JSON output (invalid_json)"}


@pytest.mark.asyncio
async def test_invoke_vmind_rejects_non_object_json_root(monkeypatch):
    async def fake_create_subprocess_exec(*args, **kwargs):
        return _FakeProcess(returncode=0, stdout='["chart_path"]')

    monkeypatch.setattr(
        "modules.orchestration.chart_visualization.data_visualization.asyncio.create_subprocess_exec",
        fake_create_subprocess_exec,
    )

    tool = DataVisualization()
    result = await tool.invoke_vmind(
        file_name="chart",
        output_type="html",
        task_type="visualization",
        dict_data=[],
        chart_description="Show dining options",
    )

    assert result == {"error": "Subprocess Error: invalid vmind JSON output (invalid_json)"}
