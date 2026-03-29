from modules.audit_trace.store import WorkflowStore
from modules.orchestration.workflow.models import (
    WorkflowRunResult,
    WorkflowState,
    WorkflowStepStatus,
    WorkflowTrace,
)


def test_workflow_store_persists_task_and_trace(tmp_path):
    store = WorkflowStore(tmp_path / "audit-trace.db")
    task_id = store.submit_task("测试任务")
    claimed = store.claim_next_task()

    assert claimed is not None
    assert claimed.task_id == task_id

    result = WorkflowRunResult(
        workflow_id="wf_test",
        task_id=task_id,
        state=WorkflowState(
            request_context={"request": "测试任务"},
            final_result={"ok": True},
        ),
        traces=[
            WorkflowTrace(
                task_id=task_id,
                workflow_id="wf_test",
                step_id="step_1",
                tool_or_skill_id="demo_tool",
                input_summary="in",
                output_summary="out",
                status=WorkflowStepStatus.COMPLETED,
                started_at="2026-03-26T00:00:00Z",
                finished_at="2026-03-26T00:00:01Z",
                artifact_path="",
            )
        ],
    )

    store.complete_task(task_id, result)
    loaded = store.get_task(task_id)
    traces = store.list_traces(task_id)

    assert loaded.status.value == "completed"
    assert loaded.workflow_id == "wf_test"
    assert loaded.result_json["workflow_id"] == "wf_test"
    assert loaded.result_json["state"]["final_result"]["ok"] is True
    assert len(traces) == 1
    assert traces[0]["step_id"] == "step_1"


def test_workflow_store_persists_chat_session_and_messages(tmp_path):
    store = WorkflowStore(tmp_path / "audit-trace.db")
    session_id = store.create_chat_session()
    store.append_chat_message(session_id, role="user", content="你好")
    store.append_chat_message(
        session_id,
        role="assistant",
        content="你好，我可以帮你查询天气。",
        metadata={"steps": 1},
    )
    store.update_chat_session(session_id, status="active", metadata={"agent": "UniFlo"})

    messages = store.get_chat_messages(session_id)

    assert len(messages) == 2
    assert messages[0]["role"] == "user"
    assert messages[0]["content"] == "你好"
    assert messages[1]["role"] == "assistant"
    assert messages[1]["metadata"]["steps"] == 1
