from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from modules.skill_lifecycle.skill_registry.models import ParsedSkill, SkillStepSpec


async def normalize_tool_args_with_llm(
    *,
    tool_name: str,
    args: dict[str, Any],
    user_inputs: dict[str, Any] | None = None,
    parsed_skill: ParsedSkill | None = None,
    step: SkillStepSpec | None = None,
    timeout_seconds: float = 20.0,
) -> dict[str, Any]:
    if not _should_normalize(args):
        return args
    if not _llm_available():
        return args
    try:
        normalized = await asyncio.wait_for(
            _ask_llm_to_normalize(
                tool_name=tool_name,
                args=args,
                user_inputs=user_inputs or {},
                parsed_skill=parsed_skill,
                step=step,
            ),
            timeout=timeout_seconds,
        )
    except Exception:
        return args
    return normalized or args


def _should_normalize(args: dict[str, Any]) -> bool:
    if str(args.get("adapter_name") or "").strip().lower() == "mock":
        return False
    query = str(args.get("query") or "")
    if not query.strip():
        return False
    if len(query) < 4:
        return False
    return bool(re.search(r"[\u4e00-\u9fff]", query))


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


async def _ask_llm_to_normalize(
    *,
    tool_name: str,
    args: dict[str, Any],
    user_inputs: dict[str, Any],
    parsed_skill: ParsedSkill | None,
    step: SkillStepSpec | None,
) -> dict[str, Any]:
    from modules.orchestration.runtime.llm_impl import LLM

    skill_context = {
        "skill_name": parsed_skill.name if parsed_skill else "",
        "skill_description": parsed_skill.description if parsed_skill else "",
        "skill_parameters": [
            item.model_dump(mode="json") for item in (parsed_skill.parameters if parsed_skill else [])
        ],
        "step_tool": step.tool if step else tool_name,
        "step_description": step.description if step else "",
    }
    llm = LLM()
    raw = await llm.ask(
        [
            {
                "role": "user",
                "content": json.dumps(
                    {
                        "tool_name": tool_name,
                        "current_args": args,
                        "user_inputs": user_inputs,
                        "skill_context": skill_context,
                    },
                    ensure_ascii=False,
                ),
            }
        ],
        system_msgs=[
            {
                "role": "system",
                "content": (
                    "You normalize natural-language user requests into tool arguments for skill execution. "
                    "Return JSON only: {\"args\": object, \"confidence\": number, \"changed_fields\": array, \"reason\": string}. "
                    "Preserve the user's intent. Do not invent unavailable facts. "
                    "Use the current tool arguments as the target schema. "
                    "For data_ingest_fetch, put extracted constraints such as city, location, destination, date_range, travelers into the fields the tool can actually consume. "
                    "If provider mode uses adapter_config, copy provider-facing constraints there too. "
                    "For geocoding/weather/search providers, normalize non-English place names into provider-searchable names in adapter_config.location while preserving the original query."
                ),
            }
        ],
        stream=False,
        temperature=0,
    )
    payload = _json_object(raw)
    confidence = float(payload.get("confidence") or 0)
    normalized_args = payload.get("args")
    if confidence < 0.55 or not isinstance(normalized_args, dict):
        return args
    return _merge_args(args, normalized_args)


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
