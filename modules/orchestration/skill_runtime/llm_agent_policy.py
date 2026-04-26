from __future__ import annotations

import asyncio
import inspect
import json
import os
import re
from datetime import datetime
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
from modules.orchestration.skill_runtime.contract_schema import (
    get_path,
    required_alternative_groups,
    required_path_groups,
)


PolicyFake = Callable[[PolicyContext], Awaitable[dict[str, Any] | None] | dict[str, Any] | None]

_TEST_FAKE: PolicyFake | None = None


def set_test_policy_fake(fake: PolicyFake | None) -> None:
    global _TEST_FAKE
    _TEST_FAKE = fake


class LLMAgentPolicyService:
    def __init__(self, *, timeout_seconds: float | None = None, min_confidence: float = 0.55) -> None:
        if timeout_seconds is None:
            try:
                timeout_seconds = float(os.environ.get("UNIFLO_LLM_AGENT_POLICY_TIMEOUT_SECONDS") or 45.0)
            except ValueError:
                timeout_seconds = 45.0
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
        decision = self._normalize_dialog_decision(decision, context)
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

    @staticmethod
    def _normalize_dialog_decision(
        decision: DialogPolicyDecision,
        context: PolicyContext,
    ) -> DialogPolicyDecision:
        if decision.allowed_action in context.allowed_actions:
            return decision
        mutation = str(decision.next_mutation or "").strip()
        action_aliases = {
            "execute_second_level_skill": "confirm_execution",
            "execute_first_level_skill": "confirm_execution",
            "execute_or_continue_confirmed_operation": "confirm_execution",
            "create_task_trigger": "confirm_execution",
            "install_remote_skill": "confirm_execution",
            "install_dependency": "confirm_execution",
        }
        alias = action_aliases.get(mutation)
        if alias and alias in context.allowed_actions:
            return decision.model_copy(update={"allowed_action": alias})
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
            blocked = self._argument_blocks(fallback, context)
            if blocked:
                return fallback.model_copy(
                    update={
                        "fallback_reason": "tool_argument_policy_unavailable",
                        "safety_blocks": blocked,
                    }
                )
            return fallback
        try:
            decision = ToolArgumentPolicyDecision.model_validate(raw)
        except Exception as exc:
            invalid = fallback.model_copy(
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
            blocked = self._argument_blocks(invalid, context)
            if blocked:
                return invalid.model_copy(update={"safety_blocks": blocked})
            return invalid
        blocked = self._argument_blocks(decision, context)
        if decision.confidence < self.min_confidence:
            blocked.append(
                SafetyBlock(
                    code="low_confidence",
                    message="Tool argument policy confidence is below threshold.",
                )
            )
        if blocked:
            if decision.source == PolicySource.LLM_AGENT and any(
                item.code == "missing_required_input" for item in blocked
            ):
                retry_context = context.model_copy(
                    update={
                        "known_inputs": {
                            **context.known_inputs,
                            **decision.normalized_inputs,
                            "provider_config": decision.provider_config,
                        },
                        "tool_context": {
                            **context.tool_context,
                            "retry_instruction": (
                                "The previous mapping omitted required contract fields. "
                                "Re-read schema_contract required groups and alternatives, "
                                "then return only contract-declared normalized_inputs/provider_config. "
                                "If the user text does not provide a required value, report missing_inputs."
                            ),
                        },
                    }
                )
                retry_raw = await self._proposal(retry_context)
                if retry_raw is not None:
                    try:
                        retry_decision = ToolArgumentPolicyDecision.model_validate(retry_raw)
                    except Exception:
                        retry_decision = None
                    if retry_decision is not None:
                        retry_blocks = self._argument_blocks(retry_decision, retry_context)
                        if retry_decision.confidence < self.min_confidence:
                            retry_blocks.append(
                                SafetyBlock(
                                    code="low_confidence",
                                    message="Tool argument policy confidence is below threshold.",
                                )
                            )
                        if not retry_blocks:
                            return retry_decision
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
            provider_config=decision.provider_config,
            resolver_evidence=decision.resolver_evidence,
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
        now = datetime.now().astimezone()
        context_payload = context.model_dump(mode="json")
        context_payload.setdefault(
            "runtime_context",
            {
                "current_date": now.date().isoformat(),
                "current_datetime": now.isoformat(timespec="seconds"),
                "timezone": now.tzname() or "",
            },
        )
        if not context_payload.get("runtime_context"):
            context_payload["runtime_context"] = {
                "current_date": now.date().isoformat(),
                "current_datetime": now.isoformat(timespec="seconds"),
                "timezone": now.tzname() or "",
            }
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
        elif context.policy_task == PolicyTask.RESOLVER:
            task_specific = (
                "For resolver tasks, use resolver_context and the target contract to produce only "
                "the structured values needed by the resolver. For geo_coordinates, return a short "
                "location value in normalized_inputs.location or provider_config.location, plus "
                "field_sources that cite the original user text. Exclude dates, times, dialog commands, "
                "and non-location constraints from location. If the place is missing or ambiguous, leave "
                "location empty and report missing_inputs or safety_blocks. "
            )
        else:
            task_specific = (
                "Use runtime_context.current_date/current_datetime when the active contract/schema "
                "asks for relative temporal values, but only emit fields declared by the provided "
                "contract. Treat field names, nesting, arrays, enums, required groups, and alternatives "
                "as schema-defined; do not rely on any fixed business field list. Do not put dialog "
                "confirmation text into business inputs. "
            )
        response = await llm.ask(
            [
                {
                    "role": "user",
                    "content": json.dumps(context_payload, ensure_ascii=False),
                }
            ],
            system_msgs=[
                {
                    "role": "system",
                    "content": (
                        "You are Uniflo's LLM-agent policy. Return JSON only. "
                "For dialog_intent return fields: decision, confidence, allowed_action, reason, "
                "missing_inputs, next_mutation, risk, source='llm_agent', model_provider, safety_blocks. "
                "For tool/provider/skill/command/resolver mapping return fields: normalized_inputs, provider_config, "
                        "resolver_evidence, field_sources, missing_inputs, schema_errors, confidence, reason, fallback_reason, safety_blocks, "
                        "source='llm_agent', model_provider. Do not invent unavailable facts. Do not authorize "
                        "mutations unless the current pending state explicitly allows that action. If tool_context "
                        "contains schema_contract, satisfy its required fields and alternatives from user_text or "
                        "known_inputs, or report missing_inputs instead of returning only unrelated fields."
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
                PolicyTask.RESOLVER,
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
        if payload.get("provider_config") is None or not isinstance(payload.get("provider_config"), dict):
            payload["provider_config"] = {}
        if payload.get("resolver_evidence") is None or not isinstance(payload.get("resolver_evidence"), list):
            payload["resolver_evidence"] = []
        else:
            payload["resolver_evidence"] = [
                item if isinstance(item, dict) else {"message": str(item)}
                for item in payload.get("resolver_evidence") or []
            ]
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
        if not isinstance(payload.get("confidence"), (int, float)):
            payload["confidence"] = {
                "high": 0.9,
                "medium": 0.65,
                "low": 0.3,
            }.get(str(payload.get("confidence") or "").strip().lower(), 0.0)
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
            if not get_path(decision.normalized_inputs, key) and not get_path(
                decision.provider_config, key
            ):
                blocks.append(
                    SafetyBlock(
                        code="missing_required_input",
                        message=f"Required input '{key}' is missing.",
                    )
                )
        schema_contract = context.tool_context.get("schema_contract")
        if isinstance(schema_contract, dict):
            groups = required_path_groups(
                schema_contract.get("input_schema"),
                schema_contract.get("provider_config_schema"),
            )
            alternatives = required_alternative_groups(
                schema_contract.get("input_schema"),
                schema_contract.get("provider_config_schema"),
            )
            value_context = {
                **(decision.normalized_inputs or {}),
                "adapter_config": {
                    **(decision.normalized_inputs.get("adapter_config") or {}),
                    **(decision.provider_config or {}),
                },
                "provider_config": decision.provider_config or {},
            }
            resolver_targets = {
                str(item)
                for item in (schema_contract.get("resolver_target_fields") or [])
                if str(item or "").strip()
            }
            for group in groups:
                if group and all(path in resolver_targets for path in group):
                    continue
                if any(
                    get_path(value_context, path)
                    or get_path(value_context.get("adapter_config") or {}, path)
                    or get_path(value_context.get("provider_config") or {}, path)
                    for path in group
                ):
                    continue
                blocks.append(
                    SafetyBlock(
                        code="missing_required_input",
                        message="Required input group is missing: " + " or ".join(group),
                    )
                )
            if alternatives and not any(
                all(
                    get_path(value_context, path)
                    or get_path(value_context.get("adapter_config") or {}, path)
                    or get_path(value_context.get("provider_config") or {}, path)
                    for path in group
                )
                for group in alternatives
            ):
                blocks.append(
                    SafetyBlock(
                        code="missing_required_input",
                        message=(
                            "One required input alternative is missing: "
                            + " | ".join(" + ".join(group) for group in alternatives)
                        ),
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
