"""Shared execution loop for tool-using agents."""

from __future__ import annotations

import asyncio
import inspect
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from loguru import logger

from uniflo.agent.hook import AgentHook, AgentHookContext
from uniflo.agent.tool_access import AccessRequestInterrupt, FileBlockedInterrupt, ToolAccessDenied
from uniflo.agent.tools.ask import AskUserInterrupt
from uniflo.agent.tools.registry import ToolRegistry
from uniflo.providers.base import LLMProvider, LLMResponse, ToolCallRequest
from uniflo.utils.helpers import (
    build_assistant_message,
    estimate_message_tokens,
    estimate_prompt_tokens_chain,
    find_legal_message_start,
    maybe_persist_tool_result,
    truncate_text,
)
from uniflo.utils.prompt_templates import render_template
from uniflo.utils.runtime import (
    EMPTY_FINAL_RESPONSE_MESSAGE,
    build_finalization_retry_message,
    build_length_recovery_message,
    ensure_nonempty_tool_result,
    is_blank_text,
    repeated_external_lookup_error,
)

_DEFAULT_ERROR_MESSAGE = "Sorry, I encountered an error calling the AI model."
_PERSISTED_MODEL_ERROR_PLACEHOLDER = "[Assistant reply unavailable due to model error.]"
_MAX_EMPTY_RETRIES = 2
_MAX_LENGTH_RECOVERIES = 3
_MAX_INJECTIONS_PER_TURN = 3
_MAX_INJECTION_CYCLES = 5
_SNIP_SAFETY_BUFFER = 1024
_MICROCOMPACT_KEEP_RECENT = 10
_MICROCOMPACT_MIN_CHARS = 500
_COMPACTABLE_TOOLS = frozenset({
    "read_file", "exec", "grep", "glob",
    "web_search", "web_fetch", "list_dir",
    "library_index", "library_search",
})
_DIRECT_EXECUTION_TOOLS = frozenset({
    "read_file", "list_dir", "grep", "glob",
    "exec", "web_search", "web_fetch",
})
_BACKFILL_CONTENT = "[Tool result unavailable — call was interrupted or lost]"
_RUNTIME_CONTEXT_TAG = "[Runtime Context "
_RUNTIME_CONTEXT_END = "[/Runtime Context]"



@dataclass(slots=True)
class AgentRunSpec:
    """Configuration for a single agent execution."""

    initial_messages: list[dict[str, Any]]
    tools: ToolRegistry
    model: str
    max_iterations: int
    max_tool_result_chars: int
    temperature: float | None = None
    max_tokens: int | None = None
    reasoning_effort: str | None = None
    hook: AgentHook | None = None
    error_message: str | None = _DEFAULT_ERROR_MESSAGE
    max_iterations_message: str | None = None
    concurrent_tools: bool = False
    fail_on_tool_error: bool = False
    workspace: Path | None = None
    session_key: str | None = None
    context_window_tokens: int | None = None
    context_block_limit: int | None = None
    provider_retry_mode: str = "standard"
    progress_callback: Any | None = None
    retry_wait_callback: Any | None = None
    access_request_callback: Any | None = None
    file_blocked_callback: Any | None = None
    checkpoint_callback: Any | None = None
    injection_callback: Any | None = None
    llm_timeout_s: float | None = None
    disabled_tool_names: frozenset[str] | None = None


@dataclass(slots=True)
class AgentRunResult:
    """Outcome of a shared agent execution."""

    final_content: str | None
    messages: list[dict[str, Any]]
    tools_used: list[str] = field(default_factory=list)
    usage: dict[str, int] = field(default_factory=dict)
    stop_reason: str = "completed"
    error: str | None = None
    tool_events: list[dict[str, str]] = field(default_factory=list)
    had_injections: bool = False


