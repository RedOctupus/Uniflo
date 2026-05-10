"""Tests for GitHub Issue polling + on-disk dedupe."""

from __future__ import annotations

from collections.abc import Iterator

import pytest

import uniflo.api.github_issue_watch as github_issue_watch
from uniflo.api.github_issue_watch import GithubIssueWatchRunner
from uniflo.config.schema import GithubIssueWatchConfig


class _FakeResp:
    def __init__(self, payload: object, status: int = 200):
        self.status = status
        self._payload = payload

    async def json(self):
        return self._payload

    def release(self) -> None:
        pass


@pytest.fixture
def state_file(monkeypatch, tmp_path):
    path = tmp_path / "github_issue_watch.json"
    monkeypatch.setattr(github_issue_watch, "_state_path", lambda: path)
    return path


@pytest.mark.asyncio
async def test_cold_start_seeds_without_outbox(state_file):
    cfg = GithubIssueWatchConfig(enabled=True, repos=["Demo/Repo"])
    runner = GithubIssueWatchRunner(cfg, poll_interval_override_s=9999)

    body = [
        {
            "number": 1,
            "title": "Hello",
            "html_url": "https://github.com/demo/repo/issues/1",
            "created_at": "2025-01-01T00:00:00Z",
            "user": {"login": "alice"},
        }
    ]

    async def fake_get(_url: str):
        return _FakeResp(body)

    runner._session_get = fake_get  # type: ignore[method-assign]

    async with runner._lock:
        await runner._poll_once_locked()

    evs = await runner.peek_and_flush_outbox()
    assert evs == []


@pytest.mark.asyncio
async def test_new_issue_after_cold_start_enqueued(state_file):
    cfg = GithubIssueWatchConfig(enabled=True, repos=["demo/repo"])
    runner = GithubIssueWatchRunner(cfg, poll_interval_override_s=9999)

    seq: Iterator[list[object]] = iter(
        [
            [
                {
                    "number": 1,
                    "title": "First",
                    "html_url": "https://github.com/demo/repo/issues/1",
                    "created_at": "2025-01-01T00:00:00Z",
                    "user": {"login": "alice"},
                }
            ],
            [
                {
                    "number": 2,
                    "title": "Second",
                    "html_url": "https://github.com/demo/repo/issues/2",
                    "created_at": "2025-01-02T00:00:00Z",
                    "user": {"login": "bob"},
                },
                {
                    "number": 1,
                    "title": "First",
                    "html_url": "https://github.com/demo/repo/issues/1",
                    "created_at": "2025-01-01T00:00:00Z",
                    "user": {"login": "alice"},
                },
            ],
        ]
    )

    async def fake_get(_url: str):
        return _FakeResp(next(seq))

    runner._session_get = fake_get  # type: ignore[method-assign]

    async with runner._lock:
        await runner._poll_once_locked()
    assert await runner.peek_and_flush_outbox() == []

    async with runner._lock:
        await runner._poll_once_locked()
    evs = await runner.peek_and_flush_outbox()
    assert len(evs) == 1
    assert evs[0]["number"] == 2
    assert evs[0]["repo"] == "demo/repo"
    assert "Second" in evs[0]["title"]


@pytest.mark.asyncio
async def test_pull_requests_ignored(state_file):
    cfg = GithubIssueWatchConfig(enabled=True, repos=["o/r"])
    runner = GithubIssueWatchRunner(cfg, poll_interval_override_s=9999)

    body = [
        {
            "number": 99,
            "title": "PR thing",
            "html_url": "https://github.com/o/r/pull/99",
            "pull_request": {"url": "https://api.github.com/repos/o/r/pulls/99"},
            "user": {"login": "bot"},
        }
    ]

    async def fake_get(_url: str):
        return _FakeResp(body)

    runner._session_get = fake_get  # type: ignore[method-assign]

    async with runner._lock:
        await runner._poll_once_locked()

    evs = await runner.peek_and_flush_outbox()
    assert evs == []
