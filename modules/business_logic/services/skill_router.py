from __future__ import annotations

from dataclasses import dataclass

from modules.business_logic.models import (
    PlannerOutput,
    SkillCandidate,
    SkillRoutingDecision,
)
from shared.schemas.skill_manifest import SkillCapabilityManifest, SkillManifest


@dataclass(frozen=True)
class CapabilityProfile:
    domains: set[str]
    resources: set[str]
    intents: set[str]
    executable_modes: set[str]
    declared: bool


class SkillRouterService:
    """Rank executable skill candidates from manifest capability metadata."""

    REQUIRED_EXECUTABLE_MODE = "single_skill_run"

    @staticmethod
    def route(
        planner: PlannerOutput,
        manifests: list[SkillManifest],
    ) -> SkillRoutingDecision:
        candidates: list[SkillCandidate] = []

        for manifest in manifests:
            capability_profile = SkillRouterService._capability_profile(manifest)
            supported_needs = SkillRouterService._supported_needs_from_profile(
                manifest, capability_profile
            )
            coverage_count = SkillRouterService._coverage_count(
                planner, supported_needs
            )
            executable = SkillRouterService._is_executable(
                manifest, capability_profile
            )
            score = SkillRouterService._score_manifest(
                planner=planner,
                manifest=manifest,
                capability_profile=capability_profile,
                supported_needs=supported_needs,
                executable=executable,
                coverage_count=coverage_count,
            )
            reason = SkillRouterService._build_reason(
                planner=planner,
                manifest=manifest,
                score=score,
                executable=executable,
                capability_profile=capability_profile,
                supported_needs=supported_needs,
                coverage_count=coverage_count,
            )
            candidates.append(
                SkillCandidate(
                    skill_id=manifest.skill_id,
                    score=score,
                    reason=reason,
                    executable=executable,
                    supported_needs=sorted(supported_needs),
                    capabilities_declared=capability_profile.declared,
                    coverage_count=coverage_count,
                    requested_needs_count=len(
                        {need.lower() for need in planner.resource_needs if need}
                    ),
                    source_type=manifest.source_type or "",
                )
            )

        candidates.sort(key=SkillRouterService._candidate_sort_key)
        return SkillRoutingDecision(candidates=candidates)

    @staticmethod
    def _candidate_sort_key(candidate: SkillCandidate) -> tuple[float, float, int, int, str]:
        coverage_ratio = 0.0
        if candidate.requested_needs_count:
            coverage_ratio = candidate.coverage_count / candidate.requested_needs_count
        explicit_rank = 0 if candidate.capabilities_declared else 1
        source_rank = SkillRouterService._source_rank(candidate.source_type)
        return (-candidate.score, -coverage_ratio, explicit_rank, source_rank, candidate.skill_id)

    @staticmethod
    def _source_rank(source_type: str) -> int:
        if source_type == "local_default":
            return 0
        if source_type == "local_factory":
            return 1
        if source_type == "github":
            return 2
        return 3

    @staticmethod
    def _capability_profile(manifest: SkillManifest) -> CapabilityProfile:
        if manifest.capabilities is not None:
            return SkillRouterService._profile_from_declared_capabilities(
                manifest.capabilities
            )
        return SkillRouterService._profile_from_legacy_manifest(manifest)

    @staticmethod
    def _profile_from_declared_capabilities(
        capabilities: SkillCapabilityManifest,
    ) -> CapabilityProfile:
        return CapabilityProfile(
            domains=SkillRouterService._normalize_values(capabilities.domains),
            resources=SkillRouterService._normalize_values(capabilities.resources),
            intents=SkillRouterService._normalize_values(capabilities.intents),
            executable_modes=SkillRouterService._normalize_values(
                capabilities.executable_modes
            ),
            declared=True,
        )

    @staticmethod
    def _profile_from_legacy_manifest(manifest: SkillManifest) -> CapabilityProfile:
        domains: set[str] = set()
        resources = {str(manifest.category or "").lower()}
        intents: set[str] = set()
        executable_modes = {SkillRouterService.REQUIRED_EXECUTABLE_MODE}
        manifest_text = SkillRouterService._manifest_text(manifest)

        if manifest.platform == "weather":
            domains.add("weather")
            resources.add("forecast")
        if "travel" in manifest_text:
            domains.add("travel")
            resources.update({"hotel", "attraction", "content"})
        if "local" in manifest_text or "leisure" in manifest_text:
            domains.add("local_life")
            resources.add("leisure")
        if "restaurant" in manifest_text or "food" in manifest_text:
            resources.add("food")
        if "product" in manifest_text or "deal" in manifest_text or "shop" in manifest_text:
            resources.update({"product", "shop"})
        if not domains and manifest.category:
            if manifest.category == "forecast":
                domains.add("weather")
            if manifest.category in {"food", "shop", "product"}:
                domains.add("local_life")
        resources.discard("")
        return CapabilityProfile(
            domains=domains,
            resources=resources,
            intents=intents,
            executable_modes=executable_modes,
            declared=False,
        )

    @staticmethod
    def _normalize_values(values: list[str]) -> set[str]:
        return {str(value).strip().lower() for value in values if str(value).strip()}

    @staticmethod
    def _is_executable(
        manifest: SkillManifest,
        capability_profile: CapabilityProfile,
    ) -> bool:
        is_active = (
            getattr(manifest, "status", None) is not None
            and manifest.status.value == "active"
        )
        return is_active and SkillRouterService._supports_executable_mode(
            capability_profile
        )

    @staticmethod
    def _supports_executable_mode(capability_profile: CapabilityProfile) -> bool:
        if not capability_profile.executable_modes:
            return True
        return SkillRouterService.REQUIRED_EXECUTABLE_MODE in capability_profile.executable_modes

    @staticmethod
    def _supported_needs_from_profile(
        manifest: SkillManifest,
        capability_profile: CapabilityProfile,
    ) -> set[str]:
        supported = set(capability_profile.resources)
        category = str(manifest.category or "").strip().lower()
        if category:
            supported.add(category)
        supported.discard("")
        return supported

    @staticmethod
    def _coverage_count(planner: PlannerOutput, supported_needs: set[str]) -> int:
        requested = {need.lower() for need in planner.resource_needs if need}
        return len(requested.intersection(supported_needs))

    @staticmethod
    def _score_manifest(
        planner: PlannerOutput,
        manifest: SkillManifest,
        capability_profile: CapabilityProfile,
        supported_needs: set[str],
        executable: bool,
        coverage_count: int,
    ) -> float:
        score = 0.0
        requested = {need.lower() for need in planner.resource_needs if need}
        domain = planner.domain.lower()
        manifest_text = SkillRouterService._manifest_text(manifest)

        if domain and domain in capability_profile.domains:
            score += 1.25
        if requested:
            coverage_ratio = coverage_count / len(requested)
            score += coverage_ratio * 1.5
            if requested.issubset(supported_needs):
                score += 0.75
        elif capability_profile.domains or supported_needs:
            score += 0.25

        if executable:
            score += 0.35
        if getattr(manifest, "workflow_compatible", False):
            score += 0.35
        if capability_profile.declared:
            score += 0.15
        if domain and domain in manifest_text:
            score += 0.15
        if requested and requested.intersection(set(manifest_text.split())):
            score += 0.1

        return score

    @staticmethod
    def _build_reason(
        planner: PlannerOutput,
        manifest: SkillManifest,
        score: float,
        executable: bool,
        capability_profile: CapabilityProfile,
        supported_needs: set[str],
        coverage_count: int,
    ) -> str:
        status = manifest.status.value if getattr(manifest, "status", None) else "unknown"
        capability_source = "declared" if capability_profile.declared else "fallback"
        requested_count = len({need.lower() for need in planner.resource_needs if need})
        return (
            f"domain={planner.domain}, needs={planner.resource_needs}, "
            f"capability_source={capability_source}, coverage={coverage_count}/{requested_count}, "
            f"supported={sorted(supported_needs)}, status={status}, "
            f"score={score:.2f}, executable={str(executable).lower()}"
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
