import sqlite3

from fastapi.testclient import TestClient

from modules.audit_trace.store.run_store import RunStore
from modules.business_logic.services.planner_llm import PlannerLLMClient, PlannerLLMError
from modules.orchestration.api.api import app
from modules.orchestration.run.engine import RunEngine
from shared.schemas.run import PlannerFallbackReason


def _walk_strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from _walk_strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from _walk_strings(item)


def test_event_timeline_query_redacts_paths_tokens_and_bounds_payload_strings():
    client = TestClient(app)
    sensitive_task = (
        "Investigate /Users/fanyuhang/Documents/OpenUniflo/Uniflo/.env "
        "using token sk-test-secret-token-1234567890 and summarize. "
        + "extra detail " * 80
    )
    created = client.post(
        "/api/runs",
        json={
            "task": sensitive_task,
            "session_id": "session_privacy",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]

    response = client.get(f"/api/runs/{run_id}/events")

    assert response.status_code == 200
    serialized = response.text
    assert "/Users/" not in serialized
    assert ".env" not in serialized
    assert "sk-test-secret-token" not in serialized

    for event in response.json()["events"]:
        for text in _walk_strings(event["payload"]):
            assert len(text) <= 260


def test_audit_query_returns_references_without_private_runtime_snapshots():
    client = TestClient(app)
    created = client.post(
        "/api/runs",
        json={
            "task": "Audit summary should expose references only",
            "session_id": "session_privacy_audit",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    run_id = created.json()["run"]["run_id"]

    response = client.get(f"/api/runs/{run_id}/audit")

    assert response.status_code == 200
    data = response.json()
    assert "shared_context_snapshot" not in response.text
    assert isinstance(data["checkpoints"], list)
    assert isinstance(data["artifact_refs"], list)
    assert isinstance(data["relation_refs"], list)


def test_fallback_api_surfaces_only_safe_planner_markers(monkeypatch):
    client = TestClient(app)

    def fake_generate_plan_text(self, planner_input):
        raise PlannerLLMError(
            PlannerFallbackReason.model_error,
            "Traceback: /Users/fanyuhang/.env token=sk-test-secret-token-1234567890",
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    created = client.post(
        "/api/runs",
        json={
            "task": "Audit fallback privacy boundaries",
            "session_id": "session_privacy_fallback",
            "owner_id": "default_user",
            "source": "chat",
            "target_type": "prompt",
        },
    )
    assert created.status_code == 200
    body = created.text
    assert "Traceback" not in body
    assert "sk-test-secret-token" not in body
    assert "/Users/" not in body

    data = created.json()
    assert data["plan"]["planner_mode"] == "rule_fallback"
    assert data["plan"]["planner_fallback_reason"] == "model_error"

    events = client.get(f"/api/runs/{data['run']['run_id']}/events")
    assert events.status_code == 200
    serialized_events = events.text
    assert "Traceback" not in serialized_events
    assert "sk-test-secret-token" not in serialized_events
    assert "/Users/" not in serialized_events


def test_fallback_does_not_persist_raw_model_output_or_exception_details(tmp_path, monkeypatch):
    engine = RunEngine(RunStore(db_path=tmp_path / "run_plan_privacy.db"))

    def fake_generate_plan_text(self, planner_input):
        raise PlannerLLMError(
            PlannerFallbackReason.model_error,
            'Traceback: File "/Users/fanyuhang/Documents/OpenUniflo/Uniflo/.env" token=sk-test-secret-token-1234567890',
        )

    monkeypatch.setattr(PlannerLLMClient, "generate_plan_text", fake_generate_plan_text)

    result = engine.create_run_for_task(
        "Create a backend-first fallback plan",
        session_id="session_store_privacy",
        owner_id="default_user",
        source="chat",
        target_type="prompt",
    )

    plan = result["plan"]
    assert plan.planner_mode.value == "rule_fallback"
    assert plan.planner_fallback_reason == PlannerFallbackReason.model_error

    with sqlite3.connect(tmp_path / "run_plan_privacy.db") as conn:
        rows = conn.execute("select summary, steps_json, risks_json from plans").fetchall()
        payload_rows = conn.execute("select payload_json from run_events").fetchall()

    serialized = " ".join(
        [item for row in rows for item in row if item]
        + [row[0] for row in payload_rows if row[0]]
    )
    assert "Traceback" not in serialized
    assert "sk-test-secret-token" not in serialized
    assert "/Users/" not in serialized
