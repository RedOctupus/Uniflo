from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence

from modules.data_ingest import create_skill, list_skill_manifests
from modules.orchestration.runtime.tools.skillsmp import SkillsMPSearchTool
from modules.orchestration.workflow.models import WorkflowStepStatus, WorkflowTrace
from shared.schemas.skill_manifest import SkillManifest
from shared.utils.exceptions import ToolError


@dataclass(frozen=True)
class CapabilityRequirement:
    platform: str
    category: str
    search_query: str
    create_description: str
    adapter_name: str = "mock"
    create_name: Optional[str] = None


class SkillResolutionService:
    def __init__(self) -> None:
        self._search_tool = SkillsMPSearchTool()

    def resolve_capabilities(self, request: str) -> List[CapabilityRequirement]:
        text = request.lower()
        capabilities: List[CapabilityRequirement] = []

        if any(
            token in text for token in ["天气", "weather", "forecast", "气温", "降雨"]
        ):
            capabilities.append(
                CapabilityRequirement(
                    platform="weather",
                    category="forecast",
                    search_query="weather forecast DataResult skill open-meteo",
                    create_description="Fetch weather forecast from Open-Meteo and return DataResult JSON.",
                    adapter_name="open_meteo",
                    create_name="weather-forecast-default",
                )
            )
        if any(token in text for token in ["酒店", "hotel", "住宿", "trip", "旅行"]):
            capabilities.append(
                CapabilityRequirement(
                    platform="ctrip",
                    category="hotel",
                    search_query="ctrip hotel DataResult skill",
                    create_description="Fetch hotel listings and return DataResult JSON.",
                    create_name="ctrip-hotel-default",
                )
            )
        if any(token in text for token in ["小红书", "攻略", "content", "笔记"]):
            capabilities.append(
                CapabilityRequirement(
                    platform="xiaohongshu",
                    category="content",
                    search_query="xiaohongshu content DataResult skill",
                    create_description="Fetch Xiaohongshu content and return DataResult JSON.",
                    create_name="xiaohongshu-content-default",
                )
            )
        if any(
            token in text
            for token in ["淘宝", "商品", "购买", "iphone", "比价", "price"]
        ):
            capabilities.append(
                CapabilityRequirement(
                    platform="taobao",
                    category="product",
                    search_query="taobao product DataResult skill",
                    create_description="Fetch product listings and return DataResult JSON.",
                    create_name="taobao-product-default",
                )
            )

        if not capabilities:
            capabilities.extend(
                [
                    CapabilityRequirement(
                        platform="taobao",
                        category="product",
                        search_query="taobao product DataResult skill",
                        create_description="Fetch product listings and return DataResult JSON.",
                        create_name="taobao-product-default",
                    ),
                    CapabilityRequirement(
                        platform="ctrip",
                        category="hotel",
                        search_query="ctrip hotel DataResult skill",
                        create_description="Fetch hotel listings and return DataResult JSON.",
                        create_name="ctrip-hotel-default",
                    ),
                    CapabilityRequirement(
                        platform="xiaohongshu",
                        category="content",
                        search_query="xiaohongshu content DataResult skill",
                        create_description="Fetch Xiaohongshu content and return DataResult JSON.",
                        create_name="xiaohongshu-content-default",
                    ),
                ]
            )

        deduped: List[CapabilityRequirement] = []
        seen: set[tuple[str, str]] = set()
        for item in capabilities:
            key = (item.platform, item.category)
            if key in seen:
                continue
            deduped.append(item)
            seen.add(key)
        return deduped

    async def resolve_required_skills(
        self,
        *,
        task_id: str,
        workflow_id: str,
        request: str,
        utc_now_iso,
    ) -> tuple[List[SkillManifest], List[WorkflowTrace]]:
        traces: List[WorkflowTrace] = []
        manifests: List[SkillManifest] = []

        for capability in self.resolve_capabilities(request):
            local = self._find_local_skill(capability)
            if local is not None:
                manifests.append(local)
                continue

            missing_step = (
                f"resolve_missing_skill_{capability.platform}_{capability.category}"
            )
            traces.append(
                WorkflowTrace(
                    task_id=task_id,
                    workflow_id=workflow_id,
                    step_id=missing_step,
                    tool_or_skill_id="skill_resolver",
                    input_summary=f"{capability.platform}:{capability.category}",
                    output_summary="skill missing locally",
                    status=WorkflowStepStatus.COMPLETED,
                    started_at=utc_now_iso(),
                    finished_at=utc_now_iso(),
                )
            )

            manifest: Optional[SkillManifest] = None
            search_trace = WorkflowTrace(
                task_id=task_id,
                workflow_id=workflow_id,
                step_id=f"search_remote_skill_{capability.platform}_{capability.category}",
                tool_or_skill_id="skillsmp_search",
                input_summary=capability.search_query,
                status=WorkflowStepStatus.RUNNING,
                started_at=utc_now_iso(),
            )
            traces.append(search_trace)
            try:
                manifest = await self._install_remote_skill(capability)
                search_trace.status = WorkflowStepStatus.COMPLETED
                search_trace.output_summary = (
                    f"installed remote skill {manifest.skill_id}"
                )
                search_trace.finished_at = utc_now_iso()
                traces.append(
                    WorkflowTrace(
                        task_id=task_id,
                        workflow_id=workflow_id,
                        step_id=f"install_remote_skill_{capability.platform}_{capability.category}",
                        tool_or_skill_id="skill_library.install_remote_skill",
                        input_summary=capability.search_query,
                        output_summary=manifest.skill_id,
                        status=WorkflowStepStatus.COMPLETED,
                        started_at=search_trace.started_at,
                        finished_at=utc_now_iso(),
                        artifact_path=manifest.skill_dir or "",
                    )
                )
                traces.append(
                    WorkflowTrace(
                        task_id=task_id,
                        workflow_id=workflow_id,
                        step_id=f"register_skill_{capability.platform}_{capability.category}",
                        tool_or_skill_id="skill_library.register_bundle",
                        input_summary=manifest.source_ref or capability.search_query,
                        output_summary=manifest.skill_id,
                        status=WorkflowStepStatus.COMPLETED,
                        started_at=utc_now_iso(),
                        finished_at=utc_now_iso(),
                        artifact_path=manifest.skill_dir or "",
                    )
                )
            except Exception as remote_exc:
                search_trace.status = WorkflowStepStatus.FAILED
                search_trace.output_summary = str(remote_exc)
                search_trace.finished_at = utc_now_iso()
                if capability.adapter_name != "mock":
                    manifest = self._create_local_skill(capability)
                    traces.append(
                        WorkflowTrace(
                            task_id=task_id,
                            workflow_id=workflow_id,
                            step_id=f"create_local_skill_{capability.platform}_{capability.category}",
                            tool_or_skill_id="skill_factory.create_skill",
                            input_summary=capability.create_description,
                            output_summary=manifest.skill_id,
                            status=WorkflowStepStatus.COMPLETED,
                            started_at=utc_now_iso(),
                            finished_at=utc_now_iso(),
                            artifact_path=manifest.skill_dir or "",
                        )
                    )
                    traces.append(
                        WorkflowTrace(
                            task_id=task_id,
                            workflow_id=workflow_id,
                            step_id=f"register_skill_{capability.platform}_{capability.category}",
                            tool_or_skill_id="skill_factory.create_skill",
                            input_summary=capability.platform,
                            output_summary=manifest.skill_id,
                            status=WorkflowStepStatus.COMPLETED,
                            started_at=utc_now_iso(),
                            finished_at=utc_now_iso(),
                            artifact_path=manifest.skill_dir or "",
                        )
                    )
                else:
                    continue

            manifests.append(manifest)
            traces.append(
                WorkflowTrace(
                    task_id=task_id,
                    workflow_id=workflow_id,
                    step_id=f"retry_workflow_{capability.platform}_{capability.category}",
                    tool_or_skill_id="workflow_retry",
                    input_summary=manifest.skill_id,
                    output_summary="continuing current task",
                    status=WorkflowStepStatus.COMPLETED,
                    started_at=utc_now_iso(),
                    finished_at=utc_now_iso(),
                )
            )

        return manifests, traces

    def _find_local_skill(
        self, capability: CapabilityRequirement
    ) -> Optional[SkillManifest]:
        manifests = list_skill_manifests(
            platform=capability.platform,
            category=capability.category,
            workflow_compatible=True,
        )
        preferred = [
            manifest
            for manifest in manifests
            if manifest.status.value == "active"
            and not (
                manifest.source_type == "local_factory"
                and manifest.adapter_name == "mock"
            )
        ]
        if preferred:
            return preferred[0]
        return None

    async def _install_remote_skill(
        self, capability: CapabilityRequirement
    ) -> SkillManifest:
        search_result = await self._search_tool.execute(
            q=capability.search_query, limit=5
        )
        payload = search_result.output if isinstance(search_result.output, dict) else {}
        skills = payload.get("skills", [])
        for candidate in skills:
            source_ref = str(
                candidate.get("skillUrl") or candidate.get("githubUrl") or ""
            ).strip()
            github_url = str(candidate.get("githubUrl") or "").strip()
            if github_url:
                try:
                    return await skill_library.install_remote_skill(
                        platform=capability.platform,
                        category=capability.category,
                        source_type="github",
                        source_ref=github_url,
                    )
                except Exception:
                    pass
            if source_ref:
                try:
                    return await skill_library.install_remote_skill(
                        platform=capability.platform,
                        category=capability.category,
                        source_type="skillsmp",
                        source_ref=source_ref,
                    )
                except Exception:
                    continue
        raise ToolError(
            f"no installable remote skill candidate for {capability.platform}:{capability.category}"
        )

    @staticmethod
    def _create_local_skill(capability: CapabilityRequirement) -> SkillManifest:
        from modules.skill_lifecycle.skill_registry import skill_factory
        try:
            bundle = skill_factory.create_skill(
                platform=capability.platform,
                category=capability.category,
                description=capability.create_description,
                name=capability.create_name,
                adapter_spec={"adapter_name": capability.adapter_name},
            )
            return bundle.manifest
        except ToolError:
            manifests = list_skill_manifests(
                platform=capability.platform,
                category=capability.category,
                workflow_compatible=True,
            )
            if not manifests:
                raise
            return manifests[0]


__all__ = ["CapabilityRequirement", "SkillResolutionService"]
