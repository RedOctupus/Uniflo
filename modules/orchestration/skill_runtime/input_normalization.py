from __future__ import annotations

from typing import Any

from modules.skill_lifecycle.skill_registry.models import ParsedSkill, SkillStepSpec
from modules.orchestration.skill_runtime.llm_agent_policy import policy_service
from modules.orchestration.skill_runtime.resolvers import apply_resolvers
from modules.orchestration.skill_runtime.contract_schema import (
    apply_provider_mappings,
    required_paths,
    schema_field_names,
)
from shared.schemas.llm_agent_policy import PolicyContext, PolicyRisk, PolicyTask


async def normalize_tool_args_with_llm(
    *,
    tool_name: str,
    args: dict[str, Any],
    user_inputs: dict[str, Any] | None = None,
    parsed_skill: ParsedSkill | None = None,
    step: SkillStepSpec | None = None,
    timeout_seconds: float = 20.0,
) -> dict[str, Any]:
    normalized, _evidence = await normalize_tool_args_with_policy(
        tool_name=tool_name,
        args=args,
        user_inputs=user_inputs,
        parsed_skill=parsed_skill,
        step=step,
        timeout_seconds=timeout_seconds,
    )
    return normalized


async def normalize_tool_args_with_policy(
    *,
    tool_name: str,
    args: dict[str, Any],
    user_inputs: dict[str, Any] | None = None,
    parsed_skill: ParsedSkill | None = None,
    step: SkillStepSpec | None = None,
    timeout_seconds: float = 20.0,
) -> tuple[dict[str, Any], dict[str, Any]]:
    pre_resolved = _pre_resolved_resolver_args(args, user_inputs or {})
    if pre_resolved is not None:
        return pre_resolved, {
            "policy_source": "deterministic_guardrail",
            "normalized_inputs": pre_resolved,
            "provider_config": dict(pre_resolved.get("adapter_config") or {}),
            "resolver_evidence": list((user_inputs or {}).get("resolver_evidence") or []),
            "fallback_reason": "resolver_targets_pre_resolved",
            "safety_blocks": [],
        }
    if not _should_normalize(args):
        return args, {
            "policy_source": "deterministic_guardrail",
            "normalized_inputs": args,
            "fallback_reason": "normalization_not_required",
            "safety_blocks": [],
        }
    decision = await policy_service.normalize_arguments(
        PolicyContext(
            policy_task=PolicyTask.TOOL_ARGUMENTS,
            user_text=str((user_inputs or {}).get("query") or args.get("query") or ""),
            known_inputs=args,
            required_inputs=_required_inputs_from_tool_contract(args),
            skill_context={
                "skill_name": parsed_skill.name if parsed_skill else "",
                "skill_description": parsed_skill.description if parsed_skill else "",
                "skill_parameters": [
                    item.model_dump(mode="json")
                    for item in (parsed_skill.parameters if parsed_skill else [])
                ],
                "step_tool": step.tool if step else tool_name,
                "step_description": step.description if step else "",
            },
            tool_context={
                "tool_name": tool_name,
                "allowed_fields": _allowed_fields_from_tool_contract(
                    args,
                    parsed_skill=parsed_skill,
                ),
                "schema_contract": {
                    "input_schema": _parsed_skill_input_schema(parsed_skill),
                    "provider_config_schema": args.get("provider_config_schema") or {},
                    "resolver_target_fields": sorted(_resolver_target_fields(args)),
                },
            },
            risk_level=PolicyRisk.MEDIUM,
        ),
        fallback_inputs=args,
    )
    policy_inputs = dict(decision.normalized_inputs or args)
    if decision.provider_config:
        current_adapter_config = policy_inputs.get("adapter_config")
        if not isinstance(current_adapter_config, dict):
            current_adapter_config = {}
        policy_inputs["adapter_config"] = {
            **current_adapter_config,
            **decision.provider_config,
        }
    merged = _merge_args(args, policy_inputs)
    merged = apply_provider_mappings(merged, args.get("provider_config_schema") or {})
    resolver_declarations = []
    if isinstance(args.get("resolvers"), list):
        resolver_declarations = [item for item in args.get("resolvers") or [] if isinstance(item, dict)]
    if resolver_declarations:
        merged, resolver_evidence, resolver_errors = await apply_resolvers(
            inputs=merged,
            resolver_declarations=resolver_declarations,
        )
        merged = apply_provider_mappings(merged, args.get("provider_config_schema") or {})
    else:
        resolver_evidence = []
        resolver_errors = []
    evidence = policy_service.evidence(decision)
    evidence["normalized_inputs"] = merged
    evidence["provider_config"] = dict(merged.get("adapter_config") or {})
    evidence["resolver_evidence"] = resolver_evidence
    if resolver_errors:
        evidence["safety_blocks"] = [
            *(evidence.get("safety_blocks") or []),
            *[
                {
                    "code": item.get("error_code") or "resolver_failed",
                    "message": item.get("message") or "Resolver failed.",
                    "recoverable": True,
                }
                for item in resolver_errors
            ],
        ]
    return merged, evidence


def _should_normalize(args: dict[str, Any]) -> bool:
    if str(args.get("adapter_name") or "").strip().lower() == "mock":
        return False
    query = str(args.get("query") or "")
    if not query.strip():
        return False
    if len(query) < 4:
        return False
    return True


