from __future__ import annotations

from modules.business_logic.models import PlannerOutput, SkillCandidate, SkillRoutingDecision
from shared.schemas.skill_manifest import SkillManifest


class SkillRouterService:
    """Minimal skill router: rank and mark executable candidates from manifest pool."""

    @staticmethod
    def route(
        planner: PlannerOutput,
        manifests: list[SkillManifest],
    ) -> SkillRoutingDecision:
        candidates: list[SkillCandidate] = []

        for manifest in manifests:
            score = SkillRouterService._score_manifest(planner=planner, manifest=manifest)
            executable = getattr(manifest, "status", None) is not None and manifest.status.value == "active"
            reason = SkillRouterService._build_reason(planner=planner, manifest=manifest, score=score, executable=executable)
            candidates.append(
                SkillCandidate(
                    skill_id=manifest.skill_id,
                    score=score,
                    reason=reason,
                    executable=executable,
                )
            )

        candidates.sort(key=lambda item: item.score, reverse=True)
        return SkillRoutingDecision(candidates=candidates)

    @staticmethod
    def _score_manifest(planner: PlannerOutput, manifest: SkillManifest) -> float:
        score = 0.0
        manifest_platform = (manifest.platform or "").lower()
        manifest_category = (manifest.category or "").lower()

        domain = planner.domain.lower()
        needs = {n.lower() for n in planner.resource_needs}

        if domain == "weather" and manifest_platform == "weather":
            score += 1.0
        if domain == "travel" and manifest_platform in {"ctrip", "xiaohongshu"}:
            score += 1.0
        if domain == "shopping" and manifest_platform == "taobao":
            score += 1.0

        if manifest_category in needs:
            score += 1.0
        if getattr(manifest, "workflow_compatible", False):
            score += 0.5
        if getattr(manifest, "status", None) is not None and manifest.status.value == "active":
            score += 0.25

        return score

    @staticmethod
    def _build_reason(
        planner: PlannerOutput,
        manifest: SkillManifest,
        score: float,
        executable: bool,
    ) -> str:
        platform = manifest.platform
        category = manifest.category
        status = manifest.status.value if getattr(manifest, "status", None) else "unknown"
        return (
            f"domain={planner.domain}, needs={planner.resource_needs}, "
            f"candidate={platform}/{category}, status={status}, score={score:.2f}, "
            f"executable={str(executable).lower()}"
        )