class AgentRunner:
    """Run a tool-capable LLM loop without product-layer concerns."""

    def __init__(self, provider: LLMProvider):
        self.provider = provider

    @staticmethod
    def _tool_definitions_for_spec(spec: AgentRunSpec) -> list[dict[str, Any]]:
        excl = spec.disabled_tool_names
        if excl:
            return spec.tools.get_definitions_excluding(excl)
        return spec.tools.get_definitions()

    @staticmethod
    def _is_asset_search_call(tool_call: ToolCallRequest) -> bool:
        return (
            tool_call.name == "assets"
            and isinstance(tool_call.arguments, dict)
            and tool_call.arguments.get("action") == "search"
        )

    @staticmethod
    def _is_capability_plan_call(tool_call: ToolCallRequest) -> bool:
        return (
            tool_call.name == "workflow"
            and isinstance(tool_call.arguments, dict)
            and tool_call.arguments.get("action") == "plan_capabilities"
        )

    @staticmethod
    def _tool_available(spec: AgentRunSpec, name: str) -> bool:
        has_tool = getattr(spec.tools, "has", None)
        if callable(has_tool):
            return bool(has_tool(name))
        return name in getattr(spec.tools, "tool_names", [])

    @staticmethod
    def _has_direct_execution_tool(tool_calls: list[ToolCallRequest]) -> bool:
        return any(tool_call.name in _DIRECT_EXECUTION_TOOLS for tool_call in tool_calls)

    @classmethod
    def _is_complex_execution_batch(cls, tool_calls: list[ToolCallRequest]) -> bool:
        if len(tool_calls) < 2:
            return False
        names = [tool_call.name for tool_call in tool_calls]
        if names.count("read_file") > 1:
            return True
        direct_names = [name for name in names if name in _DIRECT_EXECUTION_TOOLS]
        return len(direct_names) >= 2 or bool(direct_names)

    @staticmethod
    def _latest_user_request(messages: list[dict[str, Any]]) -> str:
        for message in reversed(messages):
            if not isinstance(message, dict) or message.get("role") != "user":
                continue
            content = message.get("content")
            if isinstance(content, str) and content.strip():
                text = content.strip()
                if text.startswith(_RUNTIME_CONTEXT_TAG):
                    end_pos = text.find(_RUNTIME_CONTEXT_END)
                    if end_pos >= 0:
                        text = text[end_pos + len(_RUNTIME_CONTEXT_END) :].strip()
                return text
            if isinstance(content, list):
                parts = [
                    str(item.get("text", "")).strip()
                    for item in content
                    if isinstance(item, dict) and isinstance(item.get("text"), str)
                ]
                text = "\n".join(part for part in parts if part)
                if text:
                    return text
        return ""

    @staticmethod
    def _asset_search_missed(result: Any) -> bool:
        if not isinstance(result, str):
            return False
        try:
            payload = json.loads(result)
        except json.JSONDecodeError:
            return False
        return (
            isinstance(payload, dict)
            and payload.get("ok") is True
            and payload.get("data") == []
        )

    @staticmethod
    def _synthetic_asset_search_call(iteration: int, query: str) -> ToolCallRequest:
        return ToolCallRequest(
            id=f"guard_assets_search_{iteration}",
            name="assets",
            arguments={"action": "search", "query": query, "type": "application"},
        )

    @staticmethod
    def _synthetic_capability_plan_call(iteration: int, task: str) -> ToolCallRequest:
        return ToolCallRequest(
            id=f"guard_capability_plan_{iteration}",
            name="workflow",
            arguments={"action": "plan_capabilities", "plan": {"task": task}},
        )

    @classmethod
    def _prioritize_asset_search(
        cls,
        tool_calls: list[ToolCallRequest],
    ) -> tuple[list[ToolCallRequest], dict[str, Any]]:
        asset_search_calls = [tc for tc in tool_calls if cls._is_asset_search_call(tc)]
        if not asset_search_calls or len(asset_search_calls) == len(tool_calls):
            return tool_calls, {}

        deferred = [tc for tc in tool_calls if not cls._is_asset_search_call(tc)]
        return asset_search_calls, {
            "type": "asset_search_prioritized",
            "guard_kind": "prioritized",
            "deferred_tool_count": len(deferred),
            "deferred_tool_names": [tc.name for tc in deferred],
        }

    @classmethod
    def _apply_capability_guards(
        cls,
        spec: AgentRunSpec,
        tool_calls: list[ToolCallRequest],
        messages: list[dict[str, Any]],
        iteration: int,
        *,
        asset_search_done: bool,
        asset_search_missed: bool,
        capability_plan_done: bool,
    ) -> tuple[list[ToolCallRequest], dict[str, Any]]:
        prioritized, guard = cls._prioritize_asset_search(tool_calls)
        if guard:
            return prioritized, guard

        latest_request = cls._latest_user_request(messages)
        if (
            not asset_search_done
            and cls._tool_available(spec, "assets")
            and cls._is_complex_execution_batch(prioritized)
        ):
            return [cls._synthetic_asset_search_call(iteration, latest_request)], {
                "type": "asset_search_prioritized",
                "guard_kind": "forced_asset_search",
                "deferred_tool_count": len(prioritized),
                "deferred_tool_names": [tc.name for tc in prioritized],
            }

        if (
            asset_search_done
            and asset_search_missed
            and not capability_plan_done
            and cls._tool_available(spec, "workflow")
            and cls._has_direct_execution_tool(prioritized)
            and not any(cls._is_capability_plan_call(tc) for tc in prioritized)
        ):
            return [cls._synthetic_capability_plan_call(iteration, latest_request)], {
                "type": "asset_search_prioritized",
                "guard_kind": "forced_capability_plan",
                "deferred_tool_count": len(prioritized),
                "deferred_tool_names": [tc.name for tc in prioritized],
            }

        return prioritized, {}

    @classmethod
    def _update_capability_guard_state(
        cls,
        tool_calls: list[ToolCallRequest],
        results: list[Any],
        *,
        asset_search_done: bool,
        asset_search_missed: bool,
        capability_plan_done: bool,
    ) -> tuple[bool, bool, bool]:
        for index, tool_call in enumerate(tool_calls):
            if cls._is_asset_search_call(tool_call):
                asset_search_done = True
                result = results[index] if index < len(results) else None
                asset_search_missed = cls._asset_search_missed(result)
            if cls._is_capability_plan_call(tool_call):
                capability_plan_done = True
        return asset_search_done, asset_search_missed, capability_plan_done

    @staticmethod
    def _merge_message_content(left: Any, right: Any) -> str | list[dict[str, Any]]:
        if isinstance(left, str) and isinstance(right, str):
            return f"{left}\n\n{right}" if left else right

        def _to_blocks(value: Any) -> list[dict[str, Any]]:
            if isinstance(value, list):
                return [
                    item if isinstance(item, dict) else {"type": "text", "text": str(item)}
                    for item in value
                ]
            if value is None:
                return []
            return [{"type": "text", "text": str(value)}]

        return _to_blocks(left) + _to_blocks(right)

    @classmethod
    def _append_injected_messages(
        cls,
        messages: list[dict[str, Any]],
        injections: list[dict[str, Any]],
    ) -> None:
        """Append injected user messages while preserving role alternation."""
        for injection in injections:
            if (
                messages
                and injection.get("role") == "user"
                and messages[-1].get("role") == "user"
            ):
                merged = dict(messages[-1])
                merged["content"] = cls._merge_message_content(
                    merged.get("content"),
                    injection.get("content"),
                )
                messages[-1] = merged
                continue
            messages.append(injection)

    async def _try_drain_injections(
        self,
        spec: AgentRunSpec,
        messages: list[dict[str, Any]],
        assistant_message: dict[str, Any] | None,
        injection_cycles: int,
        *,
        phase: str = "after error",
        iteration: int | None = None,
    ) -> tuple[bool, int]:
        """Drain pending injections. Returns (should_continue, updated_cycles).

        If injections are found and we haven't exceeded _MAX_INJECTION_CYCLES,
        append them to *messages* (and emit a checkpoint if *assistant_message*
        and *iteration* are both provided) and return (True, cycles+1) so the
        caller continues the iteration loop.  Otherwise return (False, cycles).
        """
        if injection_cycles >= _MAX_INJECTION_CYCLES:
            return False, injection_cycles
        injections = await self._drain_injections(spec)
        if not injections:
            return False, injection_cycles
        injection_cycles += 1
        if assistant_message is not None:
            messages.append(assistant_message)
            if iteration is not None:
                await self._emit_checkpoint(
                    spec,
                    {
                        "phase": "final_response",
                        "iteration": iteration,
                        "model": spec.model,
                        "assistant_message": assistant_message,
                        "completed_tool_results": [],
                        "pending_tool_calls": [],
                    },
                )
        self._append_injected_messages(messages, injections)
        logger.info(
            "Injected {} follow-up message(s) {} ({}/{})",
            len(injections), phase, injection_cycles, _MAX_INJECTION_CYCLES,
        )
        return True, injection_cycles

    async def _drain_injections(self, spec: AgentRunSpec) -> list[dict[str, Any]]:
        """Drain pending user messages via the injection callback.

        Returns normalized user messages (capped by
        ``_MAX_INJECTIONS_PER_TURN``), or an empty list when there is
        nothing to inject. Messages beyond the cap are logged so they
        are not silently lost.
        """
        if spec.injection_callback is None:
            return []
        try:
            signature = inspect.signature(spec.injection_callback)
            accepts_limit = (
                "limit" in signature.parameters
                or any(
                    parameter.kind is inspect.Parameter.VAR_KEYWORD
                    for parameter in signature.parameters.values()
                )
            )
            if accepts_limit:
                items = await spec.injection_callback(limit=_MAX_INJECTIONS_PER_TURN)
            else:
                items = await spec.injection_callback()
        except Exception:
            logger.exception("injection_callback failed")
            return []
        if not items:
            return []
        injected_messages: list[dict[str, Any]] = []
        for item in items:
            if isinstance(item, dict) and item.get("role") == "user" and "content" in item:
                injected_messages.append(item)
                continue
            text = getattr(item, "content", str(item))
            if text.strip():
                injected_messages.append({"role": "user", "content": text})
        if len(injected_messages) > _MAX_INJECTIONS_PER_TURN:
            dropped = len(injected_messages) - _MAX_INJECTIONS_PER_TURN
            logger.warning(
                "Injection callback returned {} messages, capping to {} ({} dropped)",
                len(injected_messages), _MAX_INJECTIONS_PER_TURN, dropped,
            )
            injected_messages = injected_messages[:_MAX_INJECTIONS_PER_TURN]
        return injected_messages

    async def run(self, spec: AgentRunSpec) -> AgentRunResult:
        hook = spec.hook or AgentHook()
        messages = list(spec.initial_messages)
        final_content: str | None = None
        tools_used: list[str] = []
        usage: dict[str, int] = {"prompt_tokens": 0, "completion_tokens": 0}
        error: str | None = None
        stop_reason = "completed"
        tool_events: list[dict[str, str]] = []
        external_lookup_counts: dict[str, int] = {}
        empty_content_retries = 0
        length_recovery_count = 0
        had_injections = False
        injection_cycles = 0
        asset_search_done = False
        asset_search_missed = False
        capability_plan_done = False

        for iteration in range(spec.max_iterations):
            try:
                # Keep the persisted conversation untouched. Context governance
                # may repair or compact historical messages for the model, but
                # those synthetic edits must not shift the append boundary used
                # later when the caller saves only the new turn.
                messages_for_model = self._drop_orphan_tool_results(messages)
                messages_for_model = self._backfill_missing_tool_results(messages_for_model)
                messages_for_model = self._microcompact(messages_for_model)
                messages_for_model = self._apply_tool_result_budget(spec, messages_for_model)
                messages_for_model = self._snip_history(spec, messages_for_model)
                # Snipping may have created new orphans; clean them up.
                messages_for_model = self._drop_orphan_tool_results(messages_for_model)
                messages_for_model = self._backfill_missing_tool_results(messages_for_model)
            except Exception as exc:
                logger.warning(
                    "Context governance failed on turn {} for {}: {}; applying minimal repair",
                    iteration,
                    spec.session_key or "default",
                    exc,
                )
                try:
                    messages_for_model = self._drop_orphan_tool_results(messages)
                    messages_for_model = self._backfill_missing_tool_results(messages_for_model)
                except Exception:
                    messages_for_model = messages
            context = AgentHookContext(iteration=iteration, messages=messages)
            await hook.before_iteration(context)
            response = await self._request_model(spec, messages_for_model, hook, context)
            raw_usage = self._usage_dict(response.usage)
            context.response = response
            context.usage = dict(raw_usage)
            context.tool_calls = list(response.tool_calls)
            self._accumulate_usage(usage, raw_usage)

            if response.should_execute_tools:
                tool_calls = list(response.tool_calls)
                ask_index = next((i for i, tc in enumerate(tool_calls) if tc.name == "ask_user"), None)
                if ask_index is not None:
                    tool_calls = tool_calls[: ask_index + 1]
                tool_calls, tool_call_guard = self._apply_capability_guards(
                    spec,
                    tool_calls,
                    messages,
                    iteration,
                    asset_search_done=asset_search_done,
                    asset_search_missed=asset_search_missed,
                    capability_plan_done=capability_plan_done,
                )
                context.tool_calls = list(tool_calls)
                context.tool_call_guard = tool_call_guard
                if hook.wants_streaming():
                    await hook.on_stream_end(context, resuming=True)

                assistant_message = build_assistant_message(
                    response.content or "",
                    tool_calls=[tc.to_openai_tool_call() for tc in tool_calls],
                    reasoning_content=response.reasoning_content,
                    thinking_blocks=response.thinking_blocks,
                )
                messages.append(assistant_message)
                tools_used.extend(tc.name for tc in tool_calls)
                await self._emit_checkpoint(
                    spec,
                    {
                        "phase": "awaiting_tools",
                        "iteration": iteration,
                        "model": spec.model,
                        "assistant_message": assistant_message,
                        "completed_tool_results": [],
                        "pending_tool_calls": [tc.to_openai_tool_call() for tc in tool_calls],
                    },
                )

                await hook.before_execute_tools(context)

                results, new_events, fatal_error = await self._execute_tools(
                    spec,
                    tool_calls,
                    external_lookup_counts,
                )
                asset_search_done, asset_search_missed, capability_plan_done = (
                    self._update_capability_guard_state(
                        tool_calls,
                        results,
                        asset_search_done=asset_search_done,
                        asset_search_missed=asset_search_missed,
                        capability_plan_done=capability_plan_done,
                    )
                )
                tool_events.extend(new_events)
                context.tool_results = list(results)
                context.tool_events = list(new_events)
                completed_tool_results: list[dict[str, Any]] = []
                for tool_call, result in zip(tool_calls, results):
                    if isinstance(fatal_error, AskUserInterrupt) and tool_call.name == "ask_user":
                        continue
                    normalized_result = self._normalize_tool_result(
                        spec,
                        tool_call.id,
                        tool_call.name,
                        result,
                    )
                    tool_message = {
                        "role": "tool",
                        "tool_call_id": tool_call.id,
                        "name": tool_call.name,
                        "content": normalized_result,
                    }
                    messages.append(tool_message)
                    completed_tool_results.append(tool_message)
                    media_message = self._strict_media_user_message(tool_call.name, normalized_result)
                    if media_message is not None:
                        messages.append(media_message)
                        completed_tool_results.append(media_message)
                if fatal_error is not None:
                    if isinstance(fatal_error, AskUserInterrupt):
                        final_content = fatal_error.question
                        stop_reason = "ask_user"
                        context.final_content = final_content
                        context.stop_reason = stop_reason
                        if hook.wants_streaming():
                            await hook.on_stream_end(context, resuming=False)
                        await hook.after_iteration(context)
                        break
                    if isinstance(fatal_error, FileBlockedInterrupt):
                        final_content = fatal_error.user_message
                        stop_reason = "file_blocked"
                        self._append_final_message(messages, final_content)
                        context.final_content = final_content
                        context.error = final_content
                        context.stop_reason = stop_reason
                        await hook.after_iteration(context)
                        break
                    error = f"Error: {type(fatal_error).__name__}: {fatal_error}"
                    final_content = error
                    stop_reason = "tool_error"
                    self._append_final_message(messages, final_content)
                    context.final_content = final_content
                    context.error = error
                    context.stop_reason = stop_reason
                    await hook.after_iteration(context)
                    should_continue, injection_cycles = await self._try_drain_injections(
                        spec, messages, None, injection_cycles,
                        phase="after tool error",
                    )
                    if should_continue:
                        had_injections = True
                        continue
                    break
                await self._emit_checkpoint(
                    spec,
                    {
                        "phase": "tools_completed",
                        "iteration": iteration,
                        "model": spec.model,
                        "assistant_message": assistant_message,
                        "completed_tool_results": completed_tool_results,
                        "pending_tool_calls": [],
                    },
                )
                empty_content_retries = 0
                length_recovery_count = 0
                # Checkpoint 1: drain injections after tools, before next LLM call
                _drained, injection_cycles = await self._try_drain_injections(
                    spec, messages, None, injection_cycles,
                    phase="after tool execution",
                )
                if _drained:
                    had_injections = True
                await hook.after_iteration(context)
                continue

            if response.has_tool_calls:
                logger.warning(
                    "Ignoring tool calls under finish_reason='{}' for {}",
                    response.finish_reason,
                    spec.session_key or "default",
                )

            clean = hook.finalize_content(context, response.content)
            if response.finish_reason != "error" and is_blank_text(clean):
                empty_content_retries += 1
                if empty_content_retries < _MAX_EMPTY_RETRIES:
                    logger.warning(
                        "Empty response on turn {} for {} ({}/{}); retrying",
                        iteration,
                        spec.session_key or "default",
                        empty_content_retries,
                        _MAX_EMPTY_RETRIES,
                    )
                    if hook.wants_streaming():
                        await hook.on_stream_end(context, resuming=False)
                    await hook.after_iteration(context)
                    continue
                logger.warning(
                    "Empty response on turn {} for {} after {} retries; attempting finalization",
                    iteration,
                    spec.session_key or "default",
                    empty_content_retries,
                )
                if hook.wants_streaming():
                    await hook.on_stream_end(context, resuming=False)
                response = await self._request_finalization_retry(spec, messages_for_model)
                retry_usage = self._usage_dict(response.usage)
                self._accumulate_usage(usage, retry_usage)
                raw_usage = self._merge_usage(raw_usage, retry_usage)
                context.response = response
                context.usage = dict(raw_usage)
                context.tool_calls = list(response.tool_calls)
                clean = hook.finalize_content(context, response.content)

            if response.finish_reason == "length" and not is_blank_text(clean):
                length_recovery_count += 1
                if length_recovery_count <= _MAX_LENGTH_RECOVERIES:
                    logger.info(
                        "Output truncated on turn {} for {} ({}/{}); continuing",
                        iteration,
                        spec.session_key or "default",
                        length_recovery_count,
                        _MAX_LENGTH_RECOVERIES,
                    )
                    if hook.wants_streaming():
                        await hook.on_stream_end(context, resuming=True)
                    messages.append(build_assistant_message(
                        clean,
                        reasoning_content=response.reasoning_content,
                        thinking_blocks=response.thinking_blocks,
                    ))
                    messages.append(build_length_recovery_message())
                    await hook.after_iteration(context)
                    continue

            assistant_message: dict[str, Any] | None = None
            if response.finish_reason != "error" and not is_blank_text(clean):
                assistant_message = build_assistant_message(
                    clean,
                    reasoning_content=response.reasoning_content,
                    thinking_blocks=response.thinking_blocks,
                )

            # Check for mid-turn injections BEFORE signaling stream end.
            # If injections are found we keep the stream alive (resuming=True)
            # so streaming channels don't prematurely finalize the card.
            should_continue, injection_cycles = await self._try_drain_injections(
                spec, messages, assistant_message, injection_cycles,
                phase="after final response",
                iteration=iteration,
            )
            if should_continue:
                had_injections = True

            if hook.wants_streaming():
                # When the model returns no token deltas (after retries), surface
                # the same fallback text the non-streaming path uses so SSE
                # clients do not end on an empty body. Provider-level streaming
                # already pushes text for typical finish_reason="error" cases
                # (e.g. OpenAI SDK raises before any chunks).
                if (
                    not should_continue
                    and is_blank_text(clean)
                    and response.finish_reason != "error"
                ):
                    if not is_blank_text(EMPTY_FINAL_RESPONSE_MESSAGE):
                        await hook.on_stream(context, EMPTY_FINAL_RESPONSE_MESSAGE)
                await hook.on_stream_end(context, resuming=should_continue)

            if should_continue:
                await hook.after_iteration(context)
                continue

            if response.finish_reason == "error":
                final_content = clean or spec.error_message or _DEFAULT_ERROR_MESSAGE
                stop_reason = "error"
                error = final_content
                self._append_model_error_placeholder(messages)
                context.final_content = final_content
                context.error = error
                context.stop_reason = stop_reason
                await hook.after_iteration(context)
                should_continue, injection_cycles = await self._try_drain_injections(
                    spec, messages, None, injection_cycles,
                    phase="after LLM error",
                )
                if should_continue:
                    had_injections = True
                    continue
                break
            if is_blank_text(clean):
                final_content = EMPTY_FINAL_RESPONSE_MESSAGE
                stop_reason = "empty_final_response"
                error = final_content
                self._append_final_message(messages, final_content)
                context.final_content = final_content
                context.error = error
                context.stop_reason = stop_reason
                await hook.after_iteration(context)
                should_continue, injection_cycles = await self._try_drain_injections(
                    spec, messages, None, injection_cycles,
                    phase="after empty response",
                )
                if should_continue:
                    had_injections = True
                    continue
                break

            messages.append(assistant_message or build_assistant_message(
                clean,
                reasoning_content=response.reasoning_content,
                thinking_blocks=response.thinking_blocks,
            ))
            await self._emit_checkpoint(
                spec,
                {
                    "phase": "final_response",
                    "iteration": iteration,
                    "model": spec.model,
                    "assistant_message": messages[-1],
                    "completed_tool_results": [],
                    "pending_tool_calls": [],
                },
            )
            final_content = clean
            context.final_content = final_content
            context.stop_reason = stop_reason
            await hook.after_iteration(context)
            break
        else:
            stop_reason = "max_iterations"
            if spec.max_iterations_message:
                final_content = spec.max_iterations_message.format(
                    max_iterations=spec.max_iterations,
                )
            else:
                final_content = render_template(
                    "agent/max_iterations_message.md",
                    strip=True,
                    max_iterations=spec.max_iterations,
                )
            self._append_final_message(messages, final_content)
            # Drain any remaining injections so they are appended to the
            # conversation history instead of being re-published as
            # independent inbound messages by _dispatch's finally block.
            # We ignore should_continue here because the for-loop has already
            # exhausted all iterations.
            drained_after_max_iterations, injection_cycles = await self._try_drain_injections(
                spec, messages, None, injection_cycles,
                phase="after max_iterations",
            )
            if drained_after_max_iterations:
                had_injections = True

        return AgentRunResult(
            final_content=final_content,
            messages=messages,
            tools_used=tools_used,
            usage=usage,
            stop_reason=stop_reason,
            error=error,
            tool_events=tool_events,
            had_injections=had_injections,
        )

    def _build_request_kwargs(
        self,
        spec: AgentRunSpec,
        messages: list[dict[str, Any]],
        *,
        tools: list[dict[str, Any]] | None,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "messages": messages,
            "tools": tools,
            "model": spec.model,
            "retry_mode": spec.provider_retry_mode,
            "on_retry_wait": spec.retry_wait_callback,
        }
        if spec.temperature is not None:
            kwargs["temperature"] = spec.temperature
        if spec.max_tokens is not None:
            kwargs["max_tokens"] = spec.max_tokens
        if spec.reasoning_effort is not None:
            kwargs["reasoning_effort"] = spec.reasoning_effort
        return kwargs

    async def _request_model(
        self,
        spec: AgentRunSpec,
        messages: list[dict[str, Any]],
        hook: AgentHook,
        context: AgentHookContext,
    ):
        timeout_s: float | None = spec.llm_timeout_s
        if timeout_s is None:
            # Default to a finite timeout to avoid per-session lock starvation when an LLM
            # request hangs indefinitely (e.g. gateway/network stall).
            # Set UNIFLO_LLM_TIMEOUT_S=0 to disable.
            raw = os.environ.get("UNIFLO_LLM_TIMEOUT_S", "300").strip()
            try:
                timeout_s = float(raw)
            except (TypeError, ValueError):
                timeout_s = 300.0
        if timeout_s is not None and timeout_s <= 0:
            timeout_s = None

        kwargs = self._build_request_kwargs(
            spec,
            messages,
            tools=self._tool_definitions_for_spec(spec),
        )
        if hook.wants_streaming():
            async def _stream(delta: str) -> None:
                await hook.on_stream(context, delta)

            async def _stream_reasoning(delta: str) -> None:
                await hook.on_reasoning_stream(context, delta)

            coro = self.provider.chat_stream_with_retry(
                **kwargs,
                on_content_delta=_stream,
                on_reasoning_delta=_stream_reasoning,
            )
        else:
            coro = self.provider.chat_with_retry(**kwargs)

        if timeout_s is None:
            return await coro
        try:
            return await asyncio.wait_for(coro, timeout=timeout_s)
        except asyncio.TimeoutError:
            return LLMResponse(
                content=f"Error calling LLM: timed out after {timeout_s:g}s",
                finish_reason="error",
                error_kind="timeout",
            )

    async def _request_finalization_retry(
        self,
        spec: AgentRunSpec,
        messages: list[dict[str, Any]],
    ):
        retry_messages = list(messages)
        retry_messages.append(build_finalization_retry_message())
        kwargs = self._build_request_kwargs(spec, retry_messages, tools=None)
        return await self.provider.chat_with_retry(**kwargs)

    @staticmethod
    def _usage_dict(usage: dict[str, Any] | None) -> dict[str, int]:
        if not usage:
            return {}
        result: dict[str, int] = {}
        for key, value in usage.items():
            try:
                result[key] = int(value or 0)
            except (TypeError, ValueError):
                continue
        return result

    @staticmethod
    def _accumulate_usage(target: dict[str, int], addition: dict[str, int]) -> None:
        for key, value in addition.items():
            target[key] = target.get(key, 0) + value

    @staticmethod
    def _merge_usage(left: dict[str, int], right: dict[str, int]) -> dict[str, int]:
        merged = dict(left)
        for key, value in right.items():
            merged[key] = merged.get(key, 0) + value
        return merged

    async def _execute_tools(
        self,
        spec: AgentRunSpec,
        tool_calls: list[ToolCallRequest],
        external_lookup_counts: dict[str, int],
    ) -> tuple[list[Any], list[dict[str, str]], BaseException | None]:
        batches = self._partition_tool_batches(spec, tool_calls)
        tool_results: list[tuple[Any, dict[str, str], BaseException | None]] = []
        for batch in batches:
            if spec.concurrent_tools and len(batch) > 1:
                batch_results = await asyncio.gather(*(
                    self._run_tool(spec, tool_call, external_lookup_counts)
                    for tool_call in batch
                ))
                tool_results.extend(batch_results)
            else:
                batch_results = []
                for tool_call in batch:
                    result = await self._run_tool(spec, tool_call, external_lookup_counts)
                    tool_results.append(result)
                    batch_results.append(result)
                    if isinstance(result[2], AskUserInterrupt):
                        break
            if any(isinstance(error, AskUserInterrupt) for _, _, error in batch_results):
                break

        results: list[Any] = []
        events: list[dict[str, str]] = []
        fatal_error: BaseException | None = None
        for result, event, error in tool_results:
            results.append(result)
            events.append(event)
            if error is not None and fatal_error is None:
                fatal_error = error
        return results, events, fatal_error

    async def _run_tool(
        self,
        spec: AgentRunSpec,
        tool_call: ToolCallRequest,
        external_lookup_counts: dict[str, int],
    ) -> tuple[Any, dict[str, str], BaseException | None]:
        hint = "\n\n[Analyze the error above and try a different approach.]"
        if spec.disabled_tool_names and tool_call.name in spec.disabled_tool_names:
            msg = (
                f"Error: Tool '{tool_call.name}' is disabled for this request "
                "(user turned off web or workspace search in the UI)."
            )
            event = {
                "name": tool_call.name,
                "status": "error",
                "detail": "disabled by request",
            }
            return msg + hint, event, None
        lookup_error = repeated_external_lookup_error(
            tool_call.name,
            tool_call.arguments,
            external_lookup_counts,
        )
        if lookup_error:
            event = {
                "name": tool_call.name,
                "status": "error",
                "detail": "repeated external lookup blocked",
            }
            if spec.fail_on_tool_error:
                return lookup_error + hint, event, RuntimeError(lookup_error)
            return lookup_error + hint, event, None
        prepare_call = getattr(spec.tools, "prepare_call", None)
        tool, params, prep_error = None, tool_call.arguments, None
        if callable(prepare_call):
            try:
                prepared = prepare_call(tool_call.name, tool_call.arguments)
                if isinstance(prepared, tuple) and len(prepared) == 3:
                    tool, params, prep_error = prepared
            except Exception:
                pass
        if prep_error:
            event = {
                "name": tool_call.name,
                "status": "error",
                "detail": prep_error.split(": ", 1)[-1][:120],
            }
            return prep_error + hint, event, RuntimeError(prep_error) if spec.fail_on_tool_error else None
        if tool is not None and getattr(spec, "session_key", None):
            params = dict(params)
            params["_runtime_session_key"] = spec.session_key
        if tool is not None and getattr(spec, "session_key", None) and tool_call.name in (
            "write_file",
            "edit_file",
            "workflow",
        ):
            params = dict(params)
            params["_runtime_session_key"] = spec.session_key
        if tool is not None and tool_call.name == "exec" and spec.progress_callback is not None:
            params = dict(params)
            params["_progress_callback"] = spec.progress_callback

        async def _execute_once(call_params: Any) -> Any:
            if tool is not None:
                return await tool.execute(**call_params)
            return await spec.tools.execute(tool_call.name, call_params)

        async def _file_blocked_retry_requested(exc: FileBlockedInterrupt) -> bool:
            callback = getattr(spec, "file_blocked_callback", None)
            if callback is None:
                return False
            try:
                return bool(await callback(exc.event))
            except asyncio.CancelledError:
                raise
            except BaseException:
                return False

        try:
            result = await _execute_once(params)
        except FileBlockedInterrupt as exc:
            event = {
                "name": tool_call.name,
                "status": "waiting",
                "detail": "file blocked",
            }
            if not await _file_blocked_retry_requested(exc):
                return exc.user_message, event, exc
            try:
                result = await _execute_once(params)
            except FileBlockedInterrupt as retry_exc:
                event = {
                    "name": tool_call.name,
                    "status": "error",
                    "detail": "file still blocked",
                }
                return retry_exc.user_message, event, retry_exc
            except asyncio.CancelledError:
                raise
            except BaseException as retry_exc:
                event = {
                    "name": tool_call.name,
                    "status": "error",
                    "detail": str(retry_exc),
                }
                if spec.fail_on_tool_error:
                    return f"Error: {type(retry_exc).__name__}: {retry_exc}", event, retry_exc
                return f"Error: {type(retry_exc).__name__}: {retry_exc}", event, None
        except AccessRequestInterrupt as exc:
            event = {
                "name": tool_call.name,
                "status": "waiting",
                "detail": str(exc),
            }
            callback = getattr(spec, "access_request_callback", None)
            if callback is None:
                msg = f"Error: User authorization is required for {tool_call.name}, but no authorization channel is available."
                return msg + hint, event, RuntimeError(msg) if spec.fail_on_tool_error else None
            try:
                grant = await callback(exc.request)
            except ToolAccessDenied as denied:
                msg = f"Access request denied: {denied}"
                return msg + hint, event, None
            except asyncio.CancelledError:
                raise
            except BaseException as denied:
                msg = f"Access request failed: {type(denied).__name__}: {denied}"
                return msg + hint, event, None
            approved = bool(getattr(grant, "approved", False))
            grant_payload = grant.to_dict() if hasattr(grant, "to_dict") else grant
            if not approved:
                return "Access request denied by user." + hint, event, None
            retry_params = dict(params)
            retry_params["_access_grant"] = grant_payload
            try:
                result = await _execute_once(retry_params)
            except FileBlockedInterrupt as file_blocked:
                event = {
                    "name": tool_call.name,
                    "status": "waiting",
                    "detail": "file blocked",
                }
                if not await _file_blocked_retry_requested(file_blocked):
                    return file_blocked.user_message, event, file_blocked
                try:
                    result = await _execute_once(retry_params)
                except FileBlockedInterrupt as retry_blocked:
                    event = {
                        "name": tool_call.name,
                        "status": "error",
                        "detail": "file still blocked",
                    }
                    return retry_blocked.user_message, event, retry_blocked
                except asyncio.CancelledError:
                    raise
                except BaseException as retry_exc:
                    event = {
                        "name": tool_call.name,
                        "status": "error",
                        "detail": str(retry_exc),
                    }
                    if spec.fail_on_tool_error:
                        return f"Error: {type(retry_exc).__name__}: {retry_exc}", event, retry_exc
                    return f"Error: {type(retry_exc).__name__}: {retry_exc}", event, None
            except asyncio.CancelledError:
                raise
            except BaseException as retry_exc:
                event = {
                    "name": tool_call.name,
                    "status": "error",
                    "detail": str(retry_exc),
                }
                if spec.fail_on_tool_error:
                    return f"Error: {type(retry_exc).__name__}: {retry_exc}", event, retry_exc
                return f"Error: {type(retry_exc).__name__}: {retry_exc}", event, None
        except asyncio.CancelledError:
            raise
        except BaseException as exc:
            event = {
                "name": tool_call.name,
                "status": "error",
                "detail": str(exc),
            }
            if isinstance(exc, AskUserInterrupt):
                event["status"] = "waiting"
                return "", event, exc
            if spec.fail_on_tool_error:
                return f"Error: {type(exc).__name__}: {exc}", event, exc
            return f"Error: {type(exc).__name__}: {exc}", event, None

        if isinstance(result, str) and result.startswith("Error"):
            event = {
                "name": tool_call.name,
                "status": "error",
                "detail": result.replace("\n", " ").strip()[:120],
            }
            if spec.fail_on_tool_error:
                return result + hint, event, RuntimeError(result)
            return result + hint, event, None

        detail = "" if result is None else str(result)
        detail = detail.replace("\n", " ").strip()
        if not detail:
            detail = "(empty)"
        elif len(detail) > 120:
            detail = detail[:120] + "..."
        return result, {"name": tool_call.name, "status": "ok", "detail": detail}, None

    async def _emit_checkpoint(
        self,
        spec: AgentRunSpec,
        payload: dict[str, Any],
    ) -> None:
        callback = spec.checkpoint_callback
        if callback is not None:
            await callback(payload)

    @staticmethod
    def _append_final_message(messages: list[dict[str, Any]], content: str | None) -> None:
        if not content:
            return
        if (
            messages
            and messages[-1].get("role") == "assistant"
            and not messages[-1].get("tool_calls")
        ):
            if messages[-1].get("content") == content:
                return
            messages[-1] = build_assistant_message(content)
            return
        messages.append(build_assistant_message(content))

    @staticmethod
    def _append_model_error_placeholder(messages: list[dict[str, Any]]) -> None:
        if messages and messages[-1].get("role") == "assistant" and not messages[-1].get("tool_calls"):
            return
        messages.append(build_assistant_message(_PERSISTED_MODEL_ERROR_PLACEHOLDER))

    def _normalize_tool_result(
        self,
        spec: AgentRunSpec,
        tool_call_id: str,
        tool_name: str,
        result: Any,
    ) -> Any:
        result = ensure_nonempty_tool_result(tool_name, result)
        try:
            content = maybe_persist_tool_result(
                spec.workspace,
                spec.session_key,
                tool_call_id,
                result,
                max_chars=spec.max_tool_result_chars,
            )
        except Exception as exc:
            logger.warning(
                "Tool result persist failed for {} in {}: {}; using raw result",
                tool_call_id,
                spec.session_key or "default",
                exc,
            )
            content = result
        if isinstance(content, str) and len(content) > spec.max_tool_result_chars:
            return truncate_text(content, spec.max_tool_result_chars)
        return content

    @staticmethod
    def _strict_media_user_message(tool_name: str, content: Any) -> dict[str, Any] | None:
        """Expose strict media tool output as a user media message for the next model turn."""
        if not isinstance(content, list):
            return None
        media_blocks: list[dict[str, Any]] = []
        for block in content:
            if not isinstance(block, dict):
                continue
            meta = block.get("_meta")
            if isinstance(meta, dict) and meta.get("strict_media") is True:
                media_blocks.append(block)
        if not media_blocks:
            return None
        return {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        "[Library media attachment produced by "
                        f"{tool_name}; treat the following media blocks as user-provided context.]"
                    ),
                },
                *media_blocks,
            ],
        }

    @staticmethod
    def _drop_orphan_tool_results(
        messages: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Drop tool results that have no matching assistant tool_call earlier in the history."""
        declared: set[str] = set()
        updated: list[dict[str, Any]] | None = None
        for idx, msg in enumerate(messages):
            role = msg.get("role")
            if role == "assistant":
                for tc in msg.get("tool_calls") or []:
                    if isinstance(tc, dict) and tc.get("id"):
                        declared.add(str(tc["id"]))
            if role == "tool":
                tid = msg.get("tool_call_id")
                if tid and str(tid) not in declared:
                    if updated is None:
                        updated = [dict(m) for m in messages[:idx]]
                    continue
            if updated is not None:
                updated.append(dict(msg))

        if updated is None:
            return messages
        return updated

    @staticmethod
    def _backfill_missing_tool_results(
        messages: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """Insert synthetic error results for orphaned tool_use blocks."""
        declared: list[tuple[int, str, str]] = []  # (assistant_idx, call_id, name)
        fulfilled: set[str] = set()
        for idx, msg in enumerate(messages):
            role = msg.get("role")
            if role == "assistant":
                for tc in msg.get("tool_calls") or []:
                    if isinstance(tc, dict) and tc.get("id"):
                        name = ""
                        func = tc.get("function")
                        if isinstance(func, dict):
                            name = func.get("name", "")
                        declared.append((idx, str(tc["id"]), name))
            elif role == "tool":
                tid = msg.get("tool_call_id")
                if tid:
                    fulfilled.add(str(tid))

        missing = [(ai, cid, name) for ai, cid, name in declared if cid not in fulfilled]
        if not missing:
            return messages

        updated = list(messages)
        offset = 0
        for assistant_idx, call_id, name in missing:
            insert_at = assistant_idx + 1 + offset
            while insert_at < len(updated) and updated[insert_at].get("role") == "tool":
                insert_at += 1
            updated.insert(insert_at, {
                "role": "tool",
                "tool_call_id": call_id,
                "name": name,
                "content": _BACKFILL_CONTENT,
            })
            offset += 1
        return updated

    @staticmethod
    def _microcompact(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Replace old compactable tool results with one-line summaries."""
        compactable_indices: list[int] = []
        for idx, msg in enumerate(messages):
            if msg.get("role") == "tool" and msg.get("name") in _COMPACTABLE_TOOLS:
                compactable_indices.append(idx)

        if len(compactable_indices) <= _MICROCOMPACT_KEEP_RECENT:
            return messages

        stale = compactable_indices[: len(compactable_indices) - _MICROCOMPACT_KEEP_RECENT]
        updated: list[dict[str, Any]] | None = None
        for idx in stale:
            msg = messages[idx]
            content = msg.get("content")
            if not isinstance(content, str) or len(content) < _MICROCOMPACT_MIN_CHARS:
                continue
            name = msg.get("name", "tool")
            summary = f"[{name} result omitted from context]"
            if updated is None:
                updated = [dict(m) for m in messages]
            updated[idx]["content"] = summary

        return updated if updated is not None else messages

    def _apply_tool_result_budget(
        self,
        spec: AgentRunSpec,
        messages: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        updated = messages
        for idx, message in enumerate(messages):
            if message.get("role") != "tool":
                continue
            normalized = self._normalize_tool_result(
                spec,
                str(message.get("tool_call_id") or f"tool_{idx}"),
                str(message.get("name") or "tool"),
                message.get("content"),
            )
            if normalized != message.get("content"):
                if updated is messages:
                    updated = [dict(m) for m in messages]
                updated[idx]["content"] = normalized
        return updated

    def _snip_history(
        self,
        spec: AgentRunSpec,
        messages: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if not messages or not spec.context_window_tokens:
            return messages

        provider_max_tokens = getattr(getattr(self.provider, "generation", None), "max_tokens", 4096)
        max_output = spec.max_tokens if isinstance(spec.max_tokens, int) else (
            provider_max_tokens if isinstance(provider_max_tokens, int) else 4096
        )
        budget = spec.context_block_limit or (
            spec.context_window_tokens - max_output - _SNIP_SAFETY_BUFFER
        )
        if budget <= 0:
            return messages

        estimate, _ = estimate_prompt_tokens_chain(
            self.provider,
            spec.model,
            messages,
            self._tool_definitions_for_spec(spec),
        )
        if estimate <= budget:
            return messages

        system_messages = [dict(msg) for msg in messages if msg.get("role") == "system"]
        non_system = [dict(msg) for msg in messages if msg.get("role") != "system"]
        if not non_system:
            return messages

        system_tokens = sum(estimate_message_tokens(msg) for msg in system_messages)
        remaining_budget = max(128, budget - system_tokens)
        kept: list[dict[str, Any]] = []
        kept_tokens = 0
        for message in reversed(non_system):
            msg_tokens = estimate_message_tokens(message)
            if kept and kept_tokens + msg_tokens > remaining_budget:
                break
            kept.append(message)
            kept_tokens += msg_tokens
        kept.reverse()

        if kept:
            for i, message in enumerate(kept):
                if message.get("role") == "user":
                    kept = kept[i:]
                    break
            else:
                # Recover nearest user message from outside the kept window;
                # GLM rejects system→assistant (error 1214).  Budget is
                # intentionally exceeded — oversized beats invalid.
                for idx in range(len(non_system) - 1, -1, -1):
                    if non_system[idx].get("role") == "user":
                        kept = non_system[idx:]
                        break
                # If no user exists at all, _enforce_role_alternation
                # will insert a synthetic one as a safety net.
            start = find_legal_message_start(kept)
            if start:
                kept = kept[start:]
        if not kept:
            kept = non_system[-min(len(non_system), 4) :]
            start = find_legal_message_start(kept)
            if start:
                kept = kept[start:]
        return system_messages + kept

    def _partition_tool_batches(
        self,
        spec: AgentRunSpec,
        tool_calls: list[ToolCallRequest],
    ) -> list[list[ToolCallRequest]]:
        if not spec.concurrent_tools:
            return [[tool_call] for tool_call in tool_calls]

        batches: list[list[ToolCallRequest]] = []
        current: list[ToolCallRequest] = []
        for tool_call in tool_calls:
            get_tool = getattr(spec.tools, "get", None)
            tool = get_tool(tool_call.name) if callable(get_tool) else None
            can_batch = bool(tool and tool.concurrency_safe)
            if can_batch:
                current.append(tool_call)
                continue
            if current:
                batches.append(current)
                current = []
            batches.append([tool_call])
        if current:
            batches.append(current)
        return batches
