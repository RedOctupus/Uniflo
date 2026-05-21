from __future__ import annotations

import asyncio
import json

import pytest

from uniflo.providers.base import LLMResponse
from uniflo.workflows.service import WorkflowService


def plan(status: str = "draft") -> dict:
    return {
        "id": "wf_demo",
        "title": "Demo workflow",
        "goal": "Show serial workflow execution.",
        "scenario": "general",
        "status": status,
        "steps": [
            {
                "id": "collect",
                "kind": "agent",
                "name": "Collect facts",
                "input": "Collect A.",
                "expected_output": "A facts.",
                "output_key": "facts",
            },
            {
                "id": "write",
                "kind": "reflection",
                "name": "Write summary",
                "input": "Use facts.",
                "expected_output": "Summary.",
                "depends_on": ["collect"],
                "output_key": "summary",
            },
        ],
    }


class FakeLoop:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def process_direct(self, content, **kwargs):
        self.prompts.append(content)
        if "Collect facts" in content:
            return "facts output"
        return "summary output"


class FailingLoop:
    async def process_direct(self, content, **kwargs):
        raise RuntimeError("tool failed")


class SlowProgressLoop:
    async def process_direct(self, content, **kwargs):
        on_progress = kwargs.get("on_progress")
        for i in range(4):
            await asyncio.sleep(0.05)
            if on_progress:
                await on_progress(f"tick {i}")
        return "slow progress output"


class QuietLoop:
    async def process_direct(self, content, **kwargs):
        await asyncio.sleep(0.15)
        return "too late"


def test_unconfirmed_workflow_plan_cannot_create_run(tmp_path):
    service = WorkflowService.for_runtime_workspace(tmp_path)
    service.save_plan(plan(status="draft"))

    with pytest.raises(ValueError, match="confirmed"):
        service.create_run(plan_id="wf_demo")


def test_serial_workflow_run_passes_outputs_to_next_step(tmp_path):
    service = WorkflowService.for_runtime_workspace(tmp_path)
    service.save_plan(plan(status="confirmed"))
    run = service.create_run(plan_id="wf_demo", workspace_id="ws_1")
    loop = FakeLoop()

    first = asyncio.run(service.run_step(run_id=run.id, step_id="collect", agent_loop=loop))
    assert first.step_runs[0].status == "completed"
    assert first.outputs["facts"] == "facts output"

    second = asyncio.run(service.run_step(run_id=run.id, step_id="write", agent_loop=loop))
    assert second.status == "completed"
    assert second.step_runs[1].status == "completed"
    assert second.outputs["summary"] == "summary output"
    assert "facts output" in loop.prompts[-1]


def test_workflow_step_timeout_resets_on_progress(tmp_path):
    service = WorkflowService.for_runtime_workspace(tmp_path)
    service.save_plan(plan(status="confirmed"))
    run = service.create_run(plan_id="wf_demo", workspace_id="ws_1")

    first = asyncio.run(
        service.run_step(
            run_id=run.id,
            step_id="collect",
            agent_loop=SlowProgressLoop(),
            timeout_s=0.08,
        )
    )

    assert first.step_runs[0].status == "completed"
    assert first.outputs["facts"] == "slow progress output"


def test_workflow_step_idle_timeout_without_progress(tmp_path):
    service = WorkflowService.for_runtime_workspace(tmp_path)
    service.save_plan(plan(status="confirmed"))
    run = service.create_run(plan_id="wf_demo", workspace_id="ws_1")

    first = asyncio.run(
        service.run_step(
            run_id=run.id,
            step_id="collect",
            agent_loop=QuietLoop(),
            timeout_s=0.05,
        )
    )

    assert first.step_runs[0].status == "failed"
    assert first.step_runs[0].error == "Idle timeout after 0.05s without progress"


def test_workflow_plan_preserves_canvas_layout(tmp_path):
    service = WorkflowService.for_runtime_workspace(tmp_path)
    raw = plan(status="draft")
    raw["canvas"] = {
        "nodes": [
            {"id": "collect", "x": 80, "y": 120, "width": 220, "height": 132},
            {"id": "write", "x": 360, "y": 120, "width": 220, "height": 132},
        ],
        "edges": [{"id": "collect-write", "from": "collect", "to": "write"}],
    }

    saved = service.save_plan(raw)
    reloaded = service.plan_store.get("wf_demo")

    assert saved.canvas["nodes"][0]["x"] == 80
    assert reloaded is not None
    assert reloaded.canvas["edges"][0]["to"] == "write"


def test_downstream_step_blocks_after_failed_dependency(tmp_path):
    service = WorkflowService.for_runtime_workspace(tmp_path)
    service.save_plan(plan(status="confirmed"))
    run = service.create_run(plan_id="wf_demo")

    failed = asyncio.run(service.run_step(run_id=run.id, step_id="collect", agent_loop=FailingLoop()))
    assert failed.step_runs[0].status == "failed"

    blocked = asyncio.run(service.run_step(run_id=run.id, step_id="write", agent_loop=FakeLoop()))
    assert blocked.step_runs[1].status == "blocked"
    assert "collect" in (blocked.step_runs[1].error or "")


def test_human_step_waits_for_user_input(tmp_path):
    service = WorkflowService.for_runtime_workspace(tmp_path)
    raw = plan(status="confirmed")
    raw["steps"][0]["kind"] = "human"
    service.save_plan(raw)
    run = service.create_run(plan_id="wf_demo")

    waiting = asyncio.run(service.run_step(run_id=run.id, step_id="collect", agent_loop=FakeLoop()))
    assert waiting.step_runs[0].status == "waiting_user"
    assert waiting.status == "blocked"

    resumed = asyncio.run(
        service.run_step(
            run_id=run.id,
            step_id="collect",
            agent_loop=FakeLoop(),
            user_input="Human-provided facts.",
        )
    )
    assert resumed.step_runs[0].status == "completed"
    assert resumed.outputs["facts"] == "Human-provided facts."


def test_agent_lab_generation_adds_teaching_notes_and_reflection(tmp_path):
    class FakeProvider:
        async def chat_with_retry(self, **kwargs):
            content = json.dumps(
                {
                    "id": "wf_lab",
                    "title": "Agent Lab",
                    "goal": "Teach agent planning.",
                    "scenario": "education.agent_lab",
                    "steps": [
                        {
                            "id": "plan",
                            "kind": "agent",
                            "name": "Plan",
                            "input": "Task",
                            "expected_output": "Plan.",
                        }
                    ],
                }
            )
            return LLMResponse(content=content)

    service = WorkflowService.for_runtime_workspace(tmp_path)
    generated = asyncio.run(
        service.generate_plan(
            provider=FakeProvider(),
            title="Agent Lab",
            goal="Teach agent planning.",
            user_input="Show students how an agent plans.",
            scenario="education.agent_lab",
        )
    )

    assert generated.scenario == "education.agent_lab"
    assert all(step.teaching_note for step in generated.steps)
    assert generated.steps[-1].kind == "reflection"
