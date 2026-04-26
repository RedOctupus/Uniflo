from __future__ import annotations

import asyncio
import inspect
import json
import os
import re
from typing import Any, Awaitable, Callable

from shared.schemas.llm_agent_policy import (
    DialogPolicyDecision,
    FieldSource,
    PolicyContext,
    PolicyEvidence,
    PolicyRisk,
    PolicySource,
    PolicyTask,
    SafetyBlock,
    SchemaError,
    ToolArgumentPolicyDecision,
)


PolicyFake = Callable[[PolicyContext], Awaitable[dict[str, Any] | None] | dict[str, Any] | None]

_TEST_FAKE: PolicyFake | None = None


def set_test_policy_fake(fake: PolicyFake | None) -> None:
    global _TEST_FAKE
    _TEST_FAKE = fake


class LLMAgentPolicyService:
    def __init__(self, *, timeout_seconds: float = 20.0, min_confidence: float = 0.55) -> None:
        self.timeout_seconds = timeout_seconds
        self.min_confidence = min_confidence

    async def decide_dialog(
        self,
        context: PolicyContext,
        *,
        fallback_decision: DialogPolicyDecision | None = None,
    ) -> DialogPolicyDecision:
        fallback = fallback_decision or DialogPolicyDecision(
            decision="ask_question_or_ambiguous",
            confidence=0.0,
            reason="No safe policy decision was available.",
            risk=context.risk_level,
            source=PolicySource.FALLBACK,
            fallback_reason="no_policy_decision",
        )
        raw = await self._proposal(context)
        if raw is None:
            return fallback.model_copy(update={"fallback_reason": fallback.fallback_reason or "llm_unavailable"})
        try:
            decision = DialogPolicyDecision.model_validate(raw)
        except Exception as exc:
            return fallback.model_copy(
                update={
                    "source": PolicySource.FALLBACK,
                    "fallback_reason": f"policy_invalid_json_or_schema:{exc}",
                    "safety_blocks": [
                        SafetyBlock(
                            code="schema_mismatch",
                            message="Dialog policy output did not match schema.",
                            blocked_mutation=fallback.next_mutation,
                        )
                    ],
                }
            )
        blocked = self._dialog_blocks(decision, context)
        if decision.confidence < self.min_confidence:
            blocked.append(
                SafetyBlock(
                    code="low_confidence",
                    message="Dialog policy confidence is below threshold.",
                    blocked_mutation=decision.next_mutation,
                )
            )
        if blocked:
            return fallback.model_copy(
                update={
                    "source": PolicySource.FALLBACK,
                    "fallback_reason": "dialog_policy_blocked",
                    "safety_blocks": blocked,
                }
            )
        return decision

    async def normalize_arguments(
        self,
        context: PolicyContext,
        *,
        fallback_inputs: dict[str, Any] | None = None,
    ) -> ToolArgumentPolicyDecision:
        fallback = ToolArgumentPolicyDecision(
            normalized_inputs=dict(fallback_inputs or context.known_inputs or {}),
            missing_inputs=[
                key for key in context.required_inputs if not (fallback_inputs or context.known_inputs or {}).get(key)
            ],
            confidence=0.45 if (fallback_inputs or context.known_inputs) else 0.0,
            reason="Deterministic guardrail fallback.",
            source=PolicySource.DETERMINISTIC_GUARDRAIL,
            fallback_reason="llm_unavailable",
        )
        raw = await self._proposal(context)
        if raw is None:
            return fallback
        try:
            decision = ToolArgumentPolicyDecision.model_validate(raw)
        except Exception as exc:
            return fallback.model_copy(
                update={
                    "source": PolicySource.FALLBACK,
                    "fallback_reason": f"policy_invalid_json_or_schema:{exc}",
                    "schema_errors": [
                        SchemaError(
                            field="policy_response",
                            error_code="schema_mismatch",
                            message="Tool argument policy output did not match schema.",
                        )
                    ],
                }
            )
        blocked = self._argument_blocks(decision, context)
        if decision.confidence < self.min_confidence:
            blocked.append(
                SafetyBlock(
                    code="low_confidence",
                    message="Tool argument policy confidence is below threshold.",
                )
            )
        if blocked:
            return fallback.model_copy(
                update={
                    "source": PolicySource.FALLBACK,
                    "fallback_reason": "tool_argument_policy_blocked",
                    "safety_blocks": blocked,
                    "schema_errors": decision.schema_errors,
                }
            )
        return decision

    def evidence(
        self,
        decision: DialogPolicyDecision | ToolArgumentPolicyDecision,
    ) -> dict[str, Any]:
        if isinstance(decision, DialogPolicyDecision):
            evidence = PolicyEvidence(
                policy_source=decision.source.value,
                model_provider=decision.model_provider,
                confidence=decision.confidence,
                fallback_reason=decision.fallback_reason,
                safety_blocks=[item.model_dump(mode="json") for item in decision.safety_blocks],
                allowed_action=decision.allowed_action,
                next_mutation=decision.next_mutation,
                risk=decision.risk.value,
            )
            return evidence.model_dump(mode="json")
        evidence = PolicyEvidence(
            policy_source=decision.source.value,
            model_provider=decision.model_provider,
            confidence=decision.confidence,
            normalized_inputs=decision.normalized_inputs,
            field_sources=[item.model_dump(mode="json") for item in decision.field_sources],
            schema_errors=[item.model_dump(mode="json") for item in decision.schema_errors],
            fallback_reason=decision.fallback_reason,
            safety_blocks=[item.model_dump(mode="json") for item in decision.safety_blocks],
        )
        return evidence.model_dump(mode="json")

    async def _proposal(self, context: PolicyContext) -> dict[str, Any] | None:
        if _TEST_FAKE is not None:
            raw = _TEST_FAKE(context)
            result = await raw if inspect.isawaitable(raw) else raw
            if result is not None:
                payload = {
                    **result,
                    "source": result.get("source")
                    or result.get("policy_source")
                    or PolicySource.TEST_FAKE.value,
                }
                payload = self._coerce_legacy_policy_payload(payload, context)
                payload = self._normalize_command_placeholder_aliases(payload, context)
                return self._sanitize_policy_payload(payload)
        if os.environ.get("PYTEST_CURRENT_TEST") and not self._pytest_llm_allowed():
            return None
        if not self._llm_available():
            return None
        try:
            raw_text = await asyncio.wait_for(self._ask_llm(context), timeout=self.timeout_seconds)
        except Exception:
            return None
        payload = self._json_object(raw_text)
        payload = self._coerce_legacy_policy_payload(payload, context)
        payload = self._normalize_command_placeholder_aliases(payload, context)
        return self._sanitize_policy_payload(payload) or None

    async def _ask_llm(self, context: PolicyContext) -> str:
        from modules.orchestration.runtime.llm_impl import LLM

        llm = LLM()
        task_specific = ""
        if context.policy_task == PolicyTask.COMMAND_PLACEHOLDERS:
            task_specific = (
                "For command_placeholders, inspect selected_command_template and detected_placeholders. "
                "Use the original user request, normalized acquisition need, remote candidate metadata, "
                "parsed Skill documentation, manifest schema, known inputs, and allowed_fields to map "
                "documentation placeholders to structured command inputs. LOCATION, City/State labels, "
                "<location>, [city], and {{location}} are location-like placeholders and must be filled "
                "only with a short city, place, destination, or location value. QUERY, [query], and "
                "{{query}} are query-like placeholders and should be filled with a concise search query "
                "without control wording such as please, run, use this skill, or install. Dates and times "
                "belong in date or date_range, never inside location or city. Return JSON with "
                "normalized_inputs, field_sources, missing_inputs, schema_errors, confidence, reason, "
                "fallback_reason, safety_blocks, source='llm_agent', and model_provider. If the command "
                "placeholder meaning or value is unclear, leave it out and report missing_inputs or "
                "safety_blocks instead of guessing. "
            )
        response = await llm.ask(
            [
                {
                    "role": "user",
                    "content": json.dumps(context.model_dump(mode="json"), ensure_ascii=False),
                }
            ],
            system_msgs=[
                {
                    "role": "system",
                    "content": (
                        "You are Uniflo's LLM-agent policy. Return JSON only. "
                        "For dialog_intent return fields: decision, confidence, allowed_action, reason, "
                        "missing_inputs, next_mutation, risk, source='llm_agent', model_provider, safety_blocks. "
                        "For tool/provider/skill/command mapping return fields: normalized_inputs, field_sources, "
                        "missing_inputs, schema_errors, confidence, reason, fallback_reason, safety_blocks, "
                        "source='llm_agent', model_provider. Do not invent unavailable facts. Do not authorize "
                        "mutations unless the current pending state explicitly allows that action."
                        + task_specific
                    ),
                }
            ],
            stream=False,
            temperature=0,
        )
        return str(response or "")

    @staticmethod
    def _llm_available() -> bool:
        try:
            from shared.config.backend_config import config

            llm_config = config.llm.get("default")
            return bool(
                llm_config
                and llm_config.model
                and llm_config.base_url
                and (
                    llm_config.api_key
                    or llm_config.api_type == "aws"
                    or llm_config.base_url.startswith(("http://127.0.0.1", "http://localhost"))
                )
            )
        except Exception:
            return False

    @staticmethod
    def _pytest_llm_allowed() -> bool:
        try:
            from shared.config.backend_config import config

            llm_config = config.llm.get("default")
            return bool(
                llm_config
                and str(llm_config.model or "").startswith("fake")
                and str(llm_config.base_url or "").startswith(("http://127.0.0.1", "http://localhost"))
            )
        except Exception:
            return False

    @staticmethod
    def _json_object(raw: str) -> dict[str, Any]:
        text = (raw or "").strip()
        match = re.search(r"\{.*\}", text, flags=re.S)
        if match:
            text = match.group(0)
        try:
            parsed = json.loads(text)
        except Exception:
            return {}
        return parsed if isinstance(parsed, dict) else {}

    @staticmethod
    def _coerce_legacy_policy_payload(
        payload: dict[str, Any], context: PolicyContext
    ) -> dict[str, Any]:
        if "source" not in payload and isinstance(payload.get("policy_source"), str):
            payload["source"] = payload["policy_source"]
        if (
            context.policy_task
            in {
                PolicyTask.TOOL_ARGUMENTS,
                PolicyTask.SKILL_INPUTS,
                PolicyTask.PROVIDER_CONFIG,
                PolicyTask.COMMAND_PLACEHOLDERS,
            }
            and "normalized_inputs" not in payload
            and isinstance(payload.get("args"), dict)
        ):
            return {
                "normalized_inputs": payload.get("args") or {},
                "field_sources": field_sources_for(payload.get("args") or {}, source_type="llm_agent"),
                "missing_inputs": payload.get("missing_inputs") or [],
                "schema_errors": payload.get("schema_errors") or [],
                "confidence": payload.get("confidence", 0.0),
                "reason": payload.get("reason") or "Legacy args policy payload.",
                "fallback_reason": payload.get("fallback_reason") or "",
                "safety_blocks": payload.get("safety_blocks") or [],
                "source": payload.get("source") or PolicySource.LLM_AGENT.value,
                "model_provider": payload.get("model_provider") or "legacy_llm_payload",
            }
        return payload

    @staticmethod
    def _normalize_command_placeholder_aliases(
        payload: dict[str, Any], context: PolicyContext
    ) -> dict[str, Any]:
        if context.policy_task != PolicyTask.COMMAND_PLACEHOLDERS:
            return payload
        inputs = payload.get("normalized_inputs")
        if not isinstance(inputs, dict):
            for key in ("args", "parameters", "inputs"):
                if isinstance(payload.get(key), dict):
                    inputs = payload[key]
                    break
        if not isinstance(inputs, dict):
            return payload
        aliases = {
            "location": "location",
            "loc": "location",
            "place": "location",
            "where": "location",
            "destination": "destination",
            "city": "city",
            "city_state": "location",
            "state": "location",
            "query": "query",
            "search_query": "search_query",
            "keyword": "keyword",
            "keywords": "keyword",
            "date": "date",
            "time": "date_range",
            "date_range": "date_range",
            "daterange": "date_range",
            "start_date": "start_date",
            "end_date": "end_date",
        }
        normalized: dict[str, Any] = {}
        for key, value in inputs.items():
            canonical_key = aliases.get(
                re.sub(r"[^a-z0-9]+", "_", str(key or "").lower()).strip("_"),
                key,
            )
            if canonical_key not in normalized or normalized.get(canonical_key) in (None, ""):
                normalized[canonical_key] = value
        payload = dict(payload)
        payload["normalized_inputs"] = normalized
        return payload

    @staticmethod
    def _sanitize_policy_payload(payload: dict[str, Any]) -> dict[str, Any]:
        if "normalized_inputs" not in payload and isinstance(payload.get("parameters"), dict):
            payload["normalized_inputs"] = payload.get("parameters") or {}
        if "normalized_inputs" not in payload and isinstance(payload.get("inputs"), dict):
            payload["normalized_inputs"] = payload.get("inputs") or {}
        if payload.get("normalized_inputs") is None or not isinstance(
            payload.get("normalized_inputs"), dict
        ):
            payload["normalized_inputs"] = {}
        if isinstance(payload.get("field_sources"), dict):
            payload["field_sources"] = field_sources_for(
                payload.get("normalized_inputs") or payload.get("args") or {},
                source_type="llm_agent",
            )
        if payload.get("field_sources") is None or not isinstance(payload.get("field_sources"), list):
            payload["field_sources"] = []
        if payload.get("missing_inputs") is None or not isinstance(payload.get("missing_inputs"), list):
            payload["missing_inputs"] = []
        if payload.get("schema_errors") is None or not isinstance(payload.get("schema_errors"), list):
            payload["schema_errors"] = []
        if payload.get("safety_blocks") is None or not isinstance(payload.get("safety_blocks"), list):
            payload["safety_blocks"] = []
        for key in ("reason", "fallback_reason", "model_provider", "allowed_action", "next_mutation"):
            if payload.get(key) is None:
                payload[key] = ""
            elif not isinstance(payload.get(key), str):
                payload[key] = json.dumps(payload.get(key), ensure_ascii=False, sort_keys=True)
        return payload

    @staticmethod
    def _dialog_blocks(decision: DialogPolicyDecision, context: PolicyContext) -> list[SafetyBlock]:
        blocks: list[SafetyBlock] = []
        if decision.allowed_action and decision.allowed_action not in context.allowed_actions:
            blocks.append(
                SafetyBlock(
                    code="disallowed_action",
                    message=f"Action '{decision.allowed_action}' is not allowed in the current pending state.",
                    blocked_mutation=decision.next_mutation,
                )
            )
        if decision.safety_blocks:
            blocks.extend(decision.safety_blocks)
        return blocks

    @staticmethod
    def _argument_blocks(
        decision: ToolArgumentPolicyDecision, context: PolicyContext
    ) -> list[SafetyBlock]:
        blocks: list[SafetyBlock] = list(decision.safety_blocks)
        for key in context.required_inputs:
            if not decision.normalized_inputs.get(key):
                blocks.append(
                    SafetyBlock(
                        code="missing_required_input",
                        message=f"Required input '{key}' is missing.",
                    )
                )
        allowed = set(context.tool_context.get("allowed_fields") or [])
        if allowed:
            for key in decision.normalized_inputs:
                if key not in allowed:
                    blocks.append(
                        SafetyBlock(
                            code="schema_mismatch",
                            message=f"Field '{key}' is not accepted by the target schema.",
                        )
                    )
        return blocks


policy_service = LLMAgentPolicyService()


def field_sources_for(inputs: dict[str, Any], *, source_type: str = "fallback") -> list[FieldSource]:
    return [
        FieldSource(
            field=str(key),
            value_summary=str(value)[:120],
            source_type=source_type,
            confidence=0.6,
        )
        for key, value in inputs.items()
        if value not in (None, "")
    ]
