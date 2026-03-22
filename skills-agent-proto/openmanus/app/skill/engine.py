"""Sequential Skill execution with workspace persistence."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict

from app.config import WORKSPACE_ROOT
from app.logger import logger
from app.skill.models import (
    ExecutionReport,
    ParsedSkill,
    StepRunRecord,
    StepStatus,
)
from app.skill.registry import SkillToolRegistry
from app.tool.base import ToolResult


def substitute_inputs(obj: Any, inputs: Dict[str, Any]) -> Any:
    """Replace ``{{param}}`` placeholders in strings (recursive)."""

    if not inputs:
        return obj
    if isinstance(obj, str):
        out = obj
        for k, v in inputs.items():
            out = out.replace("{{" + k + "}}", str(v))
        return out
    if isinstance(obj, dict):
        return {k: substitute_inputs(v, inputs) for k, v in obj.items()}
    if isinstance(obj, list):
        return [substitute_inputs(x, inputs) for x in obj]
    return obj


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
    """
    Runs ``ParsedSkill.steps`` in order via :class:`SkillToolRegistry`.

    Persists ``report.json`` under ``workspace/skill_runs/<run_id>/``.
    """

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
            rep = ExecutionReport(
                run_id=rid,
                skill_name=parsed.name,
                inputs=inputs,
                steps=[],
                success=False,
                summary="No executable steps in SKILL (add JSON skill-exec block or bash fences).",
                result_path=str(out_dir.relative_to(WORKSPACE_ROOT) / "report.json"),
            )
            self._save_report(out_dir, rep)
            return rep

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
                raw = await self._registry.invoke(step.tool, args)
                rec.status = StepStatus.SUCCESS
                rec.output = _stringify_tool_result(raw)[: self._max_observe()]
            except Exception as e:
                all_ok = False
                rec.status = StepStatus.FAILED
                rec.error = str(e)
                logger.exception("skill.engine: step failed %s", sid)
            records.append(rec)

        rel = out_dir.relative_to(WORKSPACE_ROOT)
        report = ExecutionReport(
            run_id=rid,
            skill_name=parsed.name,
            inputs=inputs,
            steps=records,
            success=all_ok,
            summary=(
                f"Finished {len(records)} step(s), success={all_ok}"
            ),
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
