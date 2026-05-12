from __future__ import annotations

import asyncio
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from aiohttp import FormData
from aiohttp.test_utils import TestClient, TestServer

from uniflo.agent.runner import AgentRunner, AgentRunSpec
from uniflo.agent.tools.registry import ToolRegistry
from uniflo.agent.tools.filesystem import ReadFileTool, WriteFileTool
from uniflo.agent.tools.shell import ExecTool
from uniflo.api.server import create_app
from uniflo.config.paths import get_library_dir
from uniflo.config.schema import Config
from uniflo.dbms.jwt_utils import create_access_token
from uniflo.library.service import LibraryService
from uniflo.library.tools import LibraryAttachTool, LibraryIndexTool, LibrarySearchTool
from uniflo.providers.base import LLMProvider, LLMResponse, ToolCallRequest


class _MediaCaptureProvider(LLMProvider):
    supported_media_mimes = ("image/*",)

    def __init__(self, file_id: str) -> None:
        super().__init__()
        self.file_id = file_id
        self.calls: list[list[dict[str, Any]]] = []

    def get_default_model(self) -> str:
        return "fake-model"

    async def chat(
        self,
        messages: list[dict[str, Any]],
        tools: list[dict[str, Any]] | None = None,
        model: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.7,
        reasoning_effort: str | None = None,
        tool_choice: str | dict[str, Any] | None = None,
    ) -> LLMResponse:
        self.calls.append(messages)
        if len(self.calls) == 1:
            return LLMResponse(
                content="",
                tool_calls=[
                    ToolCallRequest(
                        id="call_attach",
                        name="library_attach",
                        arguments={"file_id": self.file_id},
                    )
                ],
                finish_reason="tool_calls",
            )
        return LLMResponse(content="saw media", finish_reason="stop")


def test_library_service_indexes_archives_deletes_and_purges(tmp_path: Path):
    service = LibraryService(tmp_path / "library", retention_days=0)

    record = service.ingest_bytes(
        filename="notes.md",
        data=b"# Notes\n\nImportant library fact.",
        tags=["research", "notes"],
        category="docs",
        source="unit-test",
        notes="seed file",
    )

    assert record.file_id.startswith("file_")
    assert record.status == "active"
    assert service.resolve_library_path(record.path).is_file()
    assert service.resolve_library_path(record.extracted_text_path).is_file()
    assert service.search(query="Important library fact")[0]["file_id"] == record.file_id

    archived = service.archive(record.file_id)
    assert archived.status == "archived"
    assert service.list_records() == []
    assert service.list_records(include_archived=True)[0].file_id == record.file_id
    assert service.unarchive(record.file_id).status == "active"

    deleted = service.soft_delete(record.file_id)
    assert deleted.status == "deleted"
    assert deleted.path.startswith("trash/")
    assert service.list_records(include_deleted=True)[0].file_id == record.file_id

    purged = service.purge_deleted(now=datetime.now(timezone.utc) + timedelta(seconds=1))
    assert purged == [record.file_id]
    assert service.list_records(include_deleted=True) == []

    event_types = [event["type"] for event in service.read_changelog(limit=0)]
    assert event_types[:5] == ["purged", "deleted", "unarchived", "archived", "created"]


def test_library_service_reconcile_marks_missing_files_deleted_and_reports_orphans(tmp_path: Path):
    service = LibraryService(tmp_path / "library")
    missing = service.ingest_bytes(filename="missing.txt", data=b"missing source file")
    reindexed = service.ingest_bytes(filename="reindex.txt", data=b"reindex me")

    missing_path = service.resolve_library_path(missing.path)
    assert missing_path is not None
    missing_path.unlink()

    extracted_path = service.resolve_library_path(reindexed.extracted_text_path)
    assert extracted_path is not None
    extracted_path.unlink()

    orphan_path = service.files_dir / "orphan_asset" / "orphan.txt"
    orphan_path.parent.mkdir(parents=True, exist_ok=True)
    orphan_path.write_text("orphan", encoding="utf-8")

    result = service.reconcile()

    assert missing.file_id in result["deleted"]
    assert reindexed.file_id in result["reindexed"]
    assert "files/orphan_asset/orphan.txt" in result["orphaned_files"]
    assert service.get(missing.file_id).status == "deleted"
    assert service.resolve_library_path(service.get(reindexed.file_id).extracted_text_path).is_file()


