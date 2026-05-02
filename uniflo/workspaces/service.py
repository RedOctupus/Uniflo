"""Service layer for task workspaces."""

from __future__ import annotations

import re
import uuid
from pathlib import Path
from typing import Any

from uniflo.agent.memory import MemoryStore
from uniflo.assets.service import AssetService
from uniflo.assets.store import AssetStore
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceEvent, TraceStore
from uniflo.workspaces.models import ContextRef, ResultRef, TaskWorkspaceRecord, TodoItem
from uniflo.workspaces.store import TaskWorkspaceStore, utc_now

_COMPLEX_TASK_PATTERNS = (
    "复杂任务",
    "工作空间",
    "workflow",
    "plan",
    "planning",
    "proposal",
    "report",
    "meeting",
    "方案",
    "计划",
    "会议",
    "整理",
    "汇总",
    "分析",
    "准备",
    "根据",
)
_RESULT_KIND_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("email", ("邮件", "email", "reply", "回复")),
    ("proposal", ("方案", "proposal", "bp", "deck", "pitch")),
    ("report", ("报告", "report", "analysis", "分析")),
    ("summary", ("纪要", "summary", "总结", "recap")),
    ("draft", ("草稿", "draft")),
    ("note", ("笔记", "note")),
)
_TODO_LINE_RE = re.compile(r"^\s*(?:[-*]|(?:\d+)[.)])\s+(.+?)\s*$")
_TODO_INLINE_RE = re.compile(r"(?:todo|待办|行动项|next step)[:：]\s*(.+)", re.IGNORECASE)
_WORD_SPLIT_RE = re.compile(r"[\W_]+", re.UNICODE)


def _new_ref_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _clean_text(value: Any, fallback: str = "") -> str:
    text = " ".join(str(value or "").split())
    return text or fallback


def _truncate(value: Any, limit: int = 240) -> str:
    text = _clean_text(value)
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _normalize_key(value: str) -> str:
    tokens = [token for token in _WORD_SPLIT_RE.split(value.lower()) if token]
    return " ".join(tokens)


