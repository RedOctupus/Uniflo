from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from aiohttp.test_utils import TestClient, TestServer

from uniflo.api.server import create_app
from uniflo.config.schema import Config
from uniflo.dbms.jwt_utils import create_access_token
from uniflo.desktop_organize.service import DesktopOrganizeService, RestoreConflictError
from uniflo.providers.base import LLMProvider, LLMResponse


class _DesktopPlanProvider(LLMProvider):
    def __init__(self, operations: list[dict[str, str]], summary: str = "整理桌面文件") -> None:
        super().__init__()
        self._operations = operations
        self._summary = summary

    def get_default_model(self) -> str:
        return "fake-model"

    async def chat(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
        tool_choice: str | dict[str, object] | None = None,
    ) -> LLMResponse:
        return LLMResponse(
            content=json.dumps(
                {"summary": self._summary, "operations": self._operations},
                ensure_ascii=False,
            ),
            finish_reason="stop",
        )


class _RawDesktopPlanProvider(LLMProvider):
    def __init__(self, content: str) -> None:
        super().__init__()
        self._content = content

    def get_default_model(self) -> str:
        return "fake-model"

    async def chat(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
        tool_choice: str | dict[str, object] | None = None,
    ) -> LLMResponse:
        return LLMResponse(content=self._content, finish_reason="stop")


class _StreamingDesktopPlanProvider(_DesktopPlanProvider):
    """Splits planner JSON across multiple stream chunks for callback coverage."""

    async def chat_stream(
        self,
        messages: list[dict[str, object]],
        tools: list[dict[str, object]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
        tool_choice: str | dict[str, object] | None = None,
        on_content_delta=None,
        on_reasoning_delta=None,
    ) -> LLMResponse:
        full = json.dumps(
            {"summary": self._summary, "operations": self._operations},
            ensure_ascii=False,
        )
        if on_content_delta:
            step = 10
            for i in range(0, len(full), step):
                await on_content_delta(full[i : i + step])
        if on_reasoning_delta:
            await on_reasoning_delta("stub-reasoning")
        return LLMResponse(content=full, finish_reason="stop")


@pytest.mark.asyncio
async def test_desktop_organize_service_plans_applies_and_restores(tmp_path: Path):
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "notes.txt").write_text("notes", encoding="utf-8")
    (desktop / "drafts").mkdir()

    provider = _DesktopPlanProvider(
        [
            {"op": "mkdir", "path": "Documents", "reason": "创建文档目录"},
            {
                "op": "move",
                "source": "notes.txt",
                "destination": "Documents/notes.txt",
                "reason": "把零散文档收进 Documents",
            },
        ]
    )
    service = DesktopOrganizeService(
        desktop_root=desktop,
        state_root=tmp_path / "desktop-organize",
        provider_getter=lambda: provider,
        model_getter=lambda: "fake-model",
    )

    plan = await service.build_plan({"byTopic": True, "byTime": False, "autoTag": True})
    assert plan.operations[0].op == "mkdir"
    assert (desktop / "notes.txt").is_file()

    result = service.apply_plan(plan.plan_id)
    assert result["already_applied"] is False
    assert not (desktop / "notes.txt").exists()
    assert (desktop / "Documents" / "notes.txt").read_text(encoding="utf-8") == "notes"

    restored = service.restore_snapshot(result["snapshot"]["snapshot_id"])
    assert restored["snapshot"]["snapshot_id"] == result["snapshot"]["snapshot_id"]
    assert (desktop / "notes.txt").read_text(encoding="utf-8") == "notes"


@pytest.mark.asyncio
async def test_desktop_organize_falls_back_when_planner_returns_invalid_json(tmp_path: Path):
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "notes.txt").write_text("notes", encoding="utf-8")
    (desktop / "photo.png").write_bytes(b"png")

    provider = _RawDesktopPlanProvider("")
    service = DesktopOrganizeService(
        desktop_root=desktop,
        state_root=tmp_path / "desktop-organize",
        provider_getter=lambda: provider,
        model_getter=lambda: "fake-model",
    )

    plan = await service.build_plan({"byTopic": True})

    assert "invalid JSON" in plan.summary
    destinations = {
        operation.destination
        for operation in plan.operations
        if operation.op == "move"
    }
    assert "Documents/notes.txt" in destinations
    assert "Images/photo.png" in destinations
    assert (desktop / "notes.txt").is_file()


