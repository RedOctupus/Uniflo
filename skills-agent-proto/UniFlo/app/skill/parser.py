"""Parse SKILL.md into ParsedSkill: JSON execution block, or CLI fallback."""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional

from app.logger import logger
from app.skill.models import ParsedSkill, SkillParameterSpec, SkillStepSpec

# Reuse fenced bash extraction for skills without a JSON plan.
from app.tool.skillsmp_tool import _extract_cli_commands_from_skill_md


def _extract_front_matter_block(text: str) -> Optional[str]:
    m = re.search(r"^---\s*$\n(.*?)\n---\s*$", text, flags=re.DOTALL | re.MULTILINE)
    return m.group(1) if m else None


def _parse_simple_front_matter(block: str) -> Dict[str, str]:
    """Key: value lines (first colon)."""
    out: Dict[str, str] = {}
    for line in block.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k:
            out[k] = v
    return out


def _try_load_json_object(blob: str) -> Optional[Dict[str, Any]]:
    blob = blob.strip()
    if not blob:
        return None
    try:
        data = json.loads(blob)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def _extract_json_execution_blocks(markdown: str) -> List[Dict[str, Any]]:
    """
    Find fenced JSON blocks that define a skill execution plan.

    Supported labels (fence info string):
    - ```json
    - ```skill-exec
    - ```skill-execution
    """
    candidates: List[Dict[str, Any]] = []
    pattern = re.compile(
        r"```\s*(?:json|skill-exec|skill-execution)?\s*\n(.*?)```",
        re.DOTALL | re.IGNORECASE,
    )
    for m in pattern.finditer(markdown):
        inner = m.group(1) or ""
        data = _parse_execution_json_block(inner)
        if data:
            candidates.append(data)
    return candidates


def _parse_execution_json_block(blob: str) -> Optional[Dict[str, Any]]:
    data = _try_load_json_object(blob)
    if not data:
        return None
    # Accept either top-level { "steps": [...] } or { "skill": { "steps": ... } }
    if "steps" in data and isinstance(data["steps"], list):
        return data
    inner = data.get("skill") or data.get("execution")
    if isinstance(inner, dict) and isinstance(inner.get("steps"), list):
        return inner
    return None


def _dicts_to_steps(raw_steps: List[Any]) -> List[SkillStepSpec]:
    out: List[SkillStepSpec] = []
    for i, item in enumerate(raw_steps):
        if not isinstance(item, dict):
            continue
        tool = item.get("tool") or item.get("name")
        if not tool:
            continue
        args = item.get("args") or item.get("arguments") or {}
        if not isinstance(args, dict):
            args = {}
        sid = str(item.get("id") or item.get("step") or f"step_{i+1}")
        desc = str(item.get("description") or item.get("desc") or "")
        out.append(SkillStepSpec(id=sid, tool=str(tool), args=args, description=desc))
    return out


def _dicts_to_params(raw: Any) -> List[SkillParameterSpec]:
    if not isinstance(raw, dict):
        return []
    out: List[SkillParameterSpec] = []
    # Shape: { "input_file": { "type": "string", "description": "..." } }
    for name, spec in raw.items():
        if isinstance(spec, dict):
            out.append(
                SkillParameterSpec(
                    name=name,
                    description=str(spec.get("description") or ""),
                    type=str(spec.get("type") or "string"),
                    default_value=(
                        str(spec["default"]) if spec.get("default") is not None else None
                    ),
                )
            )
        else:
            out.append(SkillParameterSpec(name=name, description=str(spec)))
    return out


def parse_skill_markdown(markdown: str) -> ParsedSkill:
    """
    Parse SKILL.md content.

    Priority:
    1) First JSON fenced block that contains a ``steps`` array (machine-runnable).
    2) YAML front matter name/description + parameters if present.
    3) Fallback: extract ```bash``` lines as sequential ``command_execute`` steps.
    """
    text = markdown or ""
    name, description = "", ""

    fm = _extract_front_matter_block(text)
    if fm:
        meta = _parse_simple_front_matter(fm)
        name = meta.get("name") or name
        description = meta.get("description") or description

    exec_payloads = _extract_json_execution_blocks(text)
    steps: List[SkillStepSpec] = []
    params: List[SkillParameterSpec] = []

    for payload in exec_payloads:
        raw_steps = payload.get("steps") or []
        if isinstance(raw_steps, list) and raw_steps:
            steps.extend(_dicts_to_steps(raw_steps))
        p = payload.get("parameters")
        if isinstance(p, dict) and p:
            params.extend(_dicts_to_params(p))

    fallback_cli = False
    if not steps:
        cmds = _extract_cli_commands_from_skill_md(text, max_commands=10)
        if cmds:
            fallback_cli = True
            for i, cmd in enumerate(cmds):
                steps.append(
                    SkillStepSpec(
                        id=f"cli_{i+1}",
                        tool="command_execute",
                        args={"command": cmd, "allow_unsafe": True},
                        description="Extracted from SKILL.md fenced bash block",
                    )
                )
            logger.info(
                "skill.parser: no JSON steps found; synthesized %d CLI step(s) from bash fences",
                len(steps),
            )

    return ParsedSkill(
        name=name,
        description=description,
        parameters=params,
        steps=steps,
        fallback_cli=fallback_cli,
        raw_markdown=text,
    )