class TaskWorkspaceService:
    """Operations for complex-task workspaces."""

    def __init__(
        self,
        *,
        store: TaskWorkspaceStore,
        run_store: RunStore | None = None,
        asset_service: AssetService | None = None,
        memory_store: MemoryStore | None = None,
        trace_store: TraceStore | None = None,
    ) -> None:
        self.store = store
        self.run_store = run_store
        self.asset_service = asset_service
        self.memory_store = memory_store
        self.trace_store = trace_store

    @classmethod
    def for_runtime_workspace(cls, workspace: Path) -> "TaskWorkspaceService":
        return cls(
            store=TaskWorkspaceStore(workspace / "workspaces" / "workspaces.json"),
            run_store=RunStore(workspace / "runs" / "runs.json"),
            asset_service=AssetService(AssetStore(workspace / "assets" / "assets.json")),
            memory_store=MemoryStore(workspace),
            trace_store=TraceStore(workspace / "trace" / "events.jsonl"),
        )

    def create(
        self,
        *,
        title: str,
        goal: str,
        user_input: str,
        status: str = "active",
        session_key: str | None = None,
    ) -> TaskWorkspaceRecord:
        return self.store.create(
            title=_clean_text(title, "Untitled workspace"),
            goal=_clean_text(goal),
            user_input=_clean_text(user_input),
            status=status,
            session_key=session_key,
        )

    def get(self, workspace_id: str) -> TaskWorkspaceRecord | None:
        return self.store.get(workspace_id)

    def list(self) -> list[TaskWorkspaceRecord]:
        return self.store.list()

    def find_active_by_session_key(self, session_key: str | None) -> TaskWorkspaceRecord | None:
        if not session_key:
            return None
        for record in self.list():
            if record.session_key == session_key and record.status in {"draft", "active"}:
                return record
        return None

    @classmethod
    def should_auto_workspace(cls, user_input: str, *, media_count: int = 0) -> bool:
        text = _clean_text(user_input).lower()
        if media_count > 0:
            return True
        if len(text) >= 120:
            return True
        if any(pattern in text for pattern in _COMPLEX_TASK_PATTERNS):
            return True
        conjunctions = sum(1 for token in (" and ", " 并", " 根据", " 然后", " 再", " next ") if token in text)
        return conjunctions >= 2 and len(text) >= 40

    def ensure_for_task(
        self,
        *,
        user_input: str,
        session_key: str | None,
        explicit_workspace_id: str | None = None,
        media_count: int = 0,
    ) -> TaskWorkspaceRecord | None:
        if explicit_workspace_id:
            record = self.get(explicit_workspace_id)
            if record is None:
                return None
            self.bootstrap_workspace(record.id, user_input)
            return record

        existing = self.find_active_by_session_key(session_key)
        if existing is not None:
            return existing

        if not self.should_auto_workspace(user_input, media_count=media_count):
            return None

        title = _truncate(user_input, 80) or "Complex task"
        record = self.create(
            title=title,
            goal=user_input,
            user_input=user_input,
            status="draft",
            session_key=session_key,
        )
        self.bootstrap_workspace(record.id, user_input)
        return record

    def bootstrap_workspace(self, workspace_id: str, user_input: str) -> TaskWorkspaceRecord:
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        if record.metadata.get("bootstrap_completed"):
            return record
        self.discover_context_refs(workspace_id, user_input)
        self.add_todos_from_text(workspace_id, user_input, source="user_input")
        return self.update_fields(
            workspace_id,
            metadata={
                **record.metadata,
                "bootstrap_completed": True,
                "bootstrap_query": _truncate(user_input, 200),
            },
        )

    def update_fields(self, workspace_id: str, **fields: Any) -> TaskWorkspaceRecord:
        allowed = {"title", "goal", "user_input", "status", "session_key", "metadata"}

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for key, value in fields.items():
                if key not in allowed:
                    continue
                if key == "metadata":
                    if isinstance(value, dict):
                        record.metadata = dict(value)
                    continue
                if value is not None:
                    setattr(record, key, value)
            return record

        return self.store.update(workspace_id, _mutate)

    def discover_context_refs(self, workspace_id: str, query: str, limit: int = 4) -> TaskWorkspaceRecord:
        self._discover_asset_contexts(workspace_id, query, limit=limit)
        self._discover_run_contexts(workspace_id, query, limit=limit)
        self._discover_memory_contexts(workspace_id, query, limit=limit)
        return self.get(workspace_id) or self.store.get(workspace_id)  # pragma: no cover

    def add_context_ref(
        self,
        workspace_id: str,
        *,
        kind: str,
        ref_id: str,
        status: str = "recommended",
        title: str | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for existing in record.context_refs:
                if existing.kind == kind and existing.ref_id == ref_id:
                    existing.status = status  # type: ignore[assignment]
                    existing.title = title if title is not None else existing.title
                    existing.description = (
                        description if description is not None else existing.description
                    )
                    if metadata is not None:
                        existing.metadata = dict(metadata)
                    existing.updated_at = now
                    return record
            record.context_refs.append(
                ContextRef(
                    id=_new_ref_id("ctx"),
                    kind=kind,  # type: ignore[arg-type]
                    ref_id=ref_id,
                    status=status,  # type: ignore[arg-type]
                    title=title,
                    description=description,
                    metadata=dict(metadata or {}),
                    created_at=now,
                    updated_at=now,
                )
            )
            return record

        updated = self.store.update(workspace_id, _mutate)
        if kind == "asset" and status == "confirmed":
            self._maybe_add_meeting_todos(updated.id, title=title, description=description, metadata=metadata)
        return updated

    def list_context_refs(
        self,
        workspace_id: str,
        *,
        status: str | None = None,
        enrich: bool = False,
    ) -> list[dict[str, Any]]:
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        refs = []
        for ref in record.context_refs:
            if status and ref.status != status:
                continue
            data = ref.to_dict()
            if enrich:
                data["resolved"] = self._resolve_context_ref(ref)
            refs.append(data)
        return refs

    def set_context_status(
        self,
        workspace_id: str,
        context_ref_id: str,
        status: str,
    ) -> TaskWorkspaceRecord:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for ref in record.context_refs:
                if ref.id == context_ref_id:
                    ref.status = status  # type: ignore[assignment]
                    ref.updated_at = utc_now()
                    return record
            raise KeyError(context_ref_id)

        return self.store.update(workspace_id, _mutate)

    def batch_set_context_status(
        self,
        workspace_id: str,
        context_ref_ids: list[str],
        *,
        status: str,
    ) -> TaskWorkspaceRecord:
        wanted = {item for item in context_ref_ids if item}

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            found: set[str] = set()
            now = utc_now()
            for ref in record.context_refs:
                if ref.id not in wanted:
                    continue
                ref.status = status  # type: ignore[assignment]
                ref.updated_at = now
                found.add(ref.id)
            if wanted - found:
                raise KeyError(",".join(sorted(wanted - found)))
            return record

        return self.store.update(workspace_id, _mutate)

    def add_run(self, workspace_id: str, run_id: str) -> TaskWorkspaceRecord:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if run_id not in record.run_ids:
                record.run_ids.append(run_id)
            return record

        return self.store.update(workspace_id, _mutate)

    def build_context_snapshot(self, workspace_id: str) -> list[dict[str, Any]]:
        record = self.get(workspace_id)
        if record is None:
            return []
        return [
            {
                "id": ref.id,
                "kind": ref.kind,
                "ref_id": ref.ref_id,
                "title": ref.title,
                "description": ref.description,
                "metadata": dict(ref.metadata),
            }
            for ref in record.context_refs
            if ref.status == "confirmed"
        ]

    def set_execution_plan(
        self,
        workspace_id: str,
        plan: dict[str, Any],
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            record.execution_plan = dict(plan)
            preserved = [todo for todo in record.todos if todo.source != "execution_plan"]
            plan_todos: list[TodoItem] = []
            raw_steps = plan.get("steps")
            if isinstance(raw_steps, list):
                for step in raw_steps:
                    if not isinstance(step, dict):
                        continue
                    step_id = _clean_text(step.get("id"), _new_ref_id("step"))
                    title = _clean_text(step.get("expected_output") or step.get("name"), step_id)
                    plan_todos.append(
                        TodoItem(
                            id=f"todo_{step_id}",
                            title=title,
                            status="pending",
                            source="execution_plan",
                            metadata={
                                "step_id": step_id,
                                "kind": step.get("kind"),
                                "name": step.get("name"),
                            },
                            created_at=now,
                            updated_at=now,
                        )
                    )
            record.todos = preserved + self._dedupe_todos(plan_todos)
            return record

        return self.store.update(workspace_id, _mutate)

    def add_todo(
        self,
        workspace_id: str,
        *,
        title: str,
        status: str = "pending",
        source: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            candidate = TodoItem(
                id=_new_ref_id("todo"),
                title=_clean_text(title, "Untitled todo"),
                status=status,  # type: ignore[arg-type]
                source=source,
                metadata=dict(metadata or {}),
                created_at=now,
                updated_at=now,
            )
            if self._has_duplicate_todo(record.todos, candidate):
                return record
            record.todos.append(candidate)
            return record

        return self.store.update(workspace_id, _mutate)

    def add_todos_from_text(self, workspace_id: str, text: str, *, source: str) -> TaskWorkspaceRecord:
        candidates = self._extract_todo_candidates(text)
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        for item in candidates:
            self.add_todo(
                workspace_id,
                title=item,
                source=source,
                metadata={"extracted": True},
            )
        return self.get(workspace_id) or record

    def update_todo(self, workspace_id: str, todo_id: str, **fields: Any) -> TaskWorkspaceRecord:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for todo in record.todos:
                if todo.id != todo_id:
                    continue
                if "title" in fields and fields["title"] is not None:
                    todo.title = _clean_text(fields["title"], todo.title)
                if "status" in fields and fields["status"] is not None:
                    todo.status = fields["status"]
                if "metadata" in fields and isinstance(fields["metadata"], dict):
                    todo.metadata = dict(fields["metadata"])
                todo.updated_at = utc_now()
                return record
            raise KeyError(todo_id)

        return self.store.update(workspace_id, _mutate)

    def add_result_ref(
        self,
        workspace_id: str,
        *,
        kind: str,
        ref_id: str,
        title: str | None = None,
        description: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if any(ref.kind == kind and ref.ref_id == ref_id for ref in record.result_refs):
                return record
            record.result_refs.append(
                ResultRef(
                    id=_new_ref_id("res"),
                    kind=kind,
                    ref_id=ref_id,
                    title=title,
                    description=description,
                    metadata=dict(metadata or {}),
                    created_at=now,
                )
            )
            return record

        return self.store.update(workspace_id, _mutate)

    def record_result(
        self,
        workspace_id: str,
        *,
        run_id: str,
        content: str,
        user_input: str = "",
    ) -> TaskWorkspaceRecord:
        kind = self._classify_result_kind(user_input, content)
        title = {
            "summary": "Summary result",
            "report": "Report result",
            "email": "Email draft",
            "proposal": "Proposal draft",
            "note": "Notes",
            "draft": "Draft result",
        }.get(kind, "Run result")
        self.add_result_ref(
            workspace_id,
            kind=kind,
            ref_id=f"{run_id}:{kind}",
            title=title,
            description=_truncate(content, 500),
            metadata={"source_run_id": run_id},
        )
        self.add_result_ref(
            workspace_id,
            kind="run",
            ref_id=run_id,
            title="Run result",
            description=_truncate(content, 500),
            metadata={"source_run_id": run_id},
        )
        self.add_todos_from_text(workspace_id, content, source="result")
        return self.get(workspace_id) or self.store.get(workspace_id)  # pragma: no cover

    def build_confirmed_context_summary(self, workspace_id: str, limit: int = 20) -> str:
        record = self.get(workspace_id)
        if record is None:
            return ""
        lines: list[str] = []
        for ref in record.context_refs:
            if ref.status != "confirmed":
                continue
            fields = [f"kind={ref.kind}", f"ref_id={ref.ref_id}"]
            if ref.title:
                fields.append(f"title={ref.title}")
            if ref.description:
                fields.append(f"description={ref.description}")
            resolved = self._resolve_context_ref(ref)
            for key in ("asset_type", "path", "source", "snippet", "run_input", "run_output"):
                value = resolved.get(key)
                if value:
                    fields.append(f"{key}={_truncate(value, 160)}")
            lines.append("- " + "; ".join(fields))
            if len(lines) >= limit:
                break
        return "\n".join(lines)

    def build_execution_ledger(self, workspace_id: str) -> dict[str, Any]:
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        run_records = self._workspace_runs(workspace_id)
        result_by_run: dict[str, list[dict[str, Any]]] = {}
        for result in record.result_refs:
            source_run_id = str(result.metadata.get("source_run_id") or "")
            if source_run_id:
                result_by_run.setdefault(source_run_id, []).append(result.to_dict())

        runs = []
        for run in run_records:
            traces = self.trace_store.list_for_run(run.id) if self.trace_store is not None else []
            context_snapshot = next(
                (event.data.get("context_refs") for event in traces if event.type == "workspace_context_resolved"),
                [],
            )
            tool_names: list[str] = []
            skill_paths: list[str] = []
            for event in traces:
                if event.type == "tool_calls_planned":
                    for item in event.data.get("tool_calls") or []:
                        name = item.get("name")
                        if isinstance(name, str) and name not in tool_names:
                            tool_names.append(name)
                if event.type == "skill_read_planned":
                    arguments = event.data.get("arguments") or {}
                    path = arguments.get("path")
                    if isinstance(path, str) and path not in skill_paths:
                        skill_paths.append(path)
            runs.append(
                {
                    "run": run.to_dict(),
                    "context_refs": context_snapshot if isinstance(context_snapshot, list) else [],
                    "tools": tool_names,
                    "skills": skill_paths,
                    "trace": [self._trace_summary(event) for event in traces],
                    "results": result_by_run.get(run.id, []),
                }
            )

        return {
            "workspace": record.to_dict(),
            "confirmed_context_refs": self.list_context_refs(workspace_id, status="confirmed", enrich=True),
            "recommended_context_refs": self.list_context_refs(workspace_id, status="recommended", enrich=True),
            "runs": runs,
            "todos": [todo.to_dict() for todo in record.todos],
            "result_refs": [result.to_dict() for result in record.result_refs],
        }

    def _workspace_runs(self, workspace_id: str) -> list[Any]:
        if self.run_store is None:
            return []
        record = self.get(workspace_id)
        if record is None:
            return []
        run_ids = set(record.run_ids)
        records = []
        for run in self.run_store.list():
            if run.workspace_id == workspace_id or run.id in run_ids:
                records.append(run)
        records.sort(key=lambda item: item.created_at)
        return records

    def _resolve_context_ref(self, ref: ContextRef) -> dict[str, Any]:
        resolved = dict(ref.metadata)
        if ref.kind == "asset" and self.asset_service is not None:
            asset = self.asset_service.get(ref.ref_id)
            if asset:
                resolved.setdefault("asset_type", asset.get("type"))
                resolved.setdefault("path", asset.get("path"))
                resolved.setdefault("title", asset.get("title"))
                resolved.setdefault("description", asset.get("description"))
        elif ref.kind == "run" and self.run_store is not None:
            run = self.run_store.get(ref.ref_id)
            if run is not None:
                resolved.setdefault("run_input", run.input)
                resolved.setdefault("run_output", run.output)
        elif ref.kind == "memory":
            resolved.setdefault("source", ref.ref_id)
        return resolved

    def _discover_asset_contexts(self, workspace_id: str, query: str, *, limit: int) -> None:
        if self.asset_service is None:
            return
        matches = self.asset_service.search(query, limit=limit)
        if not matches:
            matches = self.asset_service.list(limit=limit)
        for asset in matches:
            metadata = dict(asset.get("metadata") or {})
            metadata.update(
                {
                    "candidate_source": "asset_search",
                    "search_score": asset.get("score", 0),
                    "path": asset.get("path"),
                    "asset_type": asset.get("type"),
                }
            )
            self.add_context_ref(
                workspace_id,
                kind="asset",
                ref_id=str(asset["id"]),
                status="recommended",
                title=_truncate(asset.get("title")),
                description=_truncate(asset.get("description") or asset.get("path")),
                metadata=metadata,
            )

    def _discover_run_contexts(self, workspace_id: str, query: str, *, limit: int) -> None:
        if self.run_store is None:
            return
        normalized_query = _normalize_key(query)
        if not normalized_query:
            return
        matches: list[tuple[int, Any]] = []
        for run in self.run_store.list():
            haystack = _normalize_key(f"{run.input} {run.output or ''}")
            score = self._text_overlap_score(normalized_query, haystack)
            if score <= 0:
                continue
            matches.append((score, run))
        if not matches:
            matches = [(1, run) for run in self.run_store.list()[:limit] if run.input or run.output]
        matches.sort(key=lambda item: (-item[0], item[1].created_at), reverse=False)
        for score, run in matches[:limit]:
            self.add_context_ref(
                workspace_id,
                kind="run",
                ref_id=run.id,
                status="recommended",
                title=_truncate(run.input, 100),
                description=_truncate(run.output or run.error or "", 180),
                metadata={
                    "candidate_source": "run_search",
                    "search_score": score,
                    "run_status": run.status,
                },
            )

    def _discover_memory_contexts(self, workspace_id: str, query: str, *, limit: int) -> None:
        if self.memory_store is None:
            return
        candidates = [
            (
                "memory:MEMORY.md",
                "Long-term memory",
                self.memory_store.read_memory(),
            ),
            (
                "memory:USER.md",
                "User preferences",
                self.memory_store.read_user(),
            ),
            (
                "memory:SOUL.md",
                "Assistant stance",
                self.memory_store.read_soul(),
            ),
        ]
        recent_entries = self.memory_store.read_unprocessed_history(
            since_cursor=max(0, self.memory_store.get_last_dream_cursor() - 20)
        )
        recent_text = "\n".join(
            str(item.get("content") or "") for item in recent_entries[-10:] if isinstance(item, dict)
        )
        candidates.append(("memory:history", "Recent history", recent_text))

        normalized_query = _normalize_key(query)
        matches: list[tuple[int, str, str, str]] = []
        for ref_id, title, content in candidates:
            haystack = _normalize_key(content)
            score = self._text_overlap_score(normalized_query, haystack)
            if score <= 0:
                continue
            matches.append((score, ref_id, title, content))
        if not matches:
            matches = [
                (1, ref_id, title, content)
                for ref_id, title, content in candidates
                if _clean_text(content)
            ]
        matches.sort(key=lambda item: item[0], reverse=True)
        for score, ref_id, title, content in matches[:limit]:
            self.add_context_ref(
                workspace_id,
                kind="memory",
                ref_id=ref_id,
                status="recommended",
                title=title,
                description=_truncate(content, 180),
                metadata={
                    "candidate_source": "memory_search",
                    "search_score": score,
                    "source": ref_id,
                    "snippet": _truncate(content, 240),
                },
            )

    @staticmethod
    def _text_overlap_score(query: str, haystack: str) -> int:
        if not query or not haystack:
            return 0
        score = 0
        if query in haystack:
            score += 8
        for token in query.split():
            if len(token) < 2:
                continue
            if token in haystack:
                score += 2
        return score

    @staticmethod
    def _extract_todo_candidates(text: str) -> list[str]:
        candidates: list[str] = []
        for line in str(text or "").splitlines():
            match = _TODO_LINE_RE.match(line)
            if match:
                candidates.append(_clean_text(match.group(1)))
                continue
            inline = _TODO_INLINE_RE.search(line)
            if inline:
                candidates.append(_clean_text(inline.group(1)))
        seen: set[str] = set()
        deduped: list[str] = []
        for candidate in candidates:
            key = _normalize_key(candidate)
            if not key or key in seen:
                continue
            seen.add(key)
            deduped.append(candidate)
        return deduped[:20]

    @staticmethod
    def _dedupe_todos(todos: list[TodoItem]) -> list[TodoItem]:
        seen: set[tuple[str, str]] = set()
        result: list[TodoItem] = []
        for todo in todos:
            key = (_normalize_key(todo.title), str(todo.source or ""))
            if key in seen:
                continue
            seen.add(key)
            result.append(todo)
        return result

    @staticmethod
    def _has_duplicate_todo(existing: list[TodoItem], candidate: TodoItem) -> bool:
        candidate_key = (_normalize_key(candidate.title), str(candidate.source or ""))
        return any((_normalize_key(todo.title), str(todo.source or "")) == candidate_key for todo in existing)

    def _maybe_add_meeting_todos(
        self,
        workspace_id: str,
        *,
        title: str | None,
        description: str | None,
        metadata: dict[str, Any] | None,
    ) -> None:
        title_text = _clean_text(title).lower()
        description_text = _clean_text(description)
        if "meeting" not in title_text and "会议" not in title_text:
            return
        text = description_text or str((metadata or {}).get("snippet") or "")
        if text:
            self.add_todos_from_text(workspace_id, text, source="meeting")

    @staticmethod
    def _classify_result_kind(user_input: str, content: str) -> str:
        user_text = str(user_input or "").lower()
        content_text = str(content or "").lower()
        for kind, patterns in _RESULT_KIND_PATTERNS:
            if any(pattern in user_text for pattern in patterns):
                return kind
        for kind, patterns in _RESULT_KIND_PATTERNS:
            if any(pattern in content_text for pattern in patterns):
                return kind
        return "draft"

    @staticmethod
    def _trace_summary(event: TraceEvent) -> dict[str, Any]:
        return {
            "id": event.id,
            "type": event.type,
            "timestamp": event.timestamp,
            "data": event.data,
        }
