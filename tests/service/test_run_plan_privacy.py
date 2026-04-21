from fastapi.testclient import TestClient

from modules.orchestration.api.api import app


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