@pytest.mark.asyncio
async def test_desktop_organize_restore_detects_conflicts(tmp_path: Path):
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "todo.txt").write_text("todo", encoding="utf-8")

    provider = _DesktopPlanProvider(
        [
            {"op": "mkdir", "path": "Archive"},
            {"op": "move", "source": "todo.txt", "destination": "Archive/todo.txt"},
        ],
        summary="归档桌面文档",
    )
    service = DesktopOrganizeService(
        desktop_root=desktop,
        state_root=tmp_path / "desktop-organize",
        provider_getter=lambda: provider,
        model_getter=lambda: "fake-model",
    )

    plan = await service.build_plan({"byTopic": True})
    applied = service.apply_plan(plan.plan_id)
    (desktop / "todo.txt").write_text("user recreated", encoding="utf-8")

    with pytest.raises(RestoreConflictError) as exc_info:
        service.restore_snapshot(applied["snapshot"]["snapshot_id"])

    conflicts = exc_info.value.conflicts
    assert conflicts[0]["type"] == "source_already_exists"


@pytest.mark.asyncio
async def test_desktop_organize_delete_snapshot_keeps_applied_plan_stable(tmp_path: Path):
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "todo.txt").write_text("todo", encoding="utf-8")

    provider = _DesktopPlanProvider(
        [
            {"op": "mkdir", "path": "Archive"},
            {"op": "move", "source": "todo.txt", "destination": "Archive/todo.txt"},
        ],
        summary="归档桌面文件",
    )
    service = DesktopOrganizeService(
        desktop_root=desktop,
        state_root=tmp_path / "desktop-organize",
        provider_getter=lambda: provider,
        model_getter=lambda: "fake-model",
    )

    plan = await service.build_plan({"byTopic": True})
    applied = service.apply_plan(plan.plan_id)
    snapshot_id = applied["snapshot"]["snapshot_id"]

    deleted = service.delete_snapshot(snapshot_id)
    assert deleted["snapshot"]["snapshot_id"] == snapshot_id
    assert deleted["plan"] is not None
    assert deleted["plan"]["snapshot_id"] is None
    assert service.list_snapshots() == []

    repeated = service.apply_plan(plan.plan_id)
    assert repeated["already_applied"] is True
    assert repeated["snapshot"] is None


@pytest.mark.asyncio
async def test_desktop_organize_build_plan_streams_callbacks(tmp_path: Path) -> None:
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "notes.txt").write_text("notes", encoding="utf-8")

    provider = _StreamingDesktopPlanProvider(
        [
            {"op": "mkdir", "path": "Documents", "reason": "创建文档目录"},
            {
                "op": "move",
                "source": "notes.txt",
                "destination": "Documents/notes.txt",
                "reason": "收纳",
            },
        ],
    )
    service = DesktopOrganizeService(
        desktop_root=desktop,
        state_root=tmp_path / "desktop-organize",
        provider_getter=lambda: provider,
        model_getter=lambda: "fake-model",
    )

    deltas: list[str] = []

    async def on_d(s: str) -> None:
        deltas.append(s)

    async def on_t(s: str) -> None:
        pass

    async def on_p(s: str) -> None:
        pass

    plan = await service.build_plan(
        {"byTopic": True},
        on_llm_delta=on_d,
        on_llm_thinking=on_t,
        on_progress=on_p,
    )
    assert len(deltas) > 1
    assert "".join(deltas) == json.dumps(
        {"summary": "整理桌面文件", "operations": provider._operations},
        ensure_ascii=False,
    )
    assert plan.operations[0].op == "mkdir"


