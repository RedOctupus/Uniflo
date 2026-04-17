from __future__ import annotations

from modules.business_logic.models import PlannerOutput
from modules.business_logic.services.normalize import NormalizeService


class PlannerService:
    """Minimal planner role: normalize request into structured planning output."""

    @staticmethod
    def plan(user_request: str) -> PlannerOutput:
        semantics = NormalizeService.normalize_task_semantics(user_request)
        return PlannerOutput(**semantics)
