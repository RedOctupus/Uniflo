"""Service layer for task workspaces."""

from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path
from typing import TYPE_CHECKING, Any

from loguru import logger

from uniflo.providers.base import LLMResponse

if TYPE_CHECKING:
    from uniflo.providers.base import LLMProvider

from uniflo.agent.memory import MemoryStore
from uniflo.assets.service import AssetService
from uniflo.library.service import LibraryService
from uniflo.assets.store import AssetStore
from uniflo.runs.models import RunRecord
from uniflo.runs.service import RunStore
from uniflo.trace.store import TraceEvent, TraceStore
from uniflo.workspaces.models import ContextRef, ResultRef, TaskWorkspaceRecord, TodoItem
from uniflo.workspaces.store import (
    TaskWorkspaceStore,
    _norm_undo_compare,
    _strip_undo_from_snapshot,
    utc_now,
)
from uniflo.workflows.service import WorkflowService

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
_STOP_WORDS = frozenset({
    "的", "了", "是", "在", "我", "有", "和", "就", "不", "人", "都",
    "一", "一个", "上", "也", "很", "到", "说", "要", "去", "你",
    "会", "着", "没有", "看", "好", "自己", "这", "他", "她", "它",
    "们", "那", "什么", "这个", "那个", "关于", "怎么", "怎么样",
    "如何", "为什么", "哪", "哪个", "哪些", "能否", "可以", "能",
    "帮", "帮我", "请", "麻烦", "希望", "需要", "最近", "现在",
    "今天", "明天", "昨天", "这里", "那里", "哪个", "哪些",
    "the", "a", "an", "is", "are", "was", "were", "be", "been",
    "being", "have", "has", "had", "do", "does", "did", "will",
    "would", "could", "should", "may", "might", "shall", "can",
    "to", "of", "in", "for", "on", "with", "at", "by", "from",
    "as", "into", "through", "during", "before", "after", "above",
    "below", "between", "out", "off", "over", "under", "again",
    "further", "then", "once", "here", "there", "when", "where",
    "why", "how", "all", "each", "few", "more", "most", "other",
    "some", "such", "no", "nor", "not", "only", "own", "same",
    "so", "than", "too", "very", "just", "because", "but", "and",
    "or", "if", "about", "me", "my", "your", "his", "her", "its",
    "our", "their", "this", "that", "these", "those", "what",
    "which", "who", "whom", "i", "you", "he", "she", "we", "they",
})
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
_STEP_TERM_RE = re.compile(r"[\u4e00-\u9fff]{2,}|[a-zA-Z][a-zA-Z0-9._/-]{2,}")