def _merge_args(original: dict[str, Any], normalized: dict[str, Any]) -> dict[str, Any]:
    merged = dict(original)
    for key, value in normalized.items():
        if value is None:
            continue
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = {**merged[key], **value}
        else:
            merged[key] = value
    if str(merged.get("adapter_name") or "").strip().lower() != "mock":
        current_adapter_config = merged.get("adapter_config")
        adapter_config = dict(current_adapter_config) if isinstance(current_adapter_config, dict) else {}
        constraints = merged.get("constraints")
        if isinstance(constraints, dict):
            for key in _adapter_passthrough_fields(merged):
                if constraints.get(key) not in (None, "") and adapter_config.get(key) in (None, ""):
                    adapter_config[key] = constraints[key]
        for key in _adapter_passthrough_fields(merged):
            if merged.get(key) not in (None, "") and adapter_config.get(key) in (None, ""):
                adapter_config[key] = merged[key]
        if adapter_config:
            merged["adapter_config"] = adapter_config
    if "resolvers" in merged:
        merged.pop("resolvers", None)
    return merged


def _allowed_fields_from_tool_contract(
    args: dict[str, Any],
    *,
    parsed_skill: ParsedSkill | None = None,
) -> list[str]:
    fields: list[str] = []

    def add(value: Any) -> None:
        text = str(value or "").strip()
        if text and text not in fields:
            fields.append(text)

    for key in args:
        add(key)
    for parameter in (parsed_skill.parameters if parsed_skill else []):
        add(parameter.name)
    for container_name in ("adapter_config", "constraints"):
        container = args.get(container_name)
        if isinstance(container, dict):
            for key in container:
                add(key)
    for key in schema_field_names(
        _parsed_skill_input_schema(parsed_skill),
        args.get("provider_config_schema") if isinstance(args.get("provider_config_schema"), dict) else {},
    ):
        add(key)
    for resolver in args.get("resolvers") or []:
        if not isinstance(resolver, dict):
            continue
        for group_name in ("source_fields", "target_fields", "provider_fields"):
            values = resolver.get(group_name) or []
            if isinstance(values, dict):
                values = values.keys()
            if isinstance(values, (list, tuple, set)):
                for key in values:
                    add(key)
    add("constraints")
    add("adapter_config")
    return fields


def _required_inputs_from_tool_contract(args: dict[str, Any]) -> list[str]:
    required: list[str] = []

    def add(value: Any) -> None:
        text = str(value or "").strip()
        if text and text not in required:
            required.append(text)

    if "query" in args:
        add("query")
    provider_schema = args.get("provider_config_schema")
    if isinstance(provider_schema, dict):
        resolver_targets = _resolver_target_fields(args)
        for key in required_paths(provider_schema):
            if key in resolver_targets:
                continue
            add(key)
    return required


def _resolver_target_fields(args: dict[str, Any]) -> set[str]:
    targets: set[str] = set()
    for resolver in args.get("resolvers") or []:
        if not isinstance(resolver, dict):
            continue
        for group_name in ("target_fields", "provider_fields"):
            values = resolver.get(group_name) or []
            if isinstance(values, dict):
                values = values.keys()
            if isinstance(values, (list, tuple, set)):
                for key in values:
                    text = str(key or "").strip()
                    if text:
                        targets.add(text)
    return targets


def _parsed_skill_input_schema(parsed_skill: ParsedSkill | None) -> dict[str, Any]:
    if parsed_skill is None:
        return {}
    properties: dict[str, Any] = {}
    required: list[str] = []
    for parameter in parsed_skill.parameters or []:
        properties[parameter.name] = parameter.model_dump(mode="json")
        if getattr(parameter, "required", False):
            required.append(parameter.name)
    return {"properties": properties, "required": required}


def _adapter_passthrough_fields(args: dict[str, Any]) -> list[str]:
    control_fields = {
        "platform",
        "category",
        "domain",
        "resource",
        "query",
        "adapter_name",
        "adapter_config",
        "constraints",
        "ttl_seconds",
        "force_refresh",
        "max_retries",
        "min_interval_seconds",
        "resolvers",
        "provider_config_schema",
    }
    return [
        key
        for key in _allowed_fields_from_tool_contract(args)
        if key not in control_fields
    ]


def _pre_resolved_resolver_args(
    args: dict[str, Any],
    user_inputs: dict[str, Any],
) -> dict[str, Any] | None:
    resolver_declarations = [
        item for item in (args.get("resolvers") or []) if isinstance(item, dict)
    ]
    if not resolver_declarations:
        return None
    current_adapter_config = args.get("adapter_config")
    adapter_config = dict(current_adapter_config) if isinstance(current_adapter_config, dict) else {}
    upstream_adapter_config = (
        user_inputs.get("adapter_config") if isinstance(user_inputs.get("adapter_config"), dict) else {}
    )
    for key, value in upstream_adapter_config.items():
        if value not in (None, ""):
            adapter_config[key] = value
    merged = dict(args)
    resolver_fields: list[str] = []
    for declaration in resolver_declarations:
        values = declaration.get("target_fields") or declaration.get("provider_fields") or []
        if isinstance(values, dict):
            values = values.keys()
        if isinstance(values, (list, tuple, set)):
            for item in values:
                text = str(item or "").strip()
                if text and text not in resolver_fields:
                    resolver_fields.append(text)
    for key in resolver_fields:
        value = user_inputs.get(key)
        if value not in (None, ""):
            merged[key] = value
            adapter_config[key] = value
    for declaration in resolver_declarations:
        target_fields = [
            str(item)
            for item in (declaration.get("target_fields") or [])
            if str(item or "").strip()
        ]
        if not target_fields:
            continue
        satisfied = all(
            adapter_config.get(field) not in (None, "") or merged.get(field) not in (None, "")
            for field in target_fields
        )
        if not satisfied:
            return None
    if adapter_config:
        merged["adapter_config"] = adapter_config
    merged.pop("resolvers", None)
    return merged