def test_library_service_snapshot_restores_full_library_state(tmp_path: Path):
    service = LibraryService(tmp_path / "library")
    first = service.ingest_bytes(filename="first.txt", data=b"first version")
    second = service.ingest_bytes(filename="second.txt", data=b"second version")
    service.archive(second.file_id)

    snapshot = service.create_snapshot()
    assert snapshot.snapshot_id.startswith("library_snapshot_")

    service.soft_delete(first.file_id)
    service.replace_file(second.file_id, filename="second-v2.txt", data=b"changed")

    restored = service.restore_snapshot(snapshot.snapshot_id)
    assert restored.snapshot_id == snapshot.snapshot_id
    assert service.get(first.file_id).status == "active"
    assert service.get(second.file_id).status == "archived"
    assert service.get(second.file_id).filename == "second.txt"
    assert service.get_content(first.file_id) == "first version"

    deleted = service.delete_snapshot(snapshot.snapshot_id)
    assert deleted.snapshot_id == snapshot.snapshot_id
    assert service.list_snapshots() == []

    event_types = [event["type"] for event in service.read_changelog(limit=0)]
    assert event_types[0] == "snapshot_deleted"
    assert "snapshot_restored" in event_types
    assert "snapshot_created" in event_types


def test_library_agent_tools_hide_archived_by_default_and_attach_images(tmp_path: Path):
    service = LibraryService(tmp_path / "library")
    active = service.ingest_bytes(filename="active.txt", data=b"active search text")
    archived = service.ingest_bytes(filename="closed.txt", data=b"closed search text")
    service.archive(archived.file_id)

    index_payload = json.loads(asyncio.run(LibraryIndexTool(service).execute()))
    assert [item["file_id"] for item in index_payload["data"]] == [active.file_id]

    archived_payload = json.loads(
        asyncio.run(LibrarySearchTool(service).execute(query="closed", include_archived=True))
    )
    assert archived_payload["data"][0]["file_id"] == archived.file_id

    png = service.ingest_bytes(filename="diagram.png", data=b"\x89PNG\r\n\x1a\nfake")
    attached = asyncio.run(
        LibraryAttachTool(service, supported_media_mimes=("image/*",)).execute(png.file_id)
    )
    assert isinstance(attached, list)
    assert attached[0]["type"] == "image_url"
    assert attached[0]["_meta"]["strict_media"] is True

    unsupported = asyncio.run(
        LibraryAttachTool(service, supported_media_mimes=()).execute(png.file_id)
    )
    assert unsupported.startswith("Error: Current provider does not declare media support")


@pytest.mark.asyncio
async def test_library_attach_media_is_injected_into_next_model_request(tmp_path: Path):
    service = LibraryService(tmp_path / "library")
    record = service.ingest_bytes(filename="diagram.png", data=b"\x89PNG\r\n\x1a\nfake")
    provider = _MediaCaptureProvider(record.file_id)
    tools = ToolRegistry()
    tools.register(LibraryAttachTool(service, provider_getter=lambda: provider))

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    result = await AgentRunner(provider).run(
        AgentRunSpec(
            initial_messages=[
                {"role": "system", "content": "You are testing media attachment routing."},
                {"role": "user", "content": "Attach the library diagram."},
            ],
            tools=tools,
            model="fake-model",
            max_iterations=3,
            max_tool_result_chars=50_000,
            workspace=workspace,
            session_key="asset-media-test",
        )
    )

    assert result.final_content == "saw media"
    assert len(provider.calls) == 2
    second_request = provider.calls[1]
    injected_user_messages = [
        message
        for message in second_request
        if message.get("role") == "user" and isinstance(message.get("content"), list)
    ]
    assert injected_user_messages
    media_blocks = [
        block
        for message in injected_user_messages
        for block in message["content"]
        if isinstance(block, dict) and block.get("type") == "image_url"
    ]
    assert media_blocks
    assert media_blocks[0]["_meta"]["strict_media"] is True
    assert media_blocks[0]["_meta"]["file_id"] == record.file_id


