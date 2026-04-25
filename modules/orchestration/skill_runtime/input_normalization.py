from __future__ import annotations

from typing import Any

from modules.skill_lifecycle.skill_registry.models import ParsedSkill, SkillStepSpec
from modules.orchestration.skill_runtime.llm_agent_policy import policy_service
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
            required_inputs=["query"] if "query" in args else [],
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
                "allowed_fields": list(
                    dict.fromkeys(
                        [
                            *args.keys(),
                            "constraints",
                            "city",
                            "location",
                            "destination",
                            "to_city",
                            "from_city",
                            "date_range",
                            "travelers",
                        ]
                    )
                ),
            },
            risk_level=PolicyRisk.MEDIUM,
        ),
        fallback_inputs=args,
    )
    merged = _merge_args(args, decision.normalized_inputs or args)
    evidence = policy_service.evidence(decision)
    evidence["normalized_inputs"] = merged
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
        adapter_config = dict(merged.get("adapter_config") or {})
        constraints = merged.get("constraints")
        if isinstance(constraints, dict):
            for key in ("city", "location", "destination", "to_city", "from_city", "date_range", "travelers"):
                if constraints.get(key) not in (None, "") and adapter_config.get(key) in (None, ""):
                    adapter_config[key] = constraints[key]
        for key in ("city", "location", "destination", "to_city", "from_city", "date_range", "travelers"):
            if merged.get(key) not in (None, "") and adapter_config.get(key) in (None, ""):
                adapter_config[key] = merged[key]
        if adapter_config:
            merged["adapter_config"] = adapter_config
    return merged
