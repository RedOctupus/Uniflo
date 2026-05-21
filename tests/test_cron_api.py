"""Cron Task Management API tests."""

from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import pytest
from aiohttp import web
from aiohttp import ClientSession

from uniflo.api.server import create_app
from uniflo.cron.service import CronService
from uniflo.cron.types import CronSchedule
from uniflo.session.manager import SessionManager


class _FakeAgentLoop:
    """Minimal fake AgentLoop for testing Cron API."""
    
    def __init__(self, root: Path, cron_service: CronService | None = None) -> None:
        self.workspace = root
        self.sessions = SessionManager(root)
        self.cron_service = cron_service
        self.provider = None
        self.model = "test-model"


@pytest.fixture
def tmp_workspace(tmp_path: Path) -> Path:
    """Create a temporary workspace for testing."""
    ws = tmp_path / "workspace"
    ws.mkdir(parents=True)
    return ws


@pytest.fixture
def cron_service(tmp_workspace: Path) -> CronService:
    """Create a CronService with temporary store."""
    store_path = tmp_workspace / "cron" / "jobs.json"
    service = CronService(store_path)
    return service


@pytest.fixture
def agent_loop(tmp_workspace: Path, cron_service: CronService) -> _FakeAgentLoop:
    """Create a fake AgentLoop with cron service."""
    return _FakeAgentLoop(tmp_workspace, cron_service)


async def _run_test_server(agent_loop: _FakeAgentLoop):
    """Helper to create and run test server."""
    app = create_app(agent_loop, model_name="test")
    
    # Add cron service to app (normally done in create_app)
    if agent_loop.cron_service:
        app["cron_service"] = agent_loop.cron_service
    
    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "127.0.0.1", 0)
    await site.start()
    
    port = site._server.sockets[0].getsockname()[1]  # type: ignore[union-attr]
    base_url = f"http://127.0.0.1:{port}"
    
    return runner, base_url


# ============================================================================
# Test Cron List
# ============================================================================

def test_empty_list(agent_loop):
    """Test listing tasks when none exist."""
    async def _test():
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["tasks"] == []
                    assert data["service_status"]["enabled"] is True
                    assert data["service_status"]["jobs_count"] == 0
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_list_with_user_task(agent_loop, cron_service):
    """Test listing tasks with a user task."""
    async def _test():
        # Add a user task
        job = cron_service.add_job(
            name="Test Reminder",
            schedule=CronSchedule(kind="every", every_ms=3600000),
            message="Check email",
            deliver=True,
            channel="cli",
            to="test",
        )
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert len(data["tasks"]) == 1
                    assert data["service_status"]["jobs_count"] == 1
                    
                    task = data["tasks"][0]
                    assert task["id"] == job.id
                    assert task["name"] == "Test Reminder"
                    assert task["is_system"] is False
                    assert task["enabled"] is True
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_list_with_system_task(agent_loop, cron_service):
    """Test that system tasks are correctly identified."""
    async def _test():
        # Add a system task (like dream)
        job = cron_service.add_job(
            name="dream",
            schedule=CronSchedule(kind="cron", expr="0 */2 * * *", tz="UTC"),
            message="Memory consolidation",
            deliver=False,
        )
        job.payload.kind = "system_event"  # type: ignore
        cron_service._save_store()
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    
                    task = data["tasks"][0]
                    assert task["is_system"] is True
                    assert task["payload"]["kind"] == "system_event"
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


# ============================================================================
# Test Cron Get
# ============================================================================

def test_get_existing_task(agent_loop, cron_service):
    """Test getting a specific task."""
    async def _test():
        job = cron_service.add_job(
            name="Daily Task",
            schedule=CronSchedule(kind="cron", expr="0 9 * * *", tz="Asia/Shanghai"),
            message="Daily reminder",
            deliver=True,
            channel="cli",
            to="user",
        )
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks/{job.id}") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["id"] == job.id
                    assert data["name"] == "Daily Task"
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_get_nonexistent_task(agent_loop):
    """Test getting a task that doesn't exist."""
    async def _test():
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks/nonexistent123") as resp:
                    assert resp.status == 404
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


# ============================================================================
# Test Cron Enable/Disable
# ============================================================================

def test_enable_task(agent_loop, cron_service):
    """Test enabling a disabled task."""
    async def _test():
        job = cron_service.add_job(
            name="Disabled Task",
            schedule=CronSchedule(kind="every", every_ms=60000),
            message="Test",
            deliver=False,
        )
        cron_service.enable_job(job.id, False)
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.post(
                    f"{url}/api/cron/tasks/{job.id}/enable",
                    json={"enabled": True}
                ) as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["success"] is True
                    assert data["task"]["enabled"] is True
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_disable_task(agent_loop, cron_service):
    """Test disabling an enabled task."""
    async def _test():
        job = cron_service.add_job(
            name="Enabled Task",
            schedule=CronSchedule(kind="every", every_ms=60000),
            message="Test",
            deliver=False,
        )
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.post(
                    f"{url}/api/cron/tasks/{job.id}/enable",
                    json={"enabled": False}
                ) as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["success"] is True
                    assert data["task"]["enabled"] is False
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_enable_nonexistent_task(agent_loop):
    """Test enabling a task that doesn't exist."""
    async def _test():
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.post(
                    f"{url}/api/cron/tasks/nonexistent/enable",
                    json={"enabled": True}
                ) as resp:
                    assert resp.status == 404
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


