from __future__ import annotations

import json
from typing import Any

from modules.business_logic.models import ExecutionResult, SkillCandidate
from modules.data_ingest.core.models import DataResult
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool


class ExecutorService:
    """Executor role: run selected skill candidates without business-side routing inference."""

    def __init__(self, skill_engine: SkillEngineExecuteTool) -> None:
        self._skill_engine = skill_engine

    async def execute_skill_candidate(
        self,
        *,
        skill_candidate: SkillCandidate,
        task_id: str,
        request: str,
    ) -> tuple[ExecutionResult, DataResult | None]:
        if not skill_candidate.executable:
            return (
                ExecutionResult(
                    success=False,
                    error_code="SKILL_NOT_EXECUTABLE",
                    summary=f"Skill '{skill_candidate.skill_id}' is not executable.",
                    payload={"skill_id": skill_candidate.skill_id},
                ),
                None,
            )

        try:
            report = await self._skill_engine.execute(
                skill_id=skill_candidate.skill_id,
                inputs={"query": request},
                run_id=f"{task_id}_{skill_candidate.skill_id}",
            )
            payload = json.loads(str(report.output))
            last_output = payload["steps"][-1]["output"]
            data_result = DataResult(**json.loads(last_output))

            return (
                ExecutionResult(
                    success=True,
                    error_code=getattr(report, "error_code", None),
                    summary=f"Executed skill '{skill_candidate.skill_id}' successfully.",
                    payload={
                        "skill_id": skill_candidate.skill_id,
                        "result_path": payload.get("result_path", ""),
                        "degraded": getattr(report, "degraded", False),
                    },
                ),
                data_result,
            )
        except Exception as exc:
            return (
                ExecutionResult(
                    success=False,
                    error_code="SKILL_EXECUTION_FAILED",
                    summary=f"Skill '{skill_candidate.skill_id}' execution failed: {exc}",
                    payload={"skill_id": skill_candidate.skill_id, "exception": str(exc)},
                ),
                None,
            )
