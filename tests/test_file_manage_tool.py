"""Tests for :class:`uniflo.agent.tools.file_manage.FileManageTool`."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

from uniflo.agent.tools import file_manage as fm
from uniflo.agent.tools.file_manage import AUDIT_GENESIS, FileManageTool


def _extract_confirmation_id(text: str) -> str:
    start = text.index("{")
    return json.loads(text[start:])["confirmation_id"]


@pytest.mark.asyncio
async def test_mkdir_stat_copy_move_delete_audit(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)

    r = await t.execute(action="mkdir", path="a/b", **{})
    assert "Created" in r
    (ws / "a" / "f.txt").write_text("hi", encoding="utf-8")

    s = await t.execute(action="stat", path="a/f.txt", **{})
    assert "file:" in s
    assert "size_bytes" in s

    c = await t.execute(
        action="copy",
        path="a/f.txt",
        dest="a/b/copied.txt",
        **{},
    )
    assert "OK copy" in c
    assert (ws / "a" / "b" / "copied.txt").read_text() == "hi"

    m = await t.execute(
        action="move",
        path="a/b/copied.txt",
        dest="a/moved.txt",
        **{},
    )
    assert "OK move" in m
    assert (ws / "a" / "moved.txt").read_text() == "hi"
    assert not (ws / "a" / "b" / "copied.txt").exists()

    bad = await t.execute(action="delete", path="a/moved.txt", confirmed=False, **{})
    assert "file_manage_confirmation_required" in bad
    cid = _extract_confirmation_id(bad)

    ok = await t.execute(
        action="delete",
        path="a/moved.txt",
        confirmed=True,
        confirmation_id=cid,
        **{},
    )
    assert "Deleted" in ok
    assert not (ws / "a" / "moved.txt").exists()

    log = ws / ".uniflo" / "file_manager_audit.jsonl"
    assert log.is_file()
    lines = log.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) >= 4
    prev = ""
    for line in lines:
        entry = json.loads(line)
        assert "action" in entry
        assert "result" in entry
        if prev:
            assert entry["chain_hash"] == hashlib.sha256(prev.encode("utf-8")).hexdigest()
        else:
            assert entry["chain_hash"] == AUDIT_GENESIS
        prev = line.strip()


@pytest.mark.asyncio
async def test_delete_recursive_requires_flag(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    d = ws / "d"
    d.mkdir()
    (d / "x.txt").write_text("x", encoding="utf-8")

    r0 = await t.execute(action="delete", path="d", confirmed=False, recursive=False, **{})
    cid = _extract_confirmation_id(r0)

    r1 = await t.execute(
        action="delete",
        path="d",
        confirmed=True,
        recursive=False,
        confirmation_id=cid,
        **{},
    )
    assert "not empty" in r1

    r2 = await t.execute(action="delete", path="d", confirmed=False, recursive=True, **{})
    cid2 = _extract_confirmation_id(r2)

    r3 = await t.execute(
        action="delete",
        path="d",
        confirmed=True,
        recursive=True,
        confirmation_id=cid2,
        **{},
    )
    assert "Deleted" in r3
    assert not d.exists()


@pytest.mark.asyncio
async def test_outside_workspace_rejected(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    other = tmp_path.parent / f"{tmp_path.name}_other"
    other.mkdir()
    f = other / "secret.txt"
    f.write_text("no", encoding="utf-8")

    r = await t.execute(
        action="stat",
        path=str(f),
        **{},
    )
    assert "Error" in r
    assert "allowed" in r or "outside" in r.lower() or "Permission" in r


@pytest.mark.asyncio
async def test_dry_run_no_disk_change(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    (ws / "keep.txt").write_text("x", encoding="utf-8")

    r = await t.execute(action="delete", path="keep.txt", dry_run=True, **{})
    assert "[dry_run]" in r
    assert (ws / "keep.txt").exists()


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX-only blacklist prefixes")
def test_blocked_system_path_prefixes() -> None:
    assert fm._blocked_system_path(Path("/usr/lib/libc.so.6"))
    assert fm._blocked_system_path(Path("/var/log/system.log"))
    assert fm._blocked_system_path(Path("/etc/passwd"))


@pytest.mark.asyncio
async def test_confirmation_mismatch(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    (ws / "x.txt").write_text("a", encoding="utf-8")

    first = await t.execute(action="delete", path="x.txt", confirmed=False, **{})
    cid = _extract_confirmation_id(first)

    bad = await t.execute(
        action="delete",
        path="nonexistent.txt",
        confirmed=True,
        confirmation_id=cid,
        **{},
    )
    assert "do not match pending" in bad


@pytest.mark.asyncio
async def test_audit_tail(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    await t.execute(action="mkdir", path="z", **{})
    tail = await t.execute(action="audit_tail", path="", limit=5, **{})
    assert "Recent audit entries" in tail
    assert "mkdir" in tail


@pytest.mark.asyncio
async def test_dot_uniflo_delete_gate(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    danger = ws / ".uniflo" / "scratch.dat"
    danger.parent.mkdir(parents=True, exist_ok=True)
    danger.write_text("!", encoding="utf-8")

    r1 = await t.execute(action="delete", path=".uniflo/scratch.dat", confirmed=False, **{})
    assert "allow_audit_delete" in r1 or "confirmation_id" in r1
    if "confirmation_id" not in r1:
        pytest.fail("expected structured confirmation")
    cid = _extract_confirmation_id(r1)

    r2 = await t.execute(
        action="delete",
        path=".uniflo/scratch.dat",
        confirmed=True,
        confirmation_id=cid,
        allow_audit_delete=True,
        **{},
    )
    assert "Deleted" in r2
    assert not danger.exists()


@pytest.mark.asyncio
async def test_move_rename_subtype_in_audit(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    (ws / "a.txt").write_text("z", encoding="utf-8")

    await t.execute(action="move", path="a.txt", dest="b.txt", **{})
    lines = (ws / ".uniflo" / "file_manager_audit.jsonl").read_text(encoding="utf-8").splitlines()
    last = json.loads(lines[-1])
    assert last.get("operation_subtype") == "rename"


def test_exec_guard_blocks_when_disabled() -> None:
    from uniflo.agent.tools.shell import ExecTool

    ex = ExecTool(
        working_dir="/tmp",
        restrict_to_workspace=False,
        allow_exec_for_file_ops=False,
    )
    err = ex._guard_shell_file_ops("rm -rf ./build")  # noqa: SLF001
    assert err and "file_manage" in err


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX chmod assertion")
@pytest.mark.asyncio
async def test_audit_log_chmod600(tmp_path: Path) -> None:
    ws = tmp_path
    t = FileManageTool(workspace=ws, allowed_dir=ws)
    await t.execute(action="mkdir", path="chmod_me", **{})
    log = ws / ".uniflo" / "file_manager_audit.jsonl"
    mode = log.stat().st_mode & 0o777
    assert mode == 0o600