# ============================================================================
# Test Cron Delete
# ============================================================================

def test_delete_user_task(agent_loop, cron_service):
    """Test deleting a user task."""
    async def _test():
        job = cron_service.add_job(
            name="Deletable Task",
            schedule=CronSchedule(kind="at", at_ms=int(time.time() * 1000) + 3600000),
            message="One time task",
            deliver=False,
        )
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                # Delete the task
                async with session.delete(f"{url}/api/cron/tasks/{job.id}") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["success"] is True
                    assert data["result"] == "removed"
                
                # Verify task is gone
                async with session.get(f"{url}/api/cron/tasks/{job.id}") as resp2:
                    assert resp2.status == 404
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_delete_system_task_protected(agent_loop, cron_service):
    """Test that system tasks cannot be deleted."""
    async def _test():
        job = cron_service.add_job(
            name="dream",
            schedule=CronSchedule(kind="cron", expr="0 */2 * * *", tz="UTC"),
            message="Memory consolidation",
            deliver=False,
        )
        job.payload.kind = "system_event"  # type: ignore
        cron_service._save_store()
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.delete(f"{url}/api/cron/tasks/{job.id}") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["success"] is False
                    assert data["result"] == "protected"
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_delete_nonexistent_task(agent_loop):
    """Test deleting a task that doesn't exist."""
    async def _test():
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.delete(f"{url}/api/cron/tasks/nonexistent123") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["success"] is False
                    assert data["result"] == "not_found"
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


# ============================================================================
# Test Cron Run
# ============================================================================

def test_run_disabled_task_without_force(agent_loop, cron_service):
    """Test that disabled tasks cannot be run without force flag."""
    async def _test():
        job = cron_service.add_job(
            name="Disabled Task",
            schedule=CronSchedule(kind="every", every_ms=3600000),
            message="Check email",
            deliver=False,
        )
        cron_service.enable_job(job.id, False)
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.post(f"{url}/api/cron/tasks/{job.id}/run", json={}) as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["success"] is False
                    assert data["status"] == "disabled"
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_run_nonexistent_task(agent_loop):
    """Test running a task that doesn't exist."""
    async def _test():
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.post(f"{url}/api/cron/tasks/nonexistent/run", json={}) as resp:
                    assert resp.status == 404
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


# ============================================================================
# Test Cron Format
# ============================================================================

def test_schedule_format_every(agent_loop, cron_service):
    """Test formatting of 'every' schedule."""
    async def _test():
        job = cron_service.add_job(
            name="Hourly Task",
            schedule=CronSchedule(kind="every", every_ms=3600000),
            message="Hourly check",
            deliver=False,
        )
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks/{job.id}") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["schedule"]["display"] == "every 1h"
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_schedule_format_cron(agent_loop, cron_service):
    """Test formatting of 'cron' schedule."""
    async def _test():
        job = cron_service.add_job(
            name="Daily Task",
            schedule=CronSchedule(kind="cron", expr="0 9 * * *", tz="UTC"),
            message="Daily check",
            deliver=False,
        )
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks/{job.id}") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert "Cron:" in data["schedule"]["display"]
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


def test_task_payload_preview(agent_loop, cron_service):
    """Test that message preview is truncated correctly."""
    async def _test():
        long_message = "A" * 100
        job = cron_service.add_job(
            name="Long Message Task",
            schedule=CronSchedule(kind="every", every_ms=60000),
            message=long_message,
            deliver=False,
        )
        
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks/{job.id}") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    preview = data["payload"]["message_preview"]
                    assert len(preview) <= 53  # 50 chars + "..."
                    assert "..." in preview
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())


# ============================================================================
# Test Cron No Service
# ============================================================================

def test_list_without_cron_service(tmp_workspace: Path):
    """Test listing tasks when cron service is not configured."""
    async def _test():
        agent_loop = _FakeAgentLoop(tmp_workspace, cron_service=None)
        runner, url = await _run_test_server(agent_loop)
        try:
            async with ClientSession() as session:
                async with session.get(f"{url}/api/cron/tasks") as resp:
                    assert resp.status == 200
                    data = await resp.json()
                    assert data["tasks"] == []
                    assert data["service_status"]["enabled"] is False
        finally:
            await runner.cleanup()
    
    asyncio.run(_test())