def test_library_path_is_read_only_to_write_and_exec_tools(tmp_path: Path):
    service = LibraryService(tmp_path / "library")
    record = service.ingest_bytes(filename="readonly.txt", data=b"read only")
    library_file = service.resolve_library_path(record.path)
    assert library_file is not None

    workspace = tmp_path / "workspace"
    workspace.mkdir()
    read_tool = ReadFileTool(
        workspace=workspace,
        allowed_dir=workspace,
        extra_allowed_dirs=[service.root],
    )
    write_tool = WriteFileTool(workspace=workspace, allowed_dir=workspace)

    read_result = asyncio.run(read_tool.execute(str(library_file)))
    assert "read only" in read_result

    write_result = asyncio.run(write_tool.execute(str(library_file), "mutated"))
    assert write_result.startswith("Error:")
    assert library_file.read_text(encoding="utf-8") == "read only"

    command = f'type "{library_file}"' if sys.platform == "win32" else f'cat "{library_file}"'
    exec_result = asyncio.run(
        ExecTool(working_dir=str(workspace), restrict_to_workspace=True).execute(command)
    )
    assert "outside" in exec_result.lower() or "blocked" in exec_result.lower()


@pytest.mark.asyncio
async def test_library_api_lifecycle(tmp_path: Path):
    workspace = tmp_path / "workspace"
    app = create_app(SimpleNamespace(workspace=workspace))
    app["library_service"] = LibraryService(tmp_path / "library", retention_days=0)

    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        form = FormData()
        form.add_field("files", b"hello api asset", filename="api.txt", content_type="text/plain")
        form.add_field("tags", "api,docs")
        form.add_field("category", "examples")
        response = await client.post("/api/library", data=form)
        assert response.status == 201
        payload = await response.json()
        file_id = payload["data"][0]["file_id"]

        response = await client.get("/api/library")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["file_id"] == file_id

        response = await client.post("/api/library/snapshots")
        assert response.status == 201
        snapshot = await response.json()
        snapshot_id = snapshot["snapshot_id"]

        response = await client.get("/api/library/snapshots")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["snapshot_id"] == snapshot_id

        response = await client.post("/api/library/search", json={"query": "hello api"})
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["file_id"] == file_id

        response = await client.post("/api/library/search", json={"query": "api hello"})
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["file_id"] == file_id

        form_fuzzy = FormData()
        form_fuzzy.add_field(
            "files", b"x", filename="quarterly_report_notes.txt", content_type="text/plain"
        )
        response = await client.post("/api/library", data=form_fuzzy)
        assert response.status == 201
        payload = await response.json()
        fuzzy_fid = payload["data"][0]["file_id"]

        response = await client.post("/api/library/search", json={"query": "quaterly", "fuzzy": True})
        assert response.status == 200
        payload = await response.json()
        assert any(row["file_id"] == fuzzy_fid for row in payload["data"])

        response = await client.post("/api/library/search", json={"query": "quaterly", "fuzzy": False})
        assert response.status == 200
        payload = await response.json()
        assert not any(row["file_id"] == fuzzy_fid for row in payload["data"])

        response = await client.patch(
            f"/api/library/{file_id}",
            json={"tags": ["api", "updated"], "notes": "patched"},
        )
        assert response.status == 200
        payload = await response.json()
        assert payload["tags"] == ["api", "updated"]

        response = await client.get(f"/api/library/{file_id}/content")
        assert response.status == 200
        payload = await response.json()
        assert "hello api asset" in payload["content"]

        replace = FormData()
        replace.add_field("file", b"replacement text", filename="api2.txt", content_type="text/plain")
        response = await client.put(f"/api/library/{file_id}/file", data=replace)
        assert response.status == 200
        payload = await response.json()
        assert payload["filename"] == "api2.txt"

        response = await client.post(f"/api/library/snapshots/{snapshot_id}/restore")
        assert response.status == 200
        payload = await response.json()
        assert payload["snapshot_id"] == snapshot_id

        response = await client.delete(f"/api/library/snapshots/{snapshot_id}")
        assert response.status == 200
        payload = await response.json()
        assert payload["snapshot_id"] == snapshot_id

        response = await client.get("/api/library/snapshots")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"] == []

        response = await client.get(f"/api/library/{file_id}")
        assert response.status == 200
        payload = await response.json()
        assert payload["filename"] == "api.txt"

        response = await client.post(f"/api/library/{file_id}/archive")
        assert response.status == 200
        response = await client.get("/api/library")
        payload = await response.json()
        assert payload["data"] == []

        response = await client.post(f"/api/library/{file_id}/unarchive")
        assert response.status == 200

        response = await client.delete(f"/api/library/{file_id}")
        assert response.status == 200
        payload = await response.json()
        assert payload["status"] == "deleted"

        response = await client.post("/api/library/reconcile")
        assert response.status == 200
        payload = await response.json()
        assert payload["total_deleted"] == 0

        response = await client.post("/api/library/purge")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"] == [file_id]

        response = await client.get("/api/library/changelog")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["type"] == "purged"
    finally:
        await client.close()


