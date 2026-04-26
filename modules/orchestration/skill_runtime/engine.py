"""Sequential Skill execution with workspace persistence."""

from __future__ import annotations

import json
import re
import uuid
from pathlib import Path
from typing import Any, Dict
from urllib.parse import quote_plus

from modules.orchestration.runtime.tools.base import ToolResult
from modules.skill_lifecycle.skill_registry.models import ParsedSkill, SkillStepSpec
from modules.orchestration.skill_runtime.models import ExecutionReport, StepRunRecord, StepStatus
from modules.orchestration.skill_runtime.input_normalization import normalize_tool_args_with_llm
from modules.orchestration.skill_runtime.registry import SkillToolRegistry
from shared.config.backend_config import WORKSPACE_ROOT
from shared.utils.logger import logger


def substitute_inputs(obj: Any, inputs: Dict[str, Any]) -> Any:
    if not inputs:
        return obj
    if isinstance(obj, str):
        exact = re.fullmatch(r"\{\{([A-Za-z0-9_]+)\}\}", obj.strip())
        if exact:
            key = exact.group(1)
            if key in inputs:
                return inputs[key]
        out = obj
        for key, value in inputs.items():
            out = out.replace("{{" + key + "}}", str(value))
        out = _substitute_common_cli_placeholders(out, inputs)
        return out
    if isinstance(obj, dict):
        return {key: substitute_inputs(value, inputs) for key, value in obj.items()}
    if isinstance(obj, list):
        return [substitute_inputs(item, inputs) for item in obj]
    return obj


def _substitute_common_cli_placeholders(text: str, inputs: Dict[str, Any]) -> str:
    """Fill common documentation-style CLI placeholders used by remote skills."""

    replacements = {
        "LOCATION": _first_input(inputs, "location", "city", "destination", "query"),
        "CITY": _first_input(inputs, "city", "location", "destination", "query"),
        "DESTINATION": _first_input(inputs, "destination", "city", "location", "query"),
        "QUERY": _first_input(inputs, "query", "search_query", "keyword"),
        "KEYWORD": _first_input(inputs, "keyword", "query", "search_query"),
    }
    out = text
    for placeholder, value in replacements.items():
        if not value:
            continue
        replacement = quote_plus(str(value).strip())
        out = re.sub(rf"\b{placeholder}\b", replacement, out)
    return out


def _first_input(inputs: Dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = inputs.get(key)
        if value not in (None, ""):
            return str(value)
    return ""


def _stringify_tool_result(result: Any) -> str:
    if result is None:
        return ""
    if isinstance(result, ToolResult):
        if result.error:
            return f"ERROR: {result.error}"
        return str(result.output or "")
    if isinstance(result, dict):
        return json.dumps(result, ensure_ascii=False, indent=2)
    return str(result)


class SkillExecutionEngine:
    def __init__(self, registry: SkillToolRegistry):
        self._registry = registry

    async def run(
        self,
        parsed: ParsedSkill,
        inputs: Dict[str, Any] | None = None,
        run_id: str | None = None,
    ) -> ExecutionReport:
        inputs = dict(inputs or {})
        rid = run_id or uuid.uuid4().hex[:12]
        out_dir = WORKSPACE_ROOT / "skill_runs" / rid
        out_dir.mkdir(parents=True, exist_ok=True)

        records: list[StepRunRecord] = []
        if not parsed.steps:
            report = ExecutionReport(
                run_id=rid,
                skill_name=parsed.name,
                inputs=inputs,
                steps=[],
                success=False,
                summary="No executable steps in SKILL (add JSON skill-exec block or bash fences).",
                result_path=str(out_dir.relative_to(WORKSPACE_ROOT) / "report.json"),
            )
            self._save_report(out_dir, report)
            return report

        all_ok = True
        for step in parsed.steps:
            sid = step.id or step.tool
            rec = StepRunRecord(
                step_id=sid,
                tool=step.tool,
                status=StepStatus.RUNNING,
            )
            try:
                args = substitute_inputs(dict(step.args), inputs)
                args = await normalize_tool_args_with_llm(
                    tool_name=step.tool,
                    args=args,
                    user_inputs=inputs,
                    parsed_skill=parsed,
                    step=step,
                )
                raw = await self._registry.invoke(step.tool, args)

                # Check for explicit failure in ToolResult
                if hasattr(raw, "success") and not raw.success:
                    all_ok = False
                    rec.status = StepStatus.FAILED
                    err_sum = getattr(raw, "error_summary", None)
                    err_msg = getattr(raw, "error", None)
                    rec.error = (
                        err_sum
                        if err_sum
                        else (
                            err_msg
                            if err_msg
                            else _stringify_tool_result(raw)[: self._max_observe()]
                        )
                    )
                else:
                    rec.status = StepStatus.SUCCESS
                    uvr = getattr(raw, "user_visible_result", None)
                    rec.output = (
                        str(uvr)
                        if uvr is not None
                        else _stringify_tool_result(raw)[: self._max_observe()]
                    )

            except Exception as exc:
                all_ok = False
                rec.status = StepStatus.FAILED
                rec.error = str(exc)
                logger.exception("skill.engine: step failed %s", sid)
            records.append(rec)

            # Stop execution on first failure
            if not all_ok:
                break

        rel = out_dir.relative_to(WORKSPACE_ROOT)
        report = ExecutionReport(
            run_id=rid,
            skill_name=parsed.name,
            inputs=inputs,
            steps=records,
            success=all_ok,
            summary=f"Finished {len(records)} step(s), success={all_ok}",
            result_path=str(rel / "report.json"),
        )
        self._save_report(out_dir, report)
        return report

    @staticmethod
    def _max_observe() -> int:
        return 10000

    @staticmethod
    def _save_report(out_dir: Path, report: ExecutionReport) -> None:
        path = out_dir / "report.json"
        path.write_text(report.model_dump_json(indent=2), encoding="utf-8")
        logger.info("skill.engine: wrote %s", path)
