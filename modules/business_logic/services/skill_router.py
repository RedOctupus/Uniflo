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
            supported_needs = SkillRouterService._supported_needs(manifest)
            score = SkillRouterService._score_manifest(planner=planner, manifest=manifest)
            executable = getattr(manifest, "status", None) is not None and manifest.status.value == "active"
            reason = SkillRouterService._build_reason(planner=planner, manifest=manifest, score=score, executable=executable)
            candidates.append(
                SkillCandidate(
                    skill_id=manifest.skill_id,
                    score=score,
                    reason=reason,
                    executable=executable,
                    supported_needs=sorted(supported_needs),
                )
            )

        candidates.sort(key=lambda item: item.score, reverse=True)
        return SkillRoutingDecision(candidates=candidates)

    @staticmethod
    def _score_manifest(planner: PlannerOutput, manifest: SkillManifest) -> float:
        score = 0.0
        manifest_platform = (manifest.platform or "").lower()
        manifest_category = (manifest.category or "").lower()
        manifest_text = SkillRouterService._manifest_text(manifest)
        supported_needs = SkillRouterService._supported_needs(manifest)

        domain = planner.domain.lower()
        needs = {n.lower() for n in planner.resource_needs}

        if domain == "weather" and manifest_platform == "weather":
            score += 1.0
        if domain == "travel" and manifest_platform in {"ctrip", "xiaohongshu", "meituan"}:
            score += 1.0
        if domain == "shopping" and manifest_platform == "taobao":
            score += 1.0
        if domain == "local_life" and manifest_platform == "meituan":
            score += 1.0

        if manifest_category in needs:
            score += 1.0
        if supported_needs.intersection(needs):
            score += 1.0
        if domain in manifest_text:
            score += 0.25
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

    @staticmethod
    def _manifest_text(manifest: SkillManifest) -> str:
        return " ".join(
            part.strip().lower()
            for part in [
                manifest.skill_id,
                manifest.name,
                manifest.platform,
                manifest.category,
                manifest.description,
            ]
            if isinstance(part, str) and part.strip()
        )

    @staticmethod
    def _supported_needs(manifest: SkillManifest) -> set[str]:
        supported = {str(manifest.category or "").lower()}
        manifest_platform = (manifest.platform or "").lower()
        manifest_text = SkillRouterService._manifest_text(manifest)

        if manifest_platform == "weather":
            supported.add("forecast")
        if manifest_platform == "taobao":
            supported.add("product")
        if manifest_platform == "xiaohongshu":
            supported.add("content")
        if manifest_platform == "ctrip":
            supported.update({"hotel", "attraction"})
        if manifest_platform == "meituan" or "meituan-travel" in manifest_text:
            supported.update(
                {"hotel", "attraction", "food", "leisure", "shop", "product"}
            )
        if "travel" in manifest_text:
            supported.update({"hotel", "attraction", "content"})

        supported.discard("")
        return supported
