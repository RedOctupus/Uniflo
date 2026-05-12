"""Poll GitHub public API for new Issues (excluding PRs) and surface them to the web UI."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

import aiohttp
from loguru import logger

from uniflo.config.paths import get_data_dir
from uniflo.config.schema import GithubIssueWatchConfig
from uniflo.data.json_store import read_json, write_json

GITHUB_API = "https://api.github.com"
STATE_FILENAME = "github_issue_watch.json"


def _state_path() -> Path:
    return get_data_dir() / STATE_FILENAME


def _normalize_repo(repo: str) -> str | None:
    s = repo.strip().replace(" ", "")
    if s.count("/") != 1:
        return None
    a, b = s.split("/", 1)
    owner, name = a.strip(), b.strip()
    if not owner or not name:
        return None
    return f"{owner.lower()}/{name.lower()}"


def _issue_key(repo: str, number: int) -> str:
    return f"{_normalize_repo(repo) or repo.strip().lower()}:{number}"


def _default_state() -> dict[str, Any]:
    return {"initialized_repos": [], "seen_keys": [], "outbox": []}


def _truncate_seen(keys: list[str], cap: int = 4000) -> list[str]:
    if len(keys) <= cap:
        return keys
    return keys[-cap:]


def _github_headers() -> dict[str, str]:
    token = (os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or "").strip()
    headers: dict[str, str] = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    gh_api_ver = os.environ.get("GITHUB_API_VERSION", "").strip()
    if gh_api_ver:
        headers["X-GitHub-Api-Version"] = gh_api_ver
    return headers


class GithubIssueWatchRunner:
    """Background poller + on-disk dedupe + delivery queue."""

    def __init__(self, cfg: GithubIssueWatchConfig, *, poll_interval_override_s: float | None = None) -> None:
        self._cfg = cfg
        self._interval = float(poll_interval_override_s or cfg.poll_interval_s)
        self._lock = asyncio.Lock()
        self._task: asyncio.Task[None] | None = None
        self._session: aiohttp.ClientSession | None = None

    @property
    def enabled(self) -> bool:
        return bool(self._cfg.enabled and self._normalized_repos())

    def _normalized_repos(self) -> list[str]:
        out: list[str] = []
        for raw in self._cfg.repos:
            n = _normalize_repo(raw)
            if n and n not in out:
                out.append(n)
        return out

    def public_summary(self) -> dict[str, Any]:
        return {
            "enabled": self.enabled,
            "repo_count": len(self._normalized_repos()),
        }

    async def start(self, app_stop_event: asyncio.Event | None = None) -> None:
        if not self.enabled:
            logger.info("GitHub issue watch: disabled (api.github_issue_watch.enabled=false or repos empty)")
            return
        if self._task and not self._task.done():
            return
        self._task = asyncio.create_task(self._run_loop(app_stop_event))

    async def stop(self) -> None:
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        if self._session and not self._session.closed:
            await self._session.close()
            self._session = None

    async def _run_loop(self, app_stop_event: asyncio.Event | None) -> None:
        repos = self._normalized_repos()
        logger.info("GitHub issue watch: polling {}", repos)
        try:
            while True:
                if app_stop_event and app_stop_event.is_set():
                    break
                try:
                    async with self._lock:
                        await self._poll_once_locked()
                except asyncio.CancelledError:
                    raise
                except Exception as e:
                    logger.warning("GitHub issue watch poll failed: {}", e)
                await asyncio.sleep(max(15.0, self._interval))
        except asyncio.CancelledError:
            logger.debug("GitHub issue watch loop cancelled")

    async def _session_get(self, url: str) -> aiohttp.ClientResponse:
        if self._session is None or self._session.closed:
            timeout = aiohttp.ClientTimeout(total=45)
            self._session = aiohttp.ClientSession(timeout=timeout, headers=_github_headers())
        assert self._session is not None
        return await self._session.get(url)

    async def _poll_once_locked(self) -> None:
        repos = self._normalized_repos()
        path = _state_path()
        state = read_json(path, _default_state())
        if not isinstance(state, dict):
            state = _default_state()
        raw_init = state.get("initialized_repos")
        if not isinstance(raw_init, list):
            raw_init = []
        initialized = {str(x).lower() for x in raw_init if isinstance(x, str)}
        seen = state.get("seen_keys")
        if not isinstance(seen, list):
            seen = []
        seen_set = {str(k) for k in seen}

        outbox = state.get("outbox")
        if not isinstance(outbox, list):
            outbox = []

        for repo in repos:
            url = f"{GITHUB_API}/repos/{repo}/issues?state=open&sort=created&direction=desc&per_page=30"
            resp = await self._session_get(url)
            try:
                if resp.status == 403:
                    text = await resp.text()
                    logger.warning("GitHub issue watch HTTP 403 for {}: {}", repo, text[:400])
                    continue
                if resp.status != 200:
                    logger.warning(
                        "GitHub issue watch HTTP {} for {}",
                        resp.status,
                        repo,
                    )
                    continue
                raw = await resp.json()
            finally:
                resp.release()

            if not isinstance(raw, list):
                continue

            filtered: list[dict[str, Any]] = []
            for it in raw:
                if not isinstance(it, dict):
                    continue
                if it.get("pull_request") is not None:
                    continue
                filtered.append(it)

            is_init = repo not in initialized

            if is_init:
                for it in filtered:
                    num = it.get("number")
                    if not isinstance(num, int):
                        continue
                    seen_set.add(_issue_key(repo, num))
                initialized.add(repo)
                logger.info(
                    "GitHub issue watch: seeded {} existing open Issues for {} (no toast)",
                    len(filtered),
                    repo,
                )
                continue

            for it in filtered:
                num = it.get("number")
                if not isinstance(num, int):
                    continue
                key = _issue_key(repo, num)
                if key in seen_set:
                    continue

                html_url = str(it.get("html_url") or f"https://github.com/{repo}/issues/{num}")
                title = str(it.get("title") or "(no title)")
                user_o = it.get("user") if isinstance(it.get("user"), dict) else {}
                login = ""
                if isinstance(user_o, dict):
                    login = str(user_o.get("login") or "")
                created_at = str(it.get("created_at") or "")

                evt = {
                    "repo": repo,
                    "number": num,
                    "title": title,
                    "html_url": html_url,
                    "user_login": login,
                    "created_at": created_at,
                }
                outbox.append(evt)
                seen_set.add(key)

        merged_seen = sorted(seen_set)
        state.update(
            {
                "initialized_repos": sorted(initialized),
                "seen_keys": _truncate_seen(merged_seen),
                "outbox": outbox[-200:],
            }
        )
        write_json(path, state)

    async def peek_and_flush_outbox(self) -> list[dict[str, Any]]:
        async with self._lock:
            path = _state_path()
            state = read_json(path, _default_state())
            if not isinstance(state, dict):
                state = _default_state()
            outbox = state.get("outbox")
            if not isinstance(outbox, list):
                outbox = []
            events = [x for x in outbox if isinstance(x, dict)]
            state["outbox"] = []
            write_json(path, state)
            return events