@pytest.mark.asyncio
async def test_desktop_organize_plan_stream_http(tmp_path: Path) -> None:
    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "a.txt").write_text("a", encoding="utf-8")
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    provider = _StreamingDesktopPlanProvider(
        [
            {"op": "mkdir", "path": "Docs", "reason": "d"},
            {"op": "move", "source": "a.txt", "destination": "Docs/a.txt", "reason": "m"},
        ],
        summary="流式测试计划",
    )
    app = create_app(SimpleNamespace(workspace=workspace, provider=provider, model="fake-model"))
    app["desktop_organize_service"] = DesktopOrganizeService(
        desktop_root=desktop,
        state_root=tmp_path / "desktop-organize",
        provider_getter=lambda: provider,
        model_getter=lambda: "fake-model",
    )
    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        response = await client.post(
            "/api/desktop-organize/plan?stream=1",
            json={"rules": {"byTopic": True}},
            headers={"Accept": "text/event-stream"},
        )
        assert response.status == 200
        raw = await response.read()
        text = raw.decode("utf-8")
        assert '"type": "delta"' in text
        assert '"type": "done"' in text
        assert "流式测试计划" in text
        assert "data: [DONE]" in text
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_desktop_organize_api_requires_dbms_bearer_when_enabled(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    fake_asyncpg = SimpleNamespace(
        Pool=object,
        Connection=object,
        Record=dict,
        exceptions=SimpleNamespace(UndefinedColumnError=Exception),
    )
    monkeypatch.setitem(sys.modules, "asyncpg", fake_asyncpg)

    from uniflo.dbms import audit_async as dbms_audit
    from uniflo.dbms import pool as dbms_pool

    async def _noop_init_pool(app, dsn, *, min_size=1, max_size=10):
        app["dbms_pool"] = None

    async def _noop_close_pool(app):
        app.pop("dbms_pool", None)

    monkeypatch.setattr(dbms_pool, "init_dbms_pool", _noop_init_pool)
    monkeypatch.setattr(dbms_pool, "close_dbms_pool", _noop_close_pool)
    monkeypatch.setattr(dbms_audit, "start_dbms_audit_worker", lambda app: None)
    monkeypatch.setattr(dbms_audit, "stop_dbms_audit_worker", _noop_close_pool)

    desktop = tmp_path / "Desktop"
    desktop.mkdir()
    (desktop / "report.txt").write_text("report", encoding="utf-8")
    workspace = tmp_path / "workspace"
    workspace.mkdir()

    provider = _DesktopPlanProvider(
        [
            {"op": "mkdir", "path": "Docs"},
            {"op": "move", "source": "report.txt", "destination": "Docs/report.txt"},
        ]
    )
    cfg = Config()
    cfg = cfg.model_copy(
        update={
            "dbms": cfg.dbms.model_copy(
                update={
                    "enabled": True,
                    "jwt_secret": "unit-test-secret-key-at-least-32-bytes-long!!",
                }
            )
        }
    )

    app = create_app(
        SimpleNamespace(workspace=workspace, provider=provider, model="fake-model"),
        runtime_config=cfg,
    )
    app["desktop_organize_service"] = DesktopOrganizeService(
        desktop_root=desktop,
        state_root=tmp_path / "desktop-organize",
        provider_getter=lambda: provider,
        model_getter=lambda: "fake-model",
    )

    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        response = await client.get("/api/desktop-organize/status")
        assert response.status == 401

        token = create_access_token(
            "11111111-1111-1111-1111-111111111111",
            "alice",
            "admin",
            secret=cfg.dbms.jwt_secret,
            expire_seconds=3600,
        )
        headers = {"Authorization": f"Bearer {token}"}

        response = await client.get("/api/desktop-organize/status", headers=headers)
        assert response.status == 200
        payload = await response.json()
        assert payload["available"] is True

        response = await client.post(
            "/api/desktop-organize/plan",
            json={"rules": {"byTopic": True, "byTime": False, "autoTag": True}},
            headers=headers,
        )
        assert response.status == 201
        plan = await response.json()

        response = await client.post(
            "/api/desktop-organize/apply",
            json={"plan_id": plan["plan_id"]},
            headers=headers,
        )
        assert response.status == 200
        applied = await response.json()
        snapshot_id = applied["snapshot"]["snapshot_id"]

        response = await client.get("/api/desktop-organize/snapshots", headers=headers)
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["snapshot_id"] == snapshot_id

        response = await client.post(
            f"/api/desktop-organize/snapshots/{snapshot_id}/restore",
            headers=headers,
        )
        assert response.status == 200

        response = await client.delete(
            f"/api/desktop-organize/snapshots/{snapshot_id}",
            headers=headers,
        )
        assert response.status == 200
        payload = await response.json()
        assert payload["snapshot"]["snapshot_id"] == snapshot_id
    finally:
        await client.close()