@pytest.mark.asyncio
async def test_library_import_api_allows_workspace_home_and_extra_roots(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
):
    from uniflo.api import server as server_mod

    workspace = tmp_path / "workspace"
    home_root = tmp_path / "home"
    extra_root = tmp_path / "extra-root"
    workspace_file = workspace / "docs" / "workspace.txt"
    home_file = home_root / "home.txt"
    extra_file = extra_root / "extra.txt"
    source_dir = workspace / "folder-only"

    workspace_file.parent.mkdir(parents=True)
    home_root.mkdir(parents=True)
    extra_root.mkdir(parents=True)
    source_dir.mkdir(parents=True)
    workspace_file.write_text("workspace import content", encoding="utf-8")
    home_file.write_text("home import content", encoding="utf-8")
    extra_file.write_text("extra import content", encoding="utf-8")

    monkeypatch.setattr(Path, "home", lambda: home_root)
    monkeypatch.setenv(
        "UNIFLO_WEB_EXTRA_ROOTS",
        json.dumps([{"id": "extra_docs", "label": "Extra Docs", "path": str(extra_root)}]),
    )
    server_mod._EXTRA_ROOTS_CACHE = None

    app = create_app(SimpleNamespace(workspace=workspace))
    app["library_service"] = LibraryService(tmp_path / "library")

    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        response = await client.post(
            "/api/library/import",
            json={"root": "workspace", "path": "docs/workspace.txt"},
        )
        assert response.status == 201
        payload = await response.json()
        assert payload["source"] == "workspace:docs/workspace.txt"
        assert payload["imported_from"]["absolute_path"].endswith("docs\\workspace.txt") or payload["imported_from"]["absolute_path"].endswith("docs/workspace.txt")

        response = await client.post(
            "/api/library/import",
            json={"root": "home", "path": "home.txt"},
        )
        assert response.status == 201
        payload = await response.json()
        assert payload["source"] == "home:home.txt"

        response = await client.post(
            "/api/library/import",
            json={"root": "extra_docs", "path": "extra.txt"},
        )
        assert response.status == 201
        payload = await response.json()
        assert payload["source"] == "extra_docs:extra.txt"

        response = await client.post(
            "/api/library/import",
            json={"root": "media", "path": "blocked.txt"},
        )
        assert response.status == 400

        response = await client.post(
            "/api/library/import",
            json={"root": "data", "path": "blocked.txt"},
        )
        assert response.status == 400

        response = await client.post(
            "/api/library/import",
            json={"root": "workspace", "path": "folder-only"},
        )
        assert response.status == 400

        service: LibraryService = app["library_service"]
        names = [record.filename for record in service.list_records()]
        assert names == ["extra.txt", "home.txt", "workspace.txt"]
        assert workspace_file.read_text(encoding="utf-8") == "workspace import content"
        assert home_file.read_text(encoding="utf-8") == "home import content"
        assert extra_file.read_text(encoding="utf-8") == "extra import content"
    finally:
        await client.close()
        server_mod._EXTRA_ROOTS_CACHE = None


