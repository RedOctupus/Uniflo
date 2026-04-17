from fastapi.testclient import TestClient

from modules.orchestration.api import api as api_module


def test_root_and_health_routes():
    with TestClient(api_module.app) as client:
        root = client.get("/")
        assert root.status_code == 200
        root_json = root.json()
        assert root_json["message"] == "OpenUniflo API service is running"
        assert "/api/chat" == root_json["endpoints"]["chat"]

        health = client.get("/health")
        assert health.status_code == 200
        assert health.json()["ok"] is True

        agent_health = client.get("/api/health")
        assert agent_health.status_code == 200
        assert "agent_initialized" in agent_health.json()

        status = client.get("/api/status")
        assert status.status_code == 200
        assert status.json()["status"] == "running"


def test_chat_route_returns_runtime_result(monkeypatch):
    async def fake_run(prompt: str, session_id=None):
        return {
            "content": f"echo:{prompt}",
            "status": "success",
            "metadata": {"agent": "UniFlo", "steps": 1},
            "session_id": session_id or "chat_test",
        }

    monkeypatch.setattr(api_module.chat_runtime, "run", fake_run)

    with TestClient(api_module.app) as client:
        response = client.post("/api/chat", json={"prompt": "hello"})
        assert response.status_code == 200
        assert response.json()["content"] == "echo:hello"
        assert response.json()["session_id"] == "chat_test"


def test_chat_route_returns_503_when_runtime_unavailable(monkeypatch):
    async def fake_run(prompt: str, session_id=None):
        raise RuntimeError("Chat agent is unavailable until optional runtime dependencies and LLM settings are configured correctly.")

    monkeypatch.setattr(api_module.chat_runtime, "run", fake_run)

    with TestClient(api_module.app) as client:
        response = client.post("/api/chat", json={"prompt": "hello"})
        assert response.status_code == 503


def test_chat_route_returns_502_when_runtime_execution_fails(monkeypatch):
    async def fake_run(prompt: str, session_id=None):
        raise ValueError("upstream connect failed")

    monkeypatch.setattr(api_module.chat_runtime, "run", fake_run)

    with TestClient(api_module.app) as client:
        response = client.post("/api/chat", json={"prompt": "hello"})
        assert response.status_code == 502
        assert "upstream connect failed" in response.json()["detail"]