# LLM plans: models often wrap JSON in ``` fences or put it only in a reasoning channel.
_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*\n?(.*?)```", re.DOTALL | re.IGNORECASE)


def _candidate_texts_for_workspace_plan_json(*blobs: str | None) -> list[str]:
    """Collect text slices to try `raw_decode` on (fenced bodies first)."""
    texts: list[str] = []
    seen: set[str] = set()

    def _add(s: str) -> None:
        t = s.strip()
        if len(t) < 2 or t in seen:
            return
        seen.add(t)
        texts.append(t)

    for blob in blobs:
        if not blob:
            continue
        outer = blob.strip()
        if not outer:
            continue
        for m in _JSON_FENCE_RE.finditer(outer):
            _add(m.group(1))
        _add(outer)
    return texts


def _decode_first_json_dict(candidates: list[str]) -> dict[str, Any] | None:
    decoder = json.JSONDecoder()
    for text in candidates:
        start = text.find("{")
        if start == -1:
            continue
        try:
            obj, _ = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj
    return None


def _messages_slice_since_last_user(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    last_idx: int | None = None
    for i, msg in enumerate(messages):
        if isinstance(msg, dict) and msg.get("role") == "user":
            last_idx = i
    if last_idx is None:
        return messages
    return messages[last_idx:]


def _message_text_chunks(message: dict[str, Any]) -> list[str]:
    raw = message.get("content")
    out: list[str] = []
    if isinstance(raw, str) and raw.strip():
        out.append(raw)
    elif isinstance(raw, list):
        for block in raw:
            if isinstance(block, dict) and block.get("type") == "text":
                t = block.get("text")
                if isinstance(t, str) and t.strip():
                    out.append(t)
    return out


def _tool_call_name_map(assistant_msg: dict[str, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    calls = assistant_msg.get("tool_calls")
    if not isinstance(calls, list):
        return out
    for tc in calls:
        if not isinstance(tc, dict):
            continue
        tid = str(tc.get("id") or "").strip()
        if not tid:
            continue
        fn = tc.get("function")
        name = ""
        if isinstance(fn, dict):
            name = str(fn.get("name") or "")
        elif isinstance(tc.get("name"), str):
            name = str(tc.get("name") or "")
        if name:
            out[tid] = name
    return out


def _collect_tool_turns(messages: list[dict[str, Any]]) -> list[tuple[str, str]]:
    """Pair assistant.tool_calls blocks with trailing tool payloads (same order conventions as runner)."""
    pairs: list[tuple[str, str]] = []
    i = 0
    while i < len(messages):
        msg = messages[i]
        if not isinstance(msg, dict) or msg.get("role") != "assistant":
            i += 1
            continue
        tcalls = msg.get("tool_calls")
        if isinstance(tcalls, list) and tcalls:
            by_id = _tool_call_name_map(msg)
            j = i + 1
            while j < len(messages):
                follow = messages[j]
                if not isinstance(follow, dict):
                    break
                if follow.get("role") != "tool":
                    break
                tid_raw = follow.get("tool_call_id") or ""
                tid = str(tid_raw).strip()
                nm = ""
                if tid and tid in by_id:
                    nm = by_id[tid]
                nm = nm or str(follow.get("name") or "").strip()
                blobs = _message_text_chunks(follow)
                body = ("\n".join(blobs)).strip()
                pairs.append((nm, body))
                j += 1
            i = j
            continue
        i += 1
    return pairs


def _tool_output_seems_failure(content: str) -> bool:
    c = content.strip()
    if not c:
        return True
    low = c.lower()
    if c.startswith("Error:") or c.startswith("ERROR:"):
        return True
    if low.startswith("error:"):
        return True
    lines = low.split("\n")
    head = lines[0] if lines else low
    if head.startswith("error ") or ("error reading" in low[:280] if len(low) > 280 else "error reading" in low):
        return True
    if "cannot schedule" in low and "cron" in low:
        return True
    return False


def _tool_shows_delivery_mutation(name: str, content: str) -> bool:
    if _tool_output_seems_failure(content):
        return False
    n = name.lower().strip()
    if n == "cron" and "Created job" in content:
        return True
    if n in {"write_file", "upload_file"} and "Successfully wrote" in content:
        return True
    if n == "edit_file" and ("Successfully edited" in content or "Successfully created" in content):
        return True
    if n == "write_chinese_document" and ("OK: wrote" in content or content.startswith("OK: wrote")):
        return True
    if n == "file_manage" and (
        "OK copy:" in content
        or "OK move ->" in content
        or "Created directory:" in content
        or content.startswith("dir:")
        or content.startswith("file:")
    ):
        return True
    return False


def _assistant_tool_args_concat(messages: list[dict[str, Any]]) -> str:
    blobs: list[str] = []
    for msg in messages:
        if not isinstance(msg, dict) or msg.get("role") != "assistant":
            continue
        tc = msg.get("tool_calls")
        if not isinstance(tc, list):
            continue
        for item in tc:
            if isinstance(item, dict):
                blobs.append(json.dumps(item, ensure_ascii=False))
    return "\n".join(blobs)


def _step_text_blob(step: dict[str, Any]) -> str:
    parts = [
        str(step.get("name") or ""),
        str(step.get("description") or ""),
        str(step.get("expected_output") or ""),
        str(step.get("input") or ""),
    ]
    for c in step.get("checklist") or []:
        if isinstance(c, dict) and c.get("title"):
            parts.append(str(c.get("title")))
    return "\n".join(p for p in parts if str(p).strip())


def _execution_plan_terms(step_blob: str) -> list[str]:
    raw = step_blob or ""
    terms: list[str] = list(_STEP_TERM_RE.findall(raw))
    compact = "".join(raw.split())
    for seg in re.findall(r"[\u4e00-\u9fff]{6,}", compact):
        span = max(4, len(seg) // 5)
        for window in (4, 5, 6):
            if len(seg) < window:
                continue
            for i in range(0, len(seg) - window + 1, span):
                terms.append(seg[i : i + window])
    seen: set[str] = set()
    uniq: list[str] = []
    for t in terms:
        normalized = t.lower() if not any("\u4e00" <= ch <= "\u9fff" for ch in t) else t
        if len(normalized) < 2 or normalized in seen:
            continue
        seen.add(normalized)
        uniq.append(t)
        if len(uniq) >= 64:
            break
    return uniq


def _mentions_scheduler_context(step_blob: str) -> bool:
    b = step_blob.lower()
    compact = re.sub(r"\s+", "", step_blob)
    if any(x in b for x in ("cron", "schedule", "crontab", "every_seconds", "status.md")):
        return True
    return any(x in compact for x in ("定时", "周期", "计划任务", "调度", "轮询", "三分钟", "3分钟", "github"))


def _mentions_file_context(step_blob: str) -> bool:
    b = step_blob.lower()
    compact = re.sub(r"\s+", "", step_blob)
    if any(x in b for x in (".md", ".docx", ".txt", "mkdir", "move", "copy", "write")):
        return True
    return any(
        x in compact
        for x in ("文件", "文档", "目录", "整理", "分类", "产出", "写入", "移动", "资料", "总结", "汇总")
    )


def _term_hits(terms: list[str], haystack: str) -> int:
    if not haystack or not terms:
        return 0
    hits = 0
    for t in terms:
        if len(t) < 2:
            continue
        if t in haystack:
            hits += 1
    return hits


def _looks_like_organization_step(step_blob: str) -> bool:
    compact = re.sub(r"\s+", "", step_blob)
    return any(k in compact for k in ("整理", "分类", "移动", "归档", "目录结构", "目录"))


def _step_likely_done_from_transcript(
    step: dict[str, Any],
    *,
    tool_pairs: list[tuple[str, str]],
    tool_corpus: str,
    full_corpus: str,
) -> bool:
    step_blob = _step_text_blob(step)
    terms = _execution_plan_terms(step_blob)
    any_mutation = any(_tool_shows_delivery_mutation(n, b) for n, b in tool_pairs)
    if not any_mutation:
        return False

    cron_ok = any(
        _tool_shows_delivery_mutation(n, b) and n.lower() == "cron" for n, b in tool_pairs
    )
    file_ok = any(
        _tool_shows_delivery_mutation(n, b) and n.lower() != "cron" for n, b in tool_pairs
    )

    if (
        file_ok
        and _looks_like_organization_step(step_blob)
        and (
            "OK move" in tool_corpus
            or "OK copy:" in tool_corpus
            or "Created directory:" in tool_corpus
        )
    ):
        return True

    if cron_ok and _mentions_scheduler_context(step_blob):
        return True

    if file_ok and _mentions_file_context(step_blob):
        hits_tool = _term_hits(terms, tool_corpus)
        hits_full = _term_hits(terms, full_corpus)
        denom = max(len(terms), 1)
        need_tool = max(2, int(0.34 * denom) + (1 if denom > 10 else 0))
        if hits_tool >= need_tool:
            return True
        if hits_full >= max(need_tool, 3):
            return True
        if denom <= 4 and (hits_tool >= 1 or hits_full >= 2):
            return True

    if file_ok and not _mentions_scheduler_context(step_blob):
        hits_tool = _term_hits(terms, tool_corpus)
        hits_full = _term_hits(terms, full_corpus)
        denom = max(len(terms), 1)
        if hits_tool >= max(3, int(0.45 * denom)):
            return True
        if hits_full >= max(4, int(0.5 * denom)):
            return True

    return False


def _todo_status_is_done(raw: Any) -> bool:
    return str(raw or "").lower() in ("done", "completed", "success")


def _clip_text_for_llm_plan(text: str, limit: int) -> str:
    t = text.strip()
    if len(t) <= limit:
        return t
    return t[: max(0, limit - 24)].rstrip() + "\n…（已截断，后文略）"


def _execution_plan_dict_from_llm_response(response: Any) -> dict[str, Any] | None:
    raw_content = response.content or ""
    raw_reasoning = getattr(response, "reasoning_content", None) or ""
    logger.debug(
        "generate_plan raw LLM response (content/reasoning): {} / {}",
        raw_content[:800],
        (raw_reasoning[:800] if raw_reasoning else ""),
    )
    candidates = _candidate_texts_for_workspace_plan_json(raw_content, raw_reasoning)
    if not candidates:
        return None
    return _decode_first_json_dict(candidates)


_GENERATE_PLAN_SYSTEM = (
    "你是任务执行计划生成器。你的唯一输出必须是一个 JSON 对象：从字符 { 开始，到与之匹配的 } 结束。\n"
    "禁止输出：markdown、代码围栏、开场白、复述用户全文、「任务分解」「步骤」等叙述性标题后再跟编号列表、"
    "以及任何位于 JSON 之外的解释性文字。若需拆解步骤，只能用 JSON 里的 steps 数组表达。\n"
    "输出违反以上任一条都会导致解析失败。"
)

# Metadata flag: freshly auto-created workspaces await one server-side LLM short title pass.
PENDING_LLM_WORKSPACE_TITLE_KEY = "pending_llm_title"


def _sanitize_ai_short_title(raw: str) -> str | None:
    """Align with web sanitizeAiShortListTitle: single-line short list title."""
    if not isinstance(raw, str):
        return None
    s = " ".join(raw.strip().split())
    s = re.sub(r'^[\"「『\s]+|[\"』」\s]+$', "", s).strip()
    s = re.sub(r"^(标题|主题|会话|题目|任务)[：:\s]+", "", s, flags=re.IGNORECASE).strip()
    parts = str(s).splitlines()
    line = parts[0].strip() if parts else ""
    s = line or s
    if len(s) > 48:
        s = f"{s[:45]}…"
    if len(s) < 2:
        return None
    return s


def _workspace_title_transcript_for_llm(record: TaskWorkspaceRecord) -> str:
    """Match web buildWorkspaceTitleTranscript semantics (sans ledger-side runs excerpt)."""
    chunks: list[str] = []
    g = _clean_text(record.goal).strip()
    u = _clean_text(record.user_input).strip()
    if g:
        chunks.append(f"【任务目标】\n{g}")
    if u and u != g:
        chunks.append(f"【用户输入】\n{u}")
    raw_steps = (
        record.execution_plan.get("steps")
        if isinstance(record.execution_plan, dict)
        else None
    )
    if isinstance(raw_steps, list) and raw_steps:
        lines: list[str] = []
        for i, st in enumerate(raw_steps[:24]):
            if not isinstance(st, dict):
                continue
            name = str(st.get("name") or st.get("id") or "").strip() or f"步骤{i + 1}"
            eo_raw = str(st.get("expected_output") or "").strip()
            eo = eo_raw[:200] + ("…" if len(eo_raw) > 200 else "")
            lines.append(f"- {name}（{eo}）" if eo else f"- {name}")
        if lines:
            chunks.append(f"【执行计划】\n" + "\n".join(lines))
    todo_lines: list[str] = []
    for todo in record.todos[:32]:
        t = str(getattr(todo, "title", "") or "").strip()
        if len(t) > 1:
            todo_lines.append(f"- {t}")
    if todo_lines:
        chunks.append(f"【待办】\n" + "\n".join(todo_lines))
    return ("\n\n".join(chunks))[:8000]


def _new_ref_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _clean_text(value: Any, fallback: str = "") -> str:
    text = " ".join(str(value or "").split())
    return text or fallback


_RESULT_PREVIEW_LINE_LIMIT = 96

_ENUM_AFTER_COLON = re.compile(
    r"^\s*(?:"
    r"\d{1,2}[.．、:：]\s*|"
    r"\(\s*\d{1,3}\s*\)\s*|"
    r"（\s*\d{1,3}\s*）\s*|"
    r"\[\s*\d{1,3}\s*\]\s+"
    r")"
)


def _compact_result_heading_line(text: Any, *, limit: int = _RESULT_PREVIEW_LINE_LIMIT) -> str:
    """Aggressive single-line headline for overview cards (enumerated lists, long preamble)."""
    h = " ".join(str(text or "").strip().split())
    if not h:
        return ""
    h = re.sub(r"^#+\s*", "", h)
    for sep in ("：", ":"):
        idx = h.find(sep)
        if idx < 16:
            continue
        rest = h[idx + len(sep) :]
        if _ENUM_AFTER_COLON.match(rest or ""):
            h = h[:idx].strip().strip("，,；;:")
            break
    for token in (" （", " (", "（"):
        ix = h.find(token)
        if ix >= 14:
            h = h[:ix].strip().strip("，,；;:")
            break
    else:
        p = h.find("(", 14)
        if p >= 14:
            h = h[:p].strip().strip("，,；;:")
    return _truncate(h, limit)


def _truncate(value: Any, limit: int = 240) -> str:
    text = _clean_text(value)
    if len(text) <= limit:
        return text
    return text[: limit - 3].rstrip() + "..."


def _result_title_from_content(content: Any, *, limit: int = _RESULT_PREVIEW_LINE_LIMIT) -> str:
    """One-line preview for workspace result list (assistant final reply)."""
    raw = str(content or "").strip()
    if not raw:
        return "执行产出"
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    head = lines[0] if lines else raw
    line = _compact_result_heading_line(head, limit=limit)
    return line or "执行产出"


def _truncate_raw(text: str, limit: int) -> str:
    """Truncate without collapsing whitespace (keeps assistant reply structure)."""
    s = str(text or "").strip()
    if len(s) <= limit:
        return s
    return s[: limit - 3].rstrip() + "..."


def _run_workspace_context_caption(run: RunRecord) -> tuple[str, str]:
    """(title, description) for kind=run workspace context — same spirit as result_refs (结论/交付物)."""
    rid = str(run.id or "").strip()
    user_in = str(run.input or "").strip()
    body = str(run.output or run.error or "").strip()
    if body:
        return _result_title_from_content(body), _truncate(body, 500)
    headline = _truncate(user_in, 100) or rid or "运行记录"
    return headline, ""


_RESULT_SUMMARY_LLM_INPUT_CAP = 14_000
_RESULT_SUMMARY_LLM_MAX_OUT = _RESULT_PREVIEW_LINE_LIMIT

# Thresholds: short single-line replies use heuristic title only (no extra model call).


def _should_llm_summarize_workspace_result(content: str) -> bool:
    text = str(content or "").strip()
    if len(text) < 80:
        return False
    if any(ch in text for ch in ("\n", "\r")):
        return True
    return len(text) > 220


def _sanitize_llm_result_title(raw: Any) -> str:
    prefix_strip = ("摘要：", "总结：", "标题：", "summary:", "result:", "title:")
    text = _clean_text(raw).strip().strip("\"'”“")
    changed = True
    while changed and text:
        changed = False
        low = text.lower()
        for p in prefix_strip:
            if low.startswith(p.lower()):
                text = text[len(p) :].strip().strip("\"'”“")
                changed = True
                break
    return _compact_result_heading_line(text, limit=_RESULT_PREVIEW_LINE_LIMIT)


async def maybe_llm_workspace_result_title(
    agent_loop: Any | None,
    *,
    content: str,
    user_input: str,
) -> str | None:
    """Return a one-line workspace result title via the runtime LLM; None to use heuristic."""
    env = os.environ.get("UNIFLO_WORKSPACE_RESULT_LLM_SUMMARY", "1").strip().lower()
    if env in {"0", "false", "no", "off"}:
        return None
    if not _should_llm_summarize_workspace_result(content):
        return None
    if agent_loop is None:
        return None

    consolidator = getattr(agent_loop, "consolidator", None)
    if consolidator is None:
        return None

    provider = getattr(consolidator, "provider", None)
    model = getattr(consolidator, "model", None)
    if provider is None or not model:
        return None

    excerpt = _truncate_raw(str(content or ""), _RESULT_SUMMARY_LLM_INPUT_CAP)
    uin_excerpt = _truncate_raw(str(user_input or ""), 800)
    sys_msg = (
        "你是任务结果摘要助手。根据「助手对用户任务的最终答复」写出一条用于工作区列表的标题。\n"
        "硬性要求：\n"
        "- 只输出一行纯文本；不要使用引号；不要前缀如「摘要：」「总结：」；不要使用 Markdown。\n"
        "- 语种与任务一致（用户用中文则中文为主）。\n"
        "- 约 20–120 个中文字符或英文等价长度；说清楚交付物、结论或可验证结果。\n"
        "- 不得编造正文中没有的信息。"
    )
    user_blob_parts: list[str] = []
    if uin_excerpt.strip():
        user_blob_parts.append(f"【用户任务/问题】\n{uin_excerpt.strip()}")
    user_blob_parts.append(f"【助手最终答复】\n{excerpt.strip()}")

    try:
        response = await provider.chat_with_retry(
            [{"role": "system", "content": sys_msg}, {"role": "user", "content": "\n\n".join(user_blob_parts)}],
            tools=None,
            model=model,
            max_tokens=256,
            temperature=0.2,
        )
    except Exception:
        logger.exception("workspace result LLM summary failed")
        return None

    if not isinstance(response, LLMResponse) or getattr(response, "finish_reason", None) == "error":
        return None
    line = _sanitize_llm_result_title(response.content or "")
    return line or None


def _assistant_reply_text(value: Any) -> str:
    """Normalize ``process_direct`` return value to assistant text (keeps newlines)."""
    if value is None:
        return ""
    if hasattr(value, "content"):
        return str(getattr(value, "content") or "").strip()
    return str(value).strip()


def _normalize_checklist(raw: Any) -> list[dict[str, Any]]:
    """Normalize per-step checklist items to {id, title, done}."""
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for idx, item in enumerate(raw):
        if isinstance(item, str):
            title = _clean_text(item, f"细项 {idx + 1}")
            if not title:
                continue
            out.append({"id": _new_ref_id("chk"), "title": title, "done": False})
        elif isinstance(item, dict):
            tid = _clean_text(item.get("id"), _new_ref_id("chk"))
            title = _clean_text(item.get("title") or item.get("text"), f"细项 {idx + 1}")
            if not title:
                continue
            out.append({"id": tid, "title": title, "done": bool(item.get("done"))})
    return out


def _normalize_key(value: str) -> str:
    tokens = [token for token in _WORD_SPLIT_RE.split(value.lower()) if token]
    return " ".join(tokens)


def build_user_turns_match_query_from_messages(
    messages: list[dict[str, Any]],
    *,
    pending_user_text: str = "",
    max_user_turns: int = 8,
    max_chars: int = 2800,
) -> str:
    """Collect recent user texts for task-workspace similarity (survives auto-compact).

    Uses the full persisted ``session.messages`` tail, not ``Session.get_history`` (which
    omits consolidated prefix and would drop early entities such as project names).
    """
    chunks: list[str] = []
    for msg in reversed(messages):
        if not isinstance(msg, dict) or msg.get("role") != "user":
            continue
        raw = msg.get("content")
        if not isinstance(raw, str):
            continue
        t = _clean_text(raw)
        if t:
            chunks.append(t)
        if len(chunks) >= max_user_turns:
            break
    chunks.reverse()
    pend = _clean_text(pending_user_text)
    if pend and (not chunks or chunks[-1] != pend):
        chunks.append(pend)
    merged = "\n".join(chunks)
    if len(merged) > max_chars:
        merged = merged[-max_chars:]
    return merged


def _looks_like_lightweight_info_query(user_input: str) -> bool:
    """单轮轻量信息向请求：资讯摘要、天气/实况问答等——不应自动新建任务工作区（含「任务工作区模式」下除全文阈值外的放宽逻辑）。"""
    t = _clean_text(user_input)
    if len(t) > 140:
        return False
    # 单笔天气/路况类实况问答：与「资讯+总结」不同，不要求出现「总结/聊聊」等词。
    if len(t) <= 56:
        weather_kw = (
            "天气",
            "气温",
            "温度",
            "下雨",
            "下雪",
            "降雨",
            "台风",
            "雾霾",
            "空气指数",
            "空气质量",
            "预报",
        )
        ask_kw = ("怎么样", "如何", "多少度", "冷不冷", "热不热", "下不下", "会不会下")
        if any(k in t for k in weather_kw) and any(k in t for k in ask_kw):
            return True
        low_inf = t.lower()
        if len(t) < 90 and "weather" in low_inf and any(
            ph in low_inf for ph in ("how", "today", "forecast", "like", "temperature")
        ):
            return True

    if any(
        x in t
        for x in (
            "多步",
            "工作流",
            "workflow",
            "分步骤",
            "第一步",
            "第二步",
            "拆成",
            "拆解",
            "roadmap",
        )
    ):
        return False
    if any(
        x in t
        for x in (
            "方案",
            "计划书",
            "项目书",
            "招标",
            "合同",
            "架构设计",
            "重构",
            "迁移方案",
            "技术选型",
        )
    ):
        return False
    info_kw = (
        "新闻",
        "资讯",
        "早报",
        "热搜",
        "头条",
        "行业动态",
        "业内",
        "本轮",
        "今天",
        "今日",
        "昨天",
        "近日",
        "最近",
        "最新",
    )
    want_kw = (
        "总结",
        "汇总",
        "梳理",
        "简报",
        "概述",
        "摘要",
        "讲讲",
        "聊聊",
        "介绍一下",
        "简单说说",
        "有哪些",
    )
    if any(k in t for k in info_kw) and any(k in t for k in want_kw):
        return True
    low = t.lower()
    if len(t) < 100 and any(k in low for k in ("news digest", "headlines", "today in ai", "ai news")):
        return True
    return False


def _should_auto_workspace_relaxed(user_input: str, *, media_count: int = 0) -> bool:
    """任务工作区模式开启时的放宽门槛（仍会排除轻量资讯类）。"""
    if media_count > 0:
        return True
    return len(_clean_text(user_input)) >= 48


class TaskWorkspaceService:
    """Operations for complex-task workspaces."""

    def __init__(
        self,
        *,
        store: TaskWorkspaceStore,
        run_store: RunStore | None = None,
        asset_service: AssetService | None = None,
        library_service: LibraryService | None = None,
        memory_store: MemoryStore | None = None,
        trace_store: TraceStore | None = None,
        workflow_service: WorkflowService | None = None,
    ) -> None:
        self.store = store
        self.run_store = run_store
        self.asset_service = asset_service
        self.library_service = library_service
        self.memory_store = memory_store
        self.trace_store = trace_store
        self.workflow_service = workflow_service

    @classmethod
    def for_runtime_workspace(cls, workspace: Path) -> "TaskWorkspaceService":
        return cls(
            store=TaskWorkspaceStore(workspace / "workspaces" / "workspaces.json"),
            run_store=RunStore(workspace / "runs" / "runs.json"),
            asset_service=AssetService(AssetStore(workspace / "assets" / "assets.json")),
            library_service=LibraryService(),
            memory_store=MemoryStore(workspace),
            trace_store=TraceStore(workspace / "trace" / "events.jsonl"),
            workflow_service=WorkflowService.for_runtime_workspace(workspace),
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

    async def suggest_task_workspace_title_llm(
        self,
        transcript: str,
        provider: "LLMProvider",
    ) -> str | None:
        text = _clean_text(transcript).strip()
        if len(text) < 4:
            return None
        clipped = text[:8000]
        prompt = (
            "以下是一段「任务工作区」的概要信息（目标描述、执行计划、待办等）。请用 8～20 个字的简体中文概括该项任务的核心主题，"
            "作为任务列表与工作台标题。\n"
            "要求：只输出标题本身；不要引号、书名号、冒号、前缀（如「标题：」「任务：」）；不要换行；"
            "不要用「任务工作区」等空泛套话敷衍。\n\n---\n"
            f"{clipped}"
        )
        messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]
        try:
            response = await provider.chat_with_retry(
                messages=messages,
                tools=None,
                max_tokens=96,
                temperature=0.15,
                reasoning_effort=None,
            )
        except Exception:
            logger.exception("suggest_task_workspace_title_llm failed")
            return None
        if response.finish_reason == "error":
            return None
        raw = (response.content or "").strip()
        if not raw:
            reasoning = getattr(response, "reasoning_content", None)
            if reasoning:
                raw = str(reasoning).strip()
        return _sanitize_ai_short_title(raw)

    async def apply_pending_llm_workspace_title(
        self,
        workspace_id: str,
        provider: "LLMProvider | None",
    ) -> TaskWorkspaceRecord | None:
        record = self.get(workspace_id)
        if record is None or not record.metadata.get(PENDING_LLM_WORKSPACE_TITLE_KEY):
            return record
        meta_clear = dict(record.metadata)
        meta_clear.pop(PENDING_LLM_WORKSPACE_TITLE_KEY, None)
        transcript = _workspace_title_transcript_for_llm(record)
        if provider is None or len(transcript.strip()) < 8:
            try:
                return self.update_fields(workspace_id, metadata=meta_clear)
            except KeyError:
                return record
        try:
            suggested = await self.suggest_task_workspace_title_llm(transcript, provider)
            if suggested:
                try:
                    return self.update_fields(
                        workspace_id,
                        title=suggested,
                        metadata=meta_clear,
                        undo_label="AI 生成任务名称",
                    )
                except KeyError:
                    return record
            return self.update_fields(workspace_id, metadata=meta_clear)
        except KeyError:
            return record
        except Exception:
            logger.exception("apply_pending_llm_workspace_title failed for {}", workspace_id)
            try:
                return self.update_fields(workspace_id, metadata=meta_clear)
            except KeyError:
                return record

    def get(self, workspace_id: str) -> TaskWorkspaceRecord | None:
        return self.store.get(workspace_id)

    def list(self) -> list[TaskWorkspaceRecord]:
        return self.store.list()

    def delete(self, workspace_id: str) -> None:
        self.store.delete(workspace_id)

    def undo_last(self, workspace_id: str) -> TaskWorkspaceRecord:
        """Revert persisted workspace state using the local undo stack (see store)."""
        return self.store.undo(workspace_id)

    def list_undo_history(self, workspace_id: str) -> list[dict[str, Any]]:
        return self.store.undo_history_preview(workspace_id)

    def undo_to_steps(self, workspace_id: str, steps_back: int) -> TaskWorkspaceRecord:
        return self.store.undo_to_steps(workspace_id, steps_back)

    def find_active_by_session_key(self, session_key: str | None) -> TaskWorkspaceRecord | None:
        if not session_key:
            return None
        for record in self.list():
            if record.session_key == session_key and record.status in {"draft", "active"}:
                return record
        return None

    def find_similar_active_workspace(
        self, user_input: str, *, min_score: int = 6
    ) -> TaskWorkspaceRecord | None:
        query = _normalize_key(_clean_text(user_input))
        if not query or len(query) < 4:
            return None
        query_tokens = [t for t in query.split() if t not in _STOP_WORDS and len(t) >= 2]
        if not query_tokens:
            return None
        best: TaskWorkspaceRecord | None = None
        best_score = 0
        for record in self.list():
            if record.status not in {"draft", "active"}:
                continue
            if record.session_key:
                continue
            title_norm = _normalize_key(_clean_text(record.title))
            goal_norm = _normalize_key(_clean_text(record.goal))
            input_norm = _normalize_key(_clean_text(record.user_input))
            score = 0
            if query in title_norm:
                score += 10
            elif query in goal_norm:
                score += 6
            elif query in input_norm:
                score += 3
            for token in query_tokens:
                if token in title_norm:
                    score += 3
                elif token in goal_norm:
                    score += 2
                elif token in input_norm:
                    score += 1
            raw_l = _clean_text(user_input).lower()
            for m in re.finditer(r"[a-z][a-z0-9]{3,}", raw_l):
                frag = m.group(0)
                if frag in title_norm or frag in goal_norm or frag in input_norm:
                    score += 6
            if score > best_score and score >= min_score:
                best = record
                best_score = score
        return best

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
        force: bool = False,
        conversation_context: str | None = None,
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

        # 未开启「任务工作区模式」时：不根据长度/关键词启发式自动新建；仅会话已绑定或显式 id 可复用。
        if not force:
            return None

        if _looks_like_lightweight_info_query(user_input):
            return None

        strict = self.should_auto_workspace(user_input, media_count=media_count)
        relaxed = _should_auto_workspace_relaxed(user_input, media_count=media_count)
        if not strict and not relaxed:
            return None

        match_blob = _clean_text(conversation_context) if conversation_context else ""
        if not match_blob:
            match_blob = _clean_text(user_input)
        similar: TaskWorkspaceRecord | None = None
        if match_blob:
            similar = self.find_similar_active_workspace(match_blob)
        if similar is not None:
            self.bootstrap_workspace(similar.id, user_input)
            return similar

        title = _truncate(user_input, 80) or "Complex task"
        record = self.create(
            title=title,
            goal=user_input,
            user_input=user_input,
            status="draft",
            session_key=session_key,
        )
        self.bootstrap_workspace(record.id, user_input)
        fresh = self.get(record.id) or record
        return self.update_fields(
            fresh.id,
            metadata={**fresh.metadata, PENDING_LLM_WORKSPACE_TITLE_KEY: True},
        )

    def bootstrap_workspace(self, workspace_id: str, user_input: str) -> TaskWorkspaceRecord:
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        # Baseline context: always keep memory + in-workspace runs aligned (idempotent).
        self.ensure_default_memory_context_refs(workspace_id)
        self.sync_workspace_scoped_runs_as_confirmed_context(workspace_id)
        if record.metadata.get("bootstrap_completed"):
            return self.get(workspace_id) or record
        self.discover_context_refs(workspace_id, user_input)
        return self.update_fields(
            workspace_id,
            metadata={
                **record.metadata,
                "bootstrap_completed": True,
                "bootstrap_query": _truncate(user_input, 200),
            },
            undo_label="完成工作区引导",
        )

    def update_fields(self, workspace_id: str, **fields: Any) -> TaskWorkspaceRecord:
        allowed = {"title", "goal", "user_input", "status", "session_key", "metadata"}
        undo_label = fields.pop("undo_label", None)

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

        return self.store.update(workspace_id, _mutate, undo_label=undo_label if isinstance(undo_label, str) else None)

    def lock_root(self, workspace_id: str, root_id: str) -> TaskWorkspaceRecord:
        """Lock the workspace to a specific resource root directory."""
        return self.store.lock_root(workspace_id, root_id)

    def unlock_root(self, workspace_id: str) -> TaskWorkspaceRecord:
        """Unlock the workspace to allow changing resource root directory."""
        return self.store.unlock_root(workspace_id)

    def discover_context_refs(self, workspace_id: str, query: str, limit: int = 4) -> TaskWorkspaceRecord:
        self._discover_asset_contexts(workspace_id, query, limit=limit)
        self._discover_run_contexts(workspace_id, query, limit=limit)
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
        record_undo: bool = True,
        undo_label: str | None = "添加上下文引用",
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

        updated = self.store.update(
            workspace_id,
            _mutate,
            record_undo=record_undo,
            undo_label=undo_label,
        )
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

        return self.store.update(workspace_id, _mutate, undo_label="更新上下文状态")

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

        return self.store.update(workspace_id, _mutate, undo_label="批量更新上下文状态")

    def add_run(self, workspace_id: str, run_id: str) -> TaskWorkspaceRecord:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if run_id not in record.run_ids:
                record.run_ids.append(run_id)
            return record

        return self.store.update(workspace_id, _mutate, undo_label="关联运行记录")

    @staticmethod
    def _is_rejected_context_ref(record: TaskWorkspaceRecord, *, kind: str, ref_id: str) -> bool:
        for ref in record.context_refs:
            if ref.kind == kind and ref.ref_id == ref_id and ref.status == "rejected":
                return True
        return False

    def ensure_default_memory_context_refs(self, workspace_id: str) -> None:
        """Inject canonical memory files as confirmed context (not recommended).

        Users may mark individual memory slices as rejected; those stay excluded.
        """
        if self.memory_store is None:
            return
        record = self.get(workspace_id)
        if record is None:
            return
        candidates: list[tuple[str, str, str]] = [
            ("memory:MEMORY.md", "长期记忆", self.memory_store.read_memory()),
            ("memory:USER.md", "用户偏好", self.memory_store.read_user()),
            ("memory:SOUL.md", "助手风格", self.memory_store.read_soul()),
        ]
        for ref_id, title, content in candidates:
            text = _clean_text(content)
            if not text:
                continue
            fresh = self.get(workspace_id)
            if fresh is None:
                return
            if self._is_rejected_context_ref(fresh, kind="memory", ref_id=ref_id):
                continue
            snippet = _truncate(content, 360)
            description = _truncate(content, 240)
            existing = next(
                (r for r in fresh.context_refs if r.kind == "memory" and r.ref_id == ref_id),
                None,
            )
            if (
                existing
                and existing.status == "confirmed"
                and (existing.description or "") == description
                and str((existing.metadata or {}).get("snippet") or "") == snippet
            ):
                continue
            self.add_context_ref(
                workspace_id,
                kind="memory",
                ref_id=ref_id,
                status="confirmed",
                title=title,
                description=description,
                metadata={
                    "candidate_source": "default_memory",
                    "snippet": snippet,
                    "auto_injected": True,
                },
            )

    def ensure_workspace_scoped_run_confirmed(self, workspace_id: str, run_id: str) -> None:
        """Auto-adopt runs that belong to this task workspace (same workspace_id on Run)."""
        if self.run_store is None:
            return
        record = self.get(workspace_id)
        if record is None:
            return
        if self._is_rejected_context_ref(record, kind="run", ref_id=run_id):
            return
        run = self.run_store.get(run_id)
        if run is None or run.workspace_id != workspace_id:
            return
        title, desc = _run_workspace_context_caption(run)
        existing = next(
            (r for r in record.context_refs if r.kind == "run" and r.ref_id == run_id),
            None,
        )
        if (
            existing
            and existing.status == "confirmed"
            and (existing.title or "") == (title or "")
            and (existing.description or "") == desc
        ):
            return
        self.add_context_ref(
            workspace_id,
            kind="run",
            ref_id=run_id,
            status="confirmed",
            title=title,
            description=desc,
            metadata={
                "candidate_source": "workspace_chat",
                "workspace_scoped": True,
                "run_status": run.status,
            },
        )

    def sync_workspace_scoped_runs_as_confirmed_context(self, workspace_id: str) -> None:
        """Backfill confirmed run refs for all runs tagged with this workspace_id."""
        if self.run_store is None:
            return
        record = self.get(workspace_id)
        if record is None:
            return
        seen: set[str] = set()
        for rid in list(record.run_ids):
            self.ensure_workspace_scoped_run_confirmed(workspace_id, rid)
            seen.add(rid)
        for run in self.run_store.list():
            if run.workspace_id != workspace_id or run.id in seen:
                continue
            self.ensure_workspace_scoped_run_confirmed(workspace_id, run.id)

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

    def _workflow_service(self) -> WorkflowService:
        if self.workflow_service is not None:
            return self.workflow_service
        path = self.store.path
        root = path.parent.parent if path.name == "workspaces.json" and path.parent.name == "workspaces" else path.parent
        self.workflow_service = WorkflowService.for_runtime_workspace(root)
        return self.workflow_service

    @staticmethod
    def _workflow_plan_from_workspace_record(record: TaskWorkspaceRecord, *, status: str) -> dict[str, Any]:
        raw_plan = record.execution_plan if isinstance(record.execution_plan, dict) else {}
        raw_steps = raw_plan.get("steps") if isinstance(raw_plan.get("steps"), list) else []
        steps: list[dict[str, Any]] = []
        for index, step in enumerate(raw_steps):
            if not isinstance(step, dict):
                continue
            step_id = _clean_text(step.get("id"), f"step_{index + 1}")
            description = _clean_text(step.get("description"), "")
            expected = _clean_text(step.get("expected_output") or step.get("name"), step_id)
            step_input = step.get("input")
            if step_input is None or (isinstance(step_input, str) and not step_input.strip()):
                step_input = description or expected or _clean_text(step.get("name"), step_id)
            steps.append(
                {
                    "id": step_id,
                    "name": _clean_text(step.get("name"), step_id),
                    "kind": _clean_text(step.get("kind"), "agent") or "agent",
                    "input": step_input,
                    "expected_output": expected,
                    "depends_on": step.get("depends_on") if isinstance(step.get("depends_on"), list) else [],
                    "output_key": _clean_text(step.get("output_key"), step_id),
                    "teaching_note": step.get("teaching_note"),
                }
            )

        return {
            "id": _clean_text(raw_plan.get("id") or raw_plan.get("workflow_id"), "") or None,
            "title": _clean_text(raw_plan.get("title") or record.title, "Workflow Plan"),
            "goal": _clean_text(raw_plan.get("goal") or record.goal, record.title),
            "workspace_id": record.id,
            "scenario": _clean_text(raw_plan.get("scenario") or record.metadata.get("workflow_scenario"), "general"),
            "variables": raw_plan.get("variables") if isinstance(raw_plan.get("variables"), dict) else {},
            "created_from": {
                "source": "workspace.execution_plan",
                "workspace_id": record.id,
            },
            "steps": steps,
            "status": status,
            "result_summary": raw_plan.get("result_summary"),
        }

    def confirm_execution_plan(self, workspace_id: str) -> TaskWorkspaceRecord:
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        if not isinstance(record.execution_plan, dict):
            raise KeyError("no execution plan")
        plan_body = self._workflow_plan_from_workspace_record(record, status="confirmed")
        plan_body["id"] = plan_body.get("id") or record.metadata.get("workflow_plan_id")
        plan = self._workflow_service().save_plan(plan_body)

        def _mutate(current: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            current.execution_plan = {
                **(current.execution_plan or {}),
                "id": plan.id,
                "workflow_id": plan.id,
                "scenario": plan.scenario,
                "status": "confirmed",
            }
            meta = dict(current.metadata)
            meta["workflow_plan_id"] = plan.id
            meta["workflow_scenario"] = plan.scenario
            meta.pop("workflow_run_id", None)
            current.metadata = meta
            return current

        return self.store.update(workspace_id, _mutate, undo_label="确认执行计划")

    def _ensure_confirmed_workflow_plan(self, workspace_id: str) -> str:
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        if not isinstance(record.execution_plan, dict):
            raise KeyError("no execution plan")
        if str(record.execution_plan.get("status") or "draft") != "confirmed":
            raise ValueError("execution plan must be confirmed before execution")
        svc = self._workflow_service()
        plan_id = str(record.metadata.get("workflow_plan_id") or record.execution_plan.get("id") or "")
        if plan_id and svc.plan_store.get(plan_id) is not None:
            return plan_id
        plan = svc.save_plan(self._workflow_plan_from_workspace_record(record, status="confirmed"))

        def _mutate(current: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            current.execution_plan = {
                **(current.execution_plan or {}),
                "id": plan.id,
                "workflow_id": plan.id,
                "scenario": plan.scenario,
                "status": "confirmed",
            }
            meta = dict(current.metadata)
            meta["workflow_plan_id"] = plan.id
            meta["workflow_scenario"] = plan.scenario
            current.metadata = meta
            return current

        self.store.update(workspace_id, _mutate, record_undo=False)
        return plan.id

    def _ensure_workflow_run(self, workspace_id: str, plan_id: str) -> str:
        record = self.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)
        svc = self._workflow_service()
        run_id = str(record.metadata.get("workflow_run_id") or "")
        existing = svc.run_store.get(run_id) if run_id else None
        if existing is not None and existing.plan_id == plan_id:
            return existing.id
        run = svc.create_run(plan_id=plan_id, workspace_id=workspace_id)

        def _mutate(current: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            meta = dict(current.metadata)
            meta["workflow_run_id"] = run.id
            current.metadata = meta
            return current

        self.store.update(workspace_id, _mutate, record_undo=False)
        return run.id

    def _mirror_workflow_step_run(self, workspace_id: str, step_id: str, step_run: Any) -> None:
        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if record.execution_plan is None:
                return record
            steps = list(record.execution_plan.get("steps") or [])
            for i, st in enumerate(steps):
                if not isinstance(st, dict):
                    continue
                if _clean_text(st.get("id"), "") != step_id:
                    continue
                patch = {
                    "workflow_status": getattr(step_run, "status", None),
                    "last_run_error": getattr(step_run, "error", None),
                }
                if getattr(step_run, "output", None) is not None:
                    patch["last_run_output"] = str(getattr(step_run, "output") or "")
                if getattr(step_run, "completed_at", None):
                    patch["last_run_at"] = str(getattr(step_run, "completed_at") or "")
                steps[i] = {**st, **patch}
                record.execution_plan = {**record.execution_plan, "steps": steps}
                break
            return record

        self.store.update(workspace_id, _mutate, record_undo=False)

    def set_execution_plan(
        self,
        workspace_id: str,
        plan: dict[str, Any],
    ) -> TaskWorkspaceRecord:
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            plan_body = dict(plan)
            plan_body.setdefault("status", "draft")
            raw_steps = plan_body.get("steps")
            normalized_steps: list[Any] | None = None
            if isinstance(raw_steps, list):
                normalized_steps = []
                for step in raw_steps:
                    if isinstance(step, dict):
                        merged = dict(step)
                        merged["checklist"] = _normalize_checklist(step.get("checklist"))
                        normalized_steps.append(merged)
                    else:
                        normalized_steps.append(step)
                plan_body["steps"] = normalized_steps
            record.execution_plan = plan_body
            record.metadata = {
                key: value
                for key, value in dict(record.metadata).items()
                if key not in {"workflow_plan_id", "workflow_run_id"}
            }
            preserved = [todo for todo in record.todos if todo.source != "execution_plan"]
            plan_todos: list[TodoItem] = []
            for step in normalized_steps or []:
                if not isinstance(step, dict):
                    continue
                step_id = _clean_text(step.get("id"), _new_ref_id("step"))
                title = _clean_text(step.get("expected_output") or step.get("name"), step_id)
                checklist = step.get("checklist") if isinstance(step.get("checklist"), list) else []
                linked_ids = [
                    str(c.get("id"))
                    for c in checklist
                    if isinstance(c, dict) and c.get("id")
                ]
                meta: dict[str, Any] = {
                    "step_id": step_id,
                    "kind": step.get("kind"),
                    "name": step.get("name"),
                }
                if linked_ids:
                    meta["linked_checklist_ids"] = linked_ids
                plan_todos.append(
                    TodoItem(
                        id=f"todo_{step_id}",
                        title=title,
                        status="pending",
                        source="execution_plan",
                        metadata=meta,
                        created_at=now,
                        updated_at=now,
                    )
                )
            record.todos = preserved + self._dedupe_todos(plan_todos)
            return record

        return self.store.update(workspace_id, _mutate, undo_label="更新执行计划")

    def reconcile_execution_plan_todos_from_turn_transcript(
        self,
        workspace_id: str,
        conversation_messages: list[dict[str, Any]],
    ) -> TaskWorkspaceRecord | None:
        """Best-effort: mark execution_plan todos done when chat tools show matching delivery.

        Free-form agent runs rarely call ``run_plan_step``; ledger todos would otherwise stay pending
        forever even after successful filesystem / cron work. This heuristic inspects messages since
        the last user turn and pairs tool successes with planner step text.
        """
        record = self.get(workspace_id)
        if record is None or record.execution_plan is None:
            return record
        steps = [s for s in (record.execution_plan.get("steps") or []) if isinstance(s, dict)]
        if not steps:
            return record
        step_by_id = {_clean_text(s.get("id"), ""): s for s in steps if _clean_text(s.get("id"), "")}
        slice_msgs = _messages_slice_since_last_user(conversation_messages)

        tool_pairs = _collect_tool_turns(slice_msgs)
        tool_chunks: list[str] = []
        for name, body in tool_pairs:
            if _tool_output_seems_failure(body):
                continue
            tool_chunks.append(f"{name}\n{body}")
        assistant_blob = _assistant_tool_args_concat(slice_msgs)

        narrative_parts: list[str] = []
        for msg in slice_msgs:
            if not isinstance(msg, dict):
                continue
            role = msg.get("role")
            if role not in {"assistant", "tool", "user"}:
                continue
            narrative_parts.extend(_message_text_chunks(msg))

        narrative = "\n".join(narrative_parts)
        tool_corpus = ("\n".join(tool_chunks + [assistant_blob])).strip()
        full_corpus = (tool_corpus + "\n" + narrative).strip()

        for todo in list(record.todos):
            if getattr(todo, "source", None) != "execution_plan":
                continue
            if _todo_status_is_done(todo.status):
                continue
            sid = _clean_text(todo.metadata.get("step_id"), "")
            if not sid and str(todo.id).startswith("todo_"):
                sid = _clean_text(str(todo.id)[len("todo_") :], "")
            if not sid:
                continue
            step = step_by_id.get(sid)
            if not isinstance(step, dict):
                continue
            if not _step_likely_done_from_transcript(
                step,
                tool_pairs=tool_pairs,
                tool_corpus=tool_corpus,
                full_corpus=full_corpus,
            ):
                continue
            try:
                self.update_todo(workspace_id, todo.id, status="done", record_undo=False)
            except KeyError:
                continue
            self._sync_plan_step_checklist_done(workspace_id, sid)

        return self.get(workspace_id)

    async def generate_plan(
        self,
        workspace_id: str,
        provider: "LLMProvider",
    ) -> TaskWorkspaceRecord:
        record = self.store.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)

        confirmed = [r for r in record.context_refs if r.status == "confirmed"]
        context_lines = "\n".join(
            f"- {r.title}: {r.description or ''}" for r in confirmed
        )
        context_block = context_lines or "（暂无确认上下文）"
        if len(context_block) > 6000:
            context_block = _clip_text_for_llm_plan(context_block, 6000)

        schema_hint = (
            '{"steps": [{"id": "step_1", "name": "步骤名称", '
            '"kind": "research|write|review|action", '
            '"description": "用一两句话说明本步骤的工作重心与注意事项", '
            '"expected_output": "可验证的交付/结果描述", '
            '"checklist": [{"id": "c1", "title": "要完成的具体动作1"}, '
            '{"id": "c2", "title": "要完成的具体动作2"}]}]}\n'
            "约束：3–7 个步骤；每步 checklist 2–5 条；id 在同一计划内需唯一。"
        )

        user_prompt = (
            "根据以下信息生成执行计划。只输出单个 JSON 对象，不要任何其他字符。\n\n"
            f"任务目标：{_clip_text_for_llm_plan(record.goal, 2400)}\n"
            f"用户输入：{_clip_text_for_llm_plan(record.user_input, 5200)}\n"
            f"已知上下文：\n{context_block}\n\n"
            "JSON 必须符合该 schema（字段名一致）：\n"
            f"{schema_hint}"
        )

        async def _one_shot(msgs: list[dict[str, Any]]) -> Any:
            return await provider.chat_with_retry(
                messages=msgs,
                max_tokens=8192,
                temperature=0.15,
                reasoning_effort=None,
            )

        messages: list[dict[str, Any]] = [
            {"role": "system", "content": _GENERATE_PLAN_SYSTEM},
            {"role": "user", "content": user_prompt},
        ]
        response = await _one_shot(messages)

        if response.finish_reason == "error":
            raise ValueError(f"LLM error: {(response.content or '')[:300]}")

        plan = _execution_plan_dict_from_llm_response(response)

        if plan is None:
            merged = ((response.content or "").strip() + "\n" + (getattr(response, "reasoning_content", None) or "").strip()).strip()
            excerpt = merged if len(merged) <= 14000 else merged[:14000] + "\n…(truncated)"
            fix_user = (
                "上一条回复不是合法 JSON（需要单个对象且含 steps 数组）。"
                "请【只】输出修正后的 JSON：从 { 开始到 } 结束，不要 markdown、不要说明、"
                "不要编号列表、不要复述任务背景。"
            )
            retry_messages: list[dict[str, Any]] = [
                {"role": "system", "content": _GENERATE_PLAN_SYSTEM},
                {"role": "user", "content": user_prompt},
                {"role": "assistant", "content": excerpt or "（空）"},
                {"role": "user", "content": fix_user},
            ]
            response = await _one_shot(retry_messages)
            if response.finish_reason == "error":
                raise ValueError(f"LLM error (retry): {(response.content or '')[:300]}")
            plan = _execution_plan_dict_from_llm_response(response)

        if plan is None:
            prev = (
                ((response.content or "") + (getattr(response, "reasoning_content", None) or ""))[:420]
            )
            raise ValueError(
                f"LLM returned no parseable JSON for workspace {workspace_id!r}. "
                f"Preview: {prev!r}"
            )

        logger.debug(
            "generate_plan parsed ok workspace={} finish_reason={}",
            workspace_id,
            getattr(response, "finish_reason", ""),
        )

        steps = plan.get("steps")
        if not isinstance(steps, list) or len(steps) == 0:
            raise ValueError(f"Plan has no steps (got: {plan!r})")

        return self.set_execution_plan(workspace_id, plan)

    def update_plan_step(
        self,
        workspace_id: str,
        step_id: str,
        updates: dict[str, Any],
    ) -> TaskWorkspaceRecord:
        _allowed = {
            "name",
            "description",
            "expected_output",
            "kind",
            "input",
            "depends_on",
            "output_key",
            "teaching_note",
            "checklist",
            "last_run_output",
        }

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if record.execution_plan is None:
                raise KeyError("no execution plan")
            steps = list(record.execution_plan.get("steps") or [])
            for i, step in enumerate(steps):
                if not isinstance(step, dict):
                    continue
                if _clean_text(step.get("id"), "") == step_id:
                    patch = {k: v for k, v in updates.items() if k in _allowed}
                    if "checklist" in patch:
                        patch["checklist"] = _normalize_checklist(patch["checklist"])
                    if "last_run_output" in patch:
                        patch["last_run_output"] = str(patch["last_run_output"] or "").strip()
                        patch["last_run_at"] = ""
                    steps[i] = {**step, **patch}
                    structural = any(k != "last_run_output" for k in patch)
                    plan_patch = {"steps": steps}
                    if structural:
                        plan_patch["status"] = "draft"
                        record.metadata = {
                            key: value
                            for key, value in dict(record.metadata).items()
                            if key not in {"workflow_plan_id", "workflow_run_id"}
                        }
                    record.execution_plan = {**record.execution_plan, **plan_patch}
                    record.updated_at = utc_now()
                    return record
            raise KeyError(f"step {step_id!r} not found")

        return self.store.update(workspace_id, _mutate, undo_label="编辑计划步骤")

    def append_plan_step(
        self,
        workspace_id: str,
        body: dict[str, Any],
    ) -> TaskWorkspaceRecord:
        """Append a manually created step and its matching execution_plan todo."""

        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if record.execution_plan is None:
                record.execution_plan = {"steps": []}
            steps = list(record.execution_plan.get("steps") or [])
            raw_id = _clean_text(body.get("id"), "")
            step_id = raw_id or _new_ref_id("step")
            if any(
                isinstance(s, dict) and _clean_text(s.get("id"), "") == step_id
                for s in steps
            ):
                raise ValueError(f"duplicate step id: {step_id!r}")
            name = _clean_text(body.get("name"), "新步骤")
            kind = _clean_text(body.get("kind"), "") or "action"
            checklist = _normalize_checklist(body.get("checklist"))
            new_step = {
                "id": step_id,
                "name": name,
                "kind": kind,
                "description": _clean_text(body.get("description"), ""),
                "expected_output": _clean_text(
                    body.get("expected_output") or body.get("name"),
                    name,
                ),
                "checklist": checklist,
            }
            steps.append(new_step)
            record.execution_plan = {**record.execution_plan, "steps": steps, "status": "draft"}
            record.metadata = {
                key: value
                for key, value in dict(record.metadata).items()
                if key not in {"workflow_plan_id", "workflow_run_id"}
            }

            linked_ids = [
                str(c.get("id"))
                for c in checklist
                if isinstance(c, dict) and c.get("id")
            ]
            meta: dict[str, Any] = {
                "step_id": step_id,
                "kind": kind,
                "name": name,
            }
            if linked_ids:
                meta["linked_checklist_ids"] = linked_ids

            todo_title = _clean_text(
                new_step.get("expected_output") or new_step.get("name"),
                step_id,
            )
            candidate = TodoItem(
                id=f"todo_{step_id}",
                title=todo_title,
                status="pending",
                source="execution_plan",
                metadata=meta,
                created_at=now,
                updated_at=now,
            )
            if self._has_duplicate_todo(record.todos, candidate):
                record.todos.append(
                    TodoItem(
                        id=_new_ref_id("todo"),
                        title=todo_title,
                        status="pending",
                        source="execution_plan",
                        metadata=meta,
                        created_at=now,
                        updated_at=now,
                    )
                )
            else:
                record.todos.append(candidate)
            record.updated_at = utc_now()
            return record

        return self.store.update(workspace_id, _mutate, undo_label="添加计划步骤")

    def delete_plan_step(self, workspace_id: str, step_id: str) -> TaskWorkspaceRecord:
        """Remove a step and any todos referencing it."""

        sid = _clean_text(step_id, "")
        if not sid:
            raise KeyError("empty step id")

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if record.execution_plan is None:
                raise KeyError("no execution plan")
            steps = list(record.execution_plan.get("steps") or [])
            new_steps = [
                s
                for s in steps
                if not (
                    isinstance(s, dict) and _clean_text(s.get("id"), "") == sid
                )
            ]
            if len(new_steps) == len(steps):
                raise KeyError(f"step {sid!r} not found")
            record.execution_plan = {**record.execution_plan, "steps": new_steps, "status": "draft"}
            record.metadata = {
                key: value
                for key, value in dict(record.metadata).items()
                if key not in {"workflow_plan_id", "workflow_run_id"}
            }
            record.todos = [
                t
                for t in record.todos
                if str(t.metadata.get("step_id") or "") != sid and t.id != f"todo_{sid}"
            ]
            record.updated_at = utc_now()
            return record

        return self.store.update(workspace_id, _mutate, undo_label="删除计划步骤")

    def _sync_plan_step_checklist_done(self, workspace_id: str, step_id: str) -> None:
        """Mark every checklist item under a step as done (after successful run)."""

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if record.execution_plan is None:
                return record
            steps = list(record.execution_plan.get("steps") or [])
            for i, st in enumerate(steps):
                if not isinstance(st, dict):
                    continue
                if _clean_text(st.get("id"), "") != step_id:
                    continue
                checklist = _normalize_checklist(st.get("checklist"))
                if not checklist:
                    return record
                steps[i] = {**st, "checklist": [{**c, "done": True} for c in checklist]}
                record.execution_plan = {**record.execution_plan, "steps": steps}
                record.updated_at = utc_now()
                break
            return record

        self.store.update(workspace_id, _mutate, record_undo=False)

    def _write_plan_step_last_run(
        self,
        workspace_id: str,
        step_id: str,
        output: str,
    ) -> None:
        """Persist assistant reply from the latest successful step run."""

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            if record.execution_plan is None:
                return record
            steps = list(record.execution_plan.get("steps") or [])
            ts = utc_now()
            for i, st in enumerate(steps):
                if not isinstance(st, dict):
                    continue
                if _clean_text(st.get("id"), "") != step_id:
                    continue
                steps[i] = {**st, "last_run_output": output, "last_run_at": ts}
                record.execution_plan = {**record.execution_plan, "steps": steps}
                record.updated_at = utc_now()
                break
            return record

        self.store.update(workspace_id, _mutate, record_undo=False)

    async def run_plan_step(
        self,
        workspace_id: str,
        step_id: str,
        agent_loop: Any,
    ) -> TaskWorkspaceRecord:
        record = self.store.get(workspace_id)
        if record is None:
            raise KeyError(workspace_id)

        step: dict[str, Any] | None = None
        if record.execution_plan:
            for s in record.execution_plan.get("steps") or []:
                if isinstance(s, dict) and _clean_text(s.get("id"), "") == step_id:
                    step = s
                    break
        if step is None:
            raise KeyError(f"step {step_id!r} not found")

        plan_id = self._ensure_confirmed_workflow_plan(workspace_id)
        run_id = self._ensure_workflow_run(workspace_id, plan_id)

        todo_id: str | None = next(
            (todo.id for todo in record.todos if todo.metadata.get("step_id") == step_id),
            None,
        )
        if todo_id:
            self.update_todo(workspace_id, todo_id, status="in_progress", record_undo=False)

        workflow_run = await self._workflow_service().run_step(
            run_id=run_id,
            step_id=step_id,
            agent_loop=agent_loop,
        )
        step_run = next((item for item in workflow_run.step_runs if item.step_id == step_id), None)
        if step_run is not None:
            self._mirror_workflow_step_run(workspace_id, step_id, step_run)

        reply_text = str(getattr(step_run, "output", "") or "") if step_run is not None else ""
        if step_run is not None and step_run.status == "completed":
            if todo_id:
                self.update_todo(workspace_id, todo_id, status="done", record_undo=False)
            self._sync_plan_step_checklist_done(workspace_id, step_id)
            self._write_plan_step_last_run(workspace_id, step_id, reply_text)
        elif todo_id:
            status = getattr(step_run, "status", "") if step_run is not None else ""
            self.update_todo(
                workspace_id,
                todo_id,
                status="blocked" if status in {"blocked", "waiting_user", "failed"} else "pending",
                record_undo=False,
            )

        final = self.store.get(workspace_id) or record
        pre_snap = _strip_undo_from_snapshot(record.to_dict())
        if _norm_undo_compare(pre_snap) != _norm_undo_compare(_strip_undo_from_snapshot(final.to_dict())):
            self.store.append_undo_snapshot(workspace_id, pre_snap, label="执行计划步骤")
            final = self.store.get(workspace_id) or final
        return final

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

        return self.store.update(workspace_id, _mutate, undo_label="添加 To-Do")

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

    def update_todo(
        self,
        workspace_id: str,
        todo_id: str,
        *,
        record_undo: bool = True,
        undo_label: str | None = None,
        **fields: Any,
    ) -> TaskWorkspaceRecord:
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

        lab = undo_label if isinstance(undo_label, str) else "更新 To-Do"
        return self.store.update(workspace_id, _mutate, record_undo=record_undo, undo_label=lab)

    def delete_todo(
        self,
        workspace_id: str,
        todo_id: str,
    ) -> TaskWorkspaceRecord:
        tid = _clean_text(todo_id, "")
        if not tid:
            raise KeyError("empty todo id")

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            before = len(record.todos)
            record.todos = [t for t in record.todos if t.id != tid]
            if len(record.todos) == before:
                raise KeyError(f"todo {tid!r} not found")
            record.updated_at = utc_now()
            return record

        return self.store.update(workspace_id, _mutate, undo_label="删除 To-Do")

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

        return self.store.update(workspace_id, _mutate, undo_label="添加结果引用")

    def _persist_run_execution_result(
        self,
        workspace_id: str,
        *,
        run_id: str,
        content: str,
        user_input: str,
        title: str,
    ) -> TaskWorkspaceRecord:
        kind = self._classify_result_kind(user_input, content)
        description = _truncate(content, 500)
        rid = str(run_id)
        now = utc_now()

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            record.result_refs = [
                r
                for r in record.result_refs
                if str(r.metadata.get("source_run_id") or "") != rid
            ]
            record.result_refs.append(
                ResultRef(
                    id=_new_ref_id("res"),
                    kind=kind,
                    ref_id=rid,
                    title=title,
                    description=description,
                    metadata={"source_run_id": run_id},
                    created_at=now,
                )
            )
            return record

        self.store.update(workspace_id, _mutate, undo_label="记录执行结果")
        return self.get(workspace_id) or self.store.get(workspace_id)  # pragma: no cover

    def record_result(
        self,
        workspace_id: str,
        *,
        run_id: str,
        content: str,
        user_input: str = "",
    ) -> TaskWorkspaceRecord:
        return self._persist_run_execution_result(
            workspace_id,
            run_id=run_id,
            content=content,
            user_input=user_input,
            title=_result_title_from_content(content),
        )

    async def record_result_async(
        self,
        workspace_id: str,
        *,
        run_id: str,
        content: str,
        user_input: str = "",
        agent_loop: Any | None = None,
    ) -> TaskWorkspaceRecord:
        llm_title = await maybe_llm_workspace_result_title(
            agent_loop,
            content=content,
            user_input=user_input,
        )
        title = (llm_title or "").strip() or _result_title_from_content(content)
        return self._persist_run_execution_result(
            workspace_id,
            run_id=run_id,
            content=content,
            user_input=user_input,
            title=title,
        )

    def patch_workspace_run_context_ref(
        self,
        workspace_id: str,
        *,
        run_id: str,
        title: str | None = None,
        description: str | None = None,
        metadata_patch: dict[str, Any] | None = None,
        record_undo: bool = False,
    ) -> TaskWorkspaceRecord:
        """Update display fields for a confirmed/recommended run context card (历史对话)."""

        rid = str(run_id)

        def _mutate(record: TaskWorkspaceRecord) -> TaskWorkspaceRecord:
            for ref in record.context_refs:
                if ref.kind != "run" or ref.ref_id != rid:
                    continue
                if title is not None:
                    ref.title = title
                if description is not None:
                    ref.description = description
                if metadata_patch:
                    merged = dict(ref.metadata)
                    merged.update(metadata_patch)
                    ref.metadata = merged
                ref.updated_at = utc_now()
                break
            return record

        return self.store.update(
            workspace_id,
            _mutate,
            record_undo=record_undo,
            undo_label="更新历史对话摘要",
        )

    async def enrich_workspace_run_context_llm_summary(
        self,
        workspace_id: str,
        run_id: str,
        agent_loop: Any | None,
    ) -> None:
        """After heuristic caption, optionally replace title with the same LLM line as result_refs."""
        if agent_loop is None or self.run_store is None:
            return
        record = self.get(workspace_id)
        if record is None or self._is_rejected_context_ref(record, kind="run", ref_id=run_id):
            return
        run = self.run_store.get(run_id)
        if run is None or run.workspace_id != workspace_id:
            return
        body = str(run.output or run.error or "").strip()
        if not body:
            return
        llm_title = await maybe_llm_workspace_result_title(
            agent_loop,
            content=body,
            user_input=str(run.input or ""),
        )
        clean = (llm_title or "").strip()
        if not clean:
            return
        desc = _truncate(body, 500)
        self.patch_workspace_run_context_ref(
            workspace_id,
            run_id=run_id,
            title=clean,
            description=desc,
            metadata_patch={"run_title_source": "llm"},
            record_undo=False,
        )

    @staticmethod
    def _is_workspace_api_chat_sidebar_run(run: RunRecord, workspace_id: str) -> bool:
        """HTTP API 对工作区会话使用 ``workspace:<workspace_id>``，与执行计划使用的 ``ws:…`` 区分。

        历史侧栏聊天产生的 Run 仍会带 workspace_id/run_ids；此项用于把它们从运行页隐藏。
        """
        sk = (run.session_key or "").strip()
        return sk == f"workspace:{workspace_id}"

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

    def _workspace_root_path(self) -> Path | None:
        if self.memory_store is None:
            return None
        try:
            return Path(self.memory_store.workspace).expanduser().resolve()
        except OSError:
            return None

    def _read_text_file_under_workspace(self, raw_path: str, max_chars: int) -> str:
        root = self._workspace_root_path()
        if not root or not str(raw_path).strip() or max_chars < 8:
            return ""
        p = Path(str(raw_path).strip()).expanduser()
        if not p.is_absolute():
            p = (root / p).resolve()
        else:
            p = p.resolve()
        try:
            p.relative_to(root)
        except ValueError:
            return ""
        if not p.is_file():
            return ""
        try:
            data = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return ""
        return _truncate_raw(data, max_chars)

    def _memory_document_body(self, ref_id: str, max_chars: int) -> str:
        if self.memory_store is None or max_chars < 8:
            return ""
        readers: dict[str, Any] = {
            "memory:MEMORY.md": self.memory_store.read_memory,
            "memory:USER.md": self.memory_store.read_user,
            "memory:SOUL.md": self.memory_store.read_soul,
        }
        reader = readers.get(ref_id)
        if reader is None:
            return ""
        body = _clean_text(reader())
        return _truncate_raw(body, max_chars) if body else ""

    def _format_context_ref_deep(self, ref: ContextRef, *, max_chars: int) -> str:
        """Load resolved bodies for confirmed refs (memory / run / readable files)."""
        if max_chars < 80:
            return ""
        header = f"### [{ref.kind}] `{ref.ref_id}`"
        if ref.title:
            header += f"\n标题: {ref.title}"
        chunks: list[str] = [header]
        if ref.description:
            chunks.append(f"简介: {_truncate_raw(ref.description, min(1200, max_chars // 4))}")

        resolved = self._resolve_context_ref(ref)
        if ref.kind == "memory":
            mem = self._memory_document_body(ref.ref_id, max_chars - sum(len(c) for c in chunks) - 80)
            if mem:
                chunks.append("```memory\n" + mem + "\n```")
        elif ref.kind == "run":
            if self.run_store is None:
                return "\n\n".join(chunks)
            run = self.run_store.get(ref.ref_id)
            if run is None:
                chunks.append("（未找到对应运行记录）")
            else:
                u = _truncate_raw(str(run.input or ""), min(4000, max_chars // 3))
                o = _truncate_raw(
                    str(run.output or run.error or ""),
                    max_chars - len(u) - 400,
                )
                if u:
                    chunks.append("**运行输入**\n```\n" + u + "\n```")
                if o:
                    chunks.append("**运行输出**\n```\n" + o + "\n```")
        elif ref.kind == "asset":
            path_hint = str(resolved.get("path") or ref.metadata.get("path") or "").strip()
            snippet = str(resolved.get("snippet") or ref.metadata.get("snippet") or "").strip()
            if snippet:
                chunks.append("**元数据摘录**\n```\n" + _truncate_raw(snippet, 4000) + "\n```")
            if path_hint:
                file_body = self._read_text_file_under_workspace(
                    path_hint,
                    max_chars - sum(len(c) for c in chunks) - 120,
                )
                if file_body:
                    chunks.append(f"**路径文件内联** `{path_hint}`\n```\n{file_body}\n```")
                else:
                    chunks.append(
                        f"**路径** `{path_hint}`（运行时未能内联读取；请用 read_file 等工具拉取）",
                    )

        out = "\n\n".join(chunks)
        return _truncate_raw(out, max_chars)

    def _format_context_ref_teaser(self, ref: ContextRef, *, max_chars: int) -> str:
        """Short line for recommended refs (not fully confirmed)."""
        if max_chars < 40:
            return ""
        head = f"- [{ref.kind}] `{ref.ref_id}`"
        if ref.title:
            head += f" — {ref.title}"
        tails: list[str] = []
        resolved = self._resolve_context_ref(ref)
        if isinstance(ref.description, str) and ref.description.strip():
            tails.append(f"简介: {_truncate_raw(ref.description.strip(), 400)}")
        path = str(resolved.get("path") or "").strip()
        if path:
            tails.append(f"path={_truncate_raw(path, 400)}")
        snippet = str(resolved.get("snippet") or ref.metadata.get("snippet") or "").strip()
        if snippet:
            tails.append(f"snippet={_truncate_raw(snippet, 400)}")
        ri = resolved.get("run_input")
        if isinstance(ri, str) and ri.strip():
            tails.append(f"run_input={_truncate_raw(ri.strip(), 400)}")
        line = head + ("\n  " + " | ".join(tails) if tails else "")
        return _truncate_raw(line, max_chars)

    def _rag_format_todos(self, record: TaskWorkspaceRecord, limit: int) -> str:
        if not record.todos:
            return ""
        lines = ["## 待办 (Todos)", ""]
        for t in record.todos:
            lines.append(f"- [{t.status}] {t.title}")
        return _truncate_raw("\n".join(lines), limit)

    def _rag_format_plan(self, record: TaskWorkspaceRecord, limit: int) -> str:
        raw = record.execution_plan
        if not isinstance(raw, dict):
            return ""
        steps = raw.get("steps")
        if not isinstance(steps, list) or not steps:
            return ""
        lines = ["## 执行计划（摘要）", ""]
        for i, step in enumerate(steps):
            if len("\n".join(lines)) >= limit - 120:
                lines.append("- …（后续步骤省略）")
                break
            if not isinstance(step, dict):
                continue
            title = _clean_text(step.get("title") or step.get("name")) or f"步骤 {i + 1}"
            lines.append(f"- {title}")
            goal = _clean_text(step.get("goal") or step.get("objective") or "")
            if goal:
                lines.append(f"  └ {_truncate(goal, 200)}")
        return _truncate_raw("\n".join(lines), limit)

    def _rag_format_results(self, record: TaskWorkspaceRecord, limit: int) -> str:
        if not record.result_refs:
            return ""
        lines = ["## 近期「结果」引用摘要", ""]
        for result in reversed(record.result_refs[-6:]):
            title = _clean_text(result.title) or result.ref_id
            desc = _clean_text(result.description)
            blob = title if not desc else f"{title}\n{desc}"
            lines.append(f"- {_truncate_raw(blob, 1400)}")
            if sum(len(x) for x in lines) >= limit - 40:
                break
        return _truncate_raw("\n".join(lines), limit)

    def build_rag_augmentation_for_llm(self, workspace_id: str, *, max_chars: int = 28_000) -> str:
        """Assemble workspace state + resolved context for LLM injection (retrieval-style).

        Confirmed refs get deep bodies where possible (memory files, run I/O, local file text).
        Recommended refs are included as short teasers with an explicit disclaimer.
        """
        record = self.get(workspace_id)
        if record is None:
            return ""

        sections: list[str] = []
        header_lines = [
            "## 任务概况",
            f"- workspace_id: {record.id}",
            f"- status: {record.status}",
        ]
        if record.title:
            header_lines.append(f"- title: {record.title}")
        if record.goal:
            header_lines.append(f"- goal: {_truncate_raw(record.goal, 4000)}")
        sections.append("\n".join(header_lines))

        todos_block = self._rag_format_todos(record, 4000)
        if todos_block:
            sections.append(todos_block)

        plan_block = self._rag_format_plan(record, 4000)
        if plan_block:
            sections.append(plan_block)

        results_block = self._rag_format_results(record, 6000)
        if results_block:
            sections.append(results_block)

        confirmed = [r for r in record.context_refs if r.status == "confirmed"]
        if confirmed:
            body_parts = ["## 已确认上下文（优先采信，已尽量内联全文/长摘录）", ""]
            per_cap = max(3500, min(12_000, max_chars // max(3, len(confirmed))))
            for ref in confirmed:
                block = self._format_context_ref_deep(ref, max_chars=per_cap)
                if block:
                    body_parts.append(block)
                    body_parts.append("")
            sections.append(_truncate_raw("\n".join(body_parts).strip(), 14_000))

        recommended = [r for r in record.context_refs if r.status == "recommended"]
        if recommended:
            teaser_parts = [
                "## 推荐上下文（用户尚未在工作台确认——仅候选，使用前请自行核对）",
                "",
            ]
            each = max(400, min(1400, 6000 // max(1, len(recommended))))
            for ref in recommended[:20]:
                t = self._format_context_ref_teaser(ref, max_chars=each)
                if t:
                    teaser_parts.append(t)
            sections.append(_truncate_raw("\n".join(teaser_parts).strip(), 6500))

        full = "\n\n---\n\n".join(s for s in sections if s.strip())
        return _truncate_raw(full, max_chars)

    def build_turn_truth_snapshot(self, workspace_id: str, *, max_chars: int = 2200) -> str:
        """Short ledger facts + non-negotiable guardrails, injected next to each user turn.

        Models often echo an over-confident prior reply; this block re-anchors them to stored state.
        """
        record = self.get(workspace_id)
        if record is None:
            return ""

        def _plan_step_count() -> int:
            raw = record.execution_plan
            if not isinstance(raw, dict):
                return 0
            steps = raw.get("steps")
            return len(steps) if isinstance(steps, list) else 0

        todos_total = len(record.todos)
        todos_done = sum(
            1 for t in record.todos if str(t.status or "").lower() in ("done", "completed", "success")
        )
        rec_n = sum(1 for r in record.context_refs if r.status == "recommended")
        conf_n = sum(1 for r in record.context_refs if r.status == "confirmed")
        plan_n = _plan_step_count()
        run_n = len(record.run_ids)

        lines: list[str] = [
            "[任务工作台 — 本回合事实快照 · 回答须与此一致]",
            f"workspace_id={record.id}",
            f"workspace_status={record.status}",
            f"todos_progress={todos_done}/{todos_total}",
            f"context_confirmed_count={conf_n}",
            f"context_recommended_pending_count={rec_n}",
            f"plan_step_count={plan_n}",
            f"attached_run_count={run_n}",
        ]
        if record.result_refs:
            tail = record.result_refs[-1]
            hint = _clean_text(tail.description or tail.title or "")
            if hint:
                lines.append(f"latest_result_preview={_truncate_raw(hint, 220)}")
        lines.append("")
        lines.append("【你必须遵守 / Hard rules】")
        if todos_total > 0 and todos_done < todos_total:
            lines.append(
                f"• 待办尚未全部完成（{todos_done}/{todos_total}）。禁止在结论中使用「已全部完成」「全部搞定」"
                "「任务结案」等措辞；须列出仍未完成的待办或说明阻塞原因。"
            )
        elif todos_total > 0:
            lines.append("• 待办已全部勾选完成；仍请核对用户是否满意再作结项表述。")
        if rec_n > 0:
            lines.append(
                f"• 仍有 {rec_n} 条「推荐」上下文未在工作台确认。禁止声称「上下文均已确认」；"
                "应提示用户到工作台「上下文」处理推荐项。"
            )
        lines.append(
            "• 若你之前的回复与本快照矛盾，必须以本快照为准并在本轮主动更正措辞。"
            "回答进度时请先引用 snapshot 中的数字。"
        )
        return _truncate_raw("\n".join(lines), max_chars)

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
            if run.workspace_id != workspace_id and run.id not in run_ids:
                continue
            if self._is_workspace_api_chat_sidebar_run(run, workspace_id):
                continue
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
        elif ref.kind == "library" and self.library_service is not None:
            try:
                payload = self.library_service.get_payload(ref.ref_id)
            except KeyError:
                payload = None
            if payload:
                resolved.setdefault("source", "library")
                resolved.setdefault("file_id", payload.get("file_id"))
                resolved.setdefault("filename", payload.get("filename"))
                resolved.setdefault("display_name", payload.get("display_name"))
                resolved.setdefault("status", payload.get("status"))
                resolved.setdefault("tags", payload.get("tags"))
                resolved.setdefault("category", payload.get("category"))
                resolved.setdefault("preview", payload.get("preview"))
                resolved.setdefault("path", payload.get("path"))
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
        record = self.get(workspace_id)
        if record is None:
            return
        linked_run_ids = set(record.run_ids)
        normalized_query = _normalize_key(query)
        if not normalized_query:
            return
        matches: list[tuple[int, Any]] = []
        for run in self.run_store.list():
            if run.workspace_id == workspace_id or run.id in linked_run_ids:
                continue
            haystack = _normalize_key(f"{run.input} {run.output or ''}")
            score = self._text_overlap_score(normalized_query, haystack)
            if score <= 0:
                continue
            matches.append((score, run))
        matches.sort(key=lambda item: (-item[0], item[1].created_at), reverse=False)
        for score, run in matches[:limit]:
            cap_title, cap_desc = _run_workspace_context_caption(run)
            self.add_context_ref(
                workspace_id,
                kind="run",
                ref_id=run.id,
                status="recommended",
                title=cap_title,
                description=cap_desc or _truncate(run.input, 120),
                metadata={
                    "candidate_source": "run_search",
                    "search_score": score,
                    "run_status": run.status,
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
        workspace_id: str,  # noqa: ARG002
        *,
        title: str | None,  # noqa: ARG002
        description: str | None,  # noqa: ARG002
        metadata: dict[str, Any] | None,  # noqa: ARG002
    ) -> None:
        return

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