@pytest.mark.asyncio
async def test_library_api_requires_dbms_bearer_when_enabled(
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

    workspace = tmp_path / "workspace"
    workspace.mkdir(parents=True)
    (workspace / "auth-source.txt").write_text("library import auth", encoding="utf-8")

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
    app = create_app(SimpleNamespace(workspace=workspace), runtime_config=cfg)
    app["library_service"] = LibraryService(tmp_path / "library")

    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        response = await client.get("/api/library")
        assert response.status == 401

        token = create_access_token(
            "11111111-1111-1111-1111-111111111111",
            "alice",
            "admin",
            secret=cfg.dbms.jwt_secret,
            expire_seconds=3600,
        )
        headers = {"Authorization": f"Bearer {token}"}

        form = FormData()
        form.add_field("files", b"protected create", filename="protected.txt", content_type="text/plain")
        response = await client.post("/api/library", data=form, headers=headers)
        assert response.status == 201
        payload = await response.json()
        file_id = payload["data"][0]["file_id"]

        response = await client.get("/api/library", headers=headers)
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["file_id"] == file_id

        response = await client.post("/api/library/search", json={"query": "protected"}, headers=headers)
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["file_id"] == file_id

        response = await client.post(
            "/api/library/import",
            json={"root": "workspace", "path": "auth-source.txt"},
            headers=headers,
        )
        assert response.status == 201
        payload = await response.json()
        assert payload["source"] == "workspace:auth-source.txt"

        response = await client.post("/api/library/snapshots", headers=headers)
        assert response.status == 201
        payload = await response.json()
        snapshot_id = payload["snapshot_id"]

        response = await client.get("/api/library/snapshots", headers=headers)
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["snapshot_id"] == snapshot_id

        response = await client.post(
            f"/api/library/snapshots/{snapshot_id}/restore",
            headers=headers,
        )
        assert response.status == 200

        response = await client.post(f"/api/library/{file_id}/archive", headers=headers)
        assert response.status == 200

        response = await client.delete(f"/api/library/{file_id}", headers=headers)
        assert response.status == 200
        payload = await response.json()
        assert payload["status"] == "deleted"
    finally:
        await client.close()


def test_library_dir_migrates_legacy_assets_path(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    legacy = tmp_path / ".uniflo" / "assets" / "library"
    legacy_file = legacy / "files" / "asset_legacy" / "legacy.txt"
    legacy_file.parent.mkdir(parents=True)
    legacy_file.write_text("legacy", encoding="utf-8")
    (legacy / "index.json").write_text(
        json.dumps(
            {
                "version": 1,
                "assets": [
                    {
                        "asset_id": "asset_legacy",
                        "filename": "legacy.txt",
                        "display_name": "legacy.txt",
                        "path": "files/asset_legacy/legacy.txt",
                        "mime": "text/plain",
                        "size": 6,
                        "sha256": "legacy",
                        "created_at": "2026-01-01T00:00:00Z",
                        "updated_at": "2026-01-01T00:00:00Z",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    root = get_library_dir()
    service = LibraryService()

    assert root == tmp_path / ".uniflo" / "library"
    assert not legacy.exists()
    assert service.get("asset_legacy").file_id == "asset_legacy"
    assert service.resolve_library_path("files/asset_legacy/legacy.txt").read_text(encoding="utf-8") == "legacy"


def test_library_dir_keeps_current_when_legacy_also_exists(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    current = tmp_path / ".uniflo" / "library"
    legacy = tmp_path / ".uniflo" / "assets" / "library"
    current.mkdir(parents=True)
    legacy.mkdir(parents=True)
    (current / "marker.txt").write_text("current", encoding="utf-8")
    (legacy / "marker.txt").write_text("legacy", encoding="utf-8")

    root = get_library_dir()

    assert root == current
    assert (current / "marker.txt").read_text(encoding="utf-8") == "current"
    assert (legacy / "marker.txt").read_text(encoding="utf-8") == "legacy"
