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
from uniflo.assets.service import AssetLibraryService
from uniflo.assets.tools import LibraryAttachTool, LibraryIndexTool, LibrarySearchTool
from uniflo.providers.base import LLMProvider, LLMResponse, ToolCallRequest


class _MediaCaptureProvider(LLMProvider):
    supported_media_mimes = ("image/*",)

    def __init__(self, asset_id: str) -> None:
        super().__init__()
        self.asset_id = asset_id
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
                        arguments={"asset_id": self.asset_id},
                    )
                ],
                finish_reason="tool_calls",
            )
        return LLMResponse(content="saw media", finish_reason="stop")


def test_asset_service_indexes_archives_deletes_and_purges(tmp_path: Path):
    service = AssetLibraryService(tmp_path / "library", retention_days=0)

    record = service.ingest_bytes(
        filename="notes.md",
        data=b"# Notes\n\nImportant library fact.",
        tags=["research", "notes"],
        category="docs",
        source="unit-test",
        notes="seed file",
    )

    assert record.asset_id.startswith("asset_")
    assert record.status == "active"
    assert service.resolve_library_path(record.path).is_file()
    assert service.resolve_library_path(record.extracted_text_path).is_file()
    assert service.search(query="Important library fact")[0]["asset_id"] == record.asset_id

    archived = service.archive(record.asset_id)
    assert archived.status == "archived"
    assert service.list_records() == []
    assert service.list_records(include_archived=True)[0].asset_id == record.asset_id
    assert service.unarchive(record.asset_id).status == "active"

    deleted = service.soft_delete(record.asset_id)
    assert deleted.status == "deleted"
    assert deleted.path.startswith("trash/")
    assert service.list_records(include_deleted=True)[0].asset_id == record.asset_id

    purged = service.purge_deleted(now=datetime.now(timezone.utc) + timedelta(seconds=1))
    assert purged == [record.asset_id]
    assert service.list_records(include_deleted=True) == []

    event_types = [event["type"] for event in service.read_changelog(limit=0)]
    assert event_types[:5] == ["purged", "deleted", "unarchived", "archived", "created"]


def test_asset_service_reconcile_marks_missing_files_deleted_and_reports_orphans(tmp_path: Path):
    service = AssetLibraryService(tmp_path / "library")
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

    assert missing.asset_id in result["deleted"]
    assert reindexed.asset_id in result["reindexed"]
    assert "files/orphan_asset/orphan.txt" in result["orphaned_files"]
    assert service.get(missing.asset_id).status == "deleted"
    assert service.resolve_library_path(service.get(reindexed.asset_id).extracted_text_path).is_file()


def test_library_agent_tools_hide_archived_by_default_and_attach_images(tmp_path: Path):
    service = AssetLibraryService(tmp_path / "library")
    active = service.ingest_bytes(filename="active.txt", data=b"active search text")
    archived = service.ingest_bytes(filename="closed.txt", data=b"closed search text")
    service.archive(archived.asset_id)

    index_payload = json.loads(asyncio.run(LibraryIndexTool(service).execute()))
    assert [item["asset_id"] for item in index_payload["data"]] == [active.asset_id]

    archived_payload = json.loads(
        asyncio.run(LibrarySearchTool(service).execute(query="closed", include_archived=True))
    )
    assert archived_payload["data"][0]["asset_id"] == archived.asset_id

    png = service.ingest_bytes(filename="diagram.png", data=b"\x89PNG\r\n\x1a\nfake")
    attached = asyncio.run(
        LibraryAttachTool(service, supported_media_mimes=("image/*",)).execute(png.asset_id)
    )
    assert isinstance(attached, list)
    assert attached[0]["type"] == "image_url"
    assert attached[0]["_meta"]["strict_media"] is True

    unsupported = asyncio.run(
        LibraryAttachTool(service, supported_media_mimes=()).execute(png.asset_id)
    )
    assert unsupported.startswith("Error: Current provider does not declare media support")


@pytest.mark.asyncio
async def test_library_attach_media_is_injected_into_next_model_request(tmp_path: Path):
    service = AssetLibraryService(tmp_path / "library")
    record = service.ingest_bytes(filename="diagram.png", data=b"\x89PNG\r\n\x1a\nfake")
    provider = _MediaCaptureProvider(record.asset_id)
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
    assert media_blocks[0]["_meta"]["asset_id"] == record.asset_id


def test_library_path_is_read_only_to_write_and_exec_tools(tmp_path: Path):
    service = AssetLibraryService(tmp_path / "library")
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
async def test_asset_api_lifecycle(tmp_path: Path):
    workspace = tmp_path / "workspace"
    app = create_app(SimpleNamespace(workspace=workspace))
    app["asset_library_service"] = AssetLibraryService(tmp_path / "library", retention_days=0)

    client = TestClient(TestServer(app))
    await client.start_server()
    try:
        form = FormData()
        form.add_field("files", b"hello api asset", filename="api.txt", content_type="text/plain")
        form.add_field("tags", "api,docs")
        form.add_field("category", "examples")
        response = await client.post("/api/assets/library", data=form)
        assert response.status == 201
        payload = await response.json()
        asset_id = payload["data"][0]["asset_id"]

        response = await client.get("/api/assets/library")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["asset_id"] == asset_id

        response = await client.post("/api/assets/library/search", json={"query": "hello api"})
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["asset_id"] == asset_id

        response = await client.patch(
            f"/api/assets/library/{asset_id}",
            json={"tags": ["api", "updated"], "notes": "patched"},
        )
        assert response.status == 200
        payload = await response.json()
        assert payload["tags"] == ["api", "updated"]

        response = await client.get(f"/api/assets/library/{asset_id}/content")
        assert response.status == 200
        payload = await response.json()
        assert "hello api asset" in payload["content"]

        replace = FormData()
        replace.add_field("file", b"replacement text", filename="api2.txt", content_type="text/plain")
        response = await client.put(f"/api/assets/library/{asset_id}/file", data=replace)
        assert response.status == 200
        payload = await response.json()
        assert payload["filename"] == "api2.txt"

        response = await client.post(f"/api/assets/library/{asset_id}/archive")
        assert response.status == 200
        response = await client.get("/api/assets/library")
        payload = await response.json()
        assert payload["data"] == []

        response = await client.post(f"/api/assets/library/{asset_id}/unarchive")
        assert response.status == 200

        response = await client.delete(f"/api/assets/library/{asset_id}")
        assert response.status == 200
        payload = await response.json()
        assert payload["status"] == "deleted"

        response = await client.post("/api/assets/library/reconcile")
        assert response.status == 200
        payload = await response.json()
        assert payload["total_deleted"] == 0

        response = await client.post("/api/assets/library/purge")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"] == [asset_id]

        response = await client.get("/api/assets/library/changelog")
        assert response.status == 200
        payload = await response.json()
        assert payload["data"][0]["type"] == "purged"
    finally:
        await client.close()
