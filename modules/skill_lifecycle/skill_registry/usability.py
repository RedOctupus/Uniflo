from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
from dataclasses import dataclass
from typing import Any
from urllib.parse import quote_plus

from modules.skill_lifecycle.skill_registry.models import SkillBundle
from modules.skill_lifecycle.skill_registry.parser import parse_skill_markdown
from modules.skill_lifecycle.skill_registry.parser_utils import (
    extract_cli_commands_from_skill_md,
)
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.engine import substitute_inputs
from modules.orchestration.skill_runtime.llm_agent_policy import policy_service
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
from shared.schemas.llm_agent_policy import PolicyContext, PolicyRisk, PolicyTask
from shared.schemas.skill_acquisition import (
    PendingDependencyPlan,
    SkillAcquisitionNeed,
    SkillUsabilityVerification,
)
from shared.config.backend_config import WORKSPACE_ROOT


_ALLOWLISTED_DEPENDENCY_INSTALLERS: dict[str, list[str]] = {
    "agent-browser": ["npm install -g agent-browser", "agent-browser install"],
}

_BUILTIN_COMMANDS = {
    "cd",
    "echo",
    "export",
    "printf",
    "pwd",
    "test",
    "true",
    "false",
}

BLOCKED_INSTALLED_SKILL_MISMATCH = "installed_skill_mismatch"
BLOCKED_SEMANTIC_OUTPUT_MISMATCH = "semantic_mismatch"
BLOCKED_UNRESOLVED_PLACEHOLDER = "unresolved_placeholder"
BLOCKED_COMMAND_NOT_FOUND = "command_not_found"
BLOCKED_MOCK_OR_DEMO_OUTPUT = "mock_or_demo_output"
BLOCKED_DEPENDENCY_INSTALL_FAILED = "dependency_install_failed"
BLOCKED_EXECUTION_VERIFICATION_FAILED = "execution_verification_failed"


@dataclass
class UsabilityGateResult:
    verification: SkillUsabilityVerification
    pending_dependency_plan: PendingDependencyPlan | None = None


class SkillUsabilityVerifier:
    def __init__(
        self,
        *,
        skill_engine: SkillEngineExecuteTool | None = None,
        command_tool: CommandExecute | None = None,
    ) -> None:
        self.skill_engine = skill_engine or self._build_skill_engine()
        self.command_tool = command_tool or CommandExecute()

    async def verify(
        self,
        *,
        bundle: SkillBundle,
        need: SkillAcquisitionNeed,
        verification_inputs: dict[str, Any],
        allow_dependency_install: bool,
        dependency_install_confirmed: bool = False,
        candidate_evidence: dict[str, Any] | None = None,
    ) -> UsabilityGateResult:
        parsed = parse_skill_markdown(bundle.skill_markdown)
        selected_command = ""
        if parsed.fallback_cli:
            selected_command = self.select_minimum_command(bundle.skill_markdown, need)
            all_dependencies = self.extract_dependencies(bundle.skill_markdown)
            if not selected_command and "agent-browser" in all_dependencies:
                selected_command = "agent-browser --version"
            dependencies = self.extract_dependencies(
                bundle.skill_markdown,
                verification_command=selected_command,
                minimum_only=True,
            )
        else:
            dependencies = self.extract_dependencies(bundle.skill_markdown)
        missing = self.missing_dependencies(dependencies)
        if missing:
            non_allowlisted = [
                dep for dep in missing if dep not in _ALLOWLISTED_DEPENDENCY_INSTALLERS
            ]
            if non_allowlisted:
                return UsabilityGateResult(
                    verification=SkillUsabilityVerification(
                        dependency_ready=False,
                        missing_dependencies=missing,
                        execution_verified=False,
                        execution_status="blocked",
                        summary="Remote skill has missing non-allowlisted dependencies.",
                        blocked_reason=", ".join(non_allowlisted),
                        error_code=BLOCKED_DEPENDENCY_INSTALL_FAILED,
                    )
                )
            if not allow_dependency_install or not dependency_install_confirmed:
                return UsabilityGateResult(
                    verification=SkillUsabilityVerification(
                        dependency_ready=False,
                        missing_dependencies=missing,
                        execution_verified=False,
                        execution_status="dependency_confirmation_required",
                        summary="Remote skill requires confirmed dependency installation.",
                        error_code="dependency_confirmation_required",
                    ),
                    pending_dependency_plan=self.pending_plan(bundle, missing),
                )
            install = await self.install_dependencies(missing)
            if not install.dependency_ready:
                return UsabilityGateResult(verification=install)

        identity_evidence = self.build_identity_evidence(
            bundle=bundle,
            need=need,
            parsed=parsed,
            selected_command=selected_command,
            candidate_evidence=candidate_evidence or {},
        )
        identity_failure = self.validate_installed_identity(identity_evidence)
        if identity_failure:
            identity_evidence["identity_match"] = False
            identity_evidence["mismatch_reason"] = identity_failure
            return UsabilityGateResult(
                verification=SkillUsabilityVerification(
                    dependency_ready=True,
                    dependency_install_attempted=bool(missing and dependency_install_confirmed),
                    execution_verified=False,
                    execution_status="blocked",
                    summary="Installed remote skill identity does not match the acquisition need.",
                    blocked_reason=identity_failure,
                    error_code=BLOCKED_INSTALLED_SKILL_MISMATCH,
                    identity_match=False,
                    identity_evidence=identity_evidence,
                )
            )
        identity_evidence["identity_match"] = True

        return await self._verify_execution(
            bundle=bundle,
            need=need,
            verification_inputs=verification_inputs,
            dependency_install_attempted=bool(missing and dependency_install_confirmed),
            selected_command=selected_command,
            parsed=parsed,
            identity_evidence=identity_evidence,
        )

    def pending_plan(
        self, bundle: SkillBundle, dependencies: list[str]
    ) -> PendingDependencyPlan:
        skill_id = bundle.manifest.skill_id
        seed = "|".join([skill_id, *sorted(dependencies)])
        digest = hashlib.sha256(seed.encode("utf-8")).hexdigest()[:12]
        commands = []
        for dependency in dependencies:
            commands.extend(_ALLOWLISTED_DEPENDENCY_INSTALLERS.get(dependency, []))
        return PendingDependencyPlan(
            plan_id=f"dep-{digest}",
            skill_id=skill_id,
            dependencies=dependencies,
            install_commands=commands,
            risk_summary=(
                "Dependency installation may modify the local toolchain or download browser binaries."
            ),
            boundary=(
                "P2-2 only installs allowlisted dependencies after explicit user confirmation."
            ),
        )

    async def install_dependencies(
        self, dependencies: list[str]
    ) -> SkillUsabilityVerification:
        for dependency in dependencies:
            commands = _ALLOWLISTED_DEPENDENCY_INSTALLERS.get(dependency)
            if not commands:
                return SkillUsabilityVerification(
                    dependency_ready=False,
                    missing_dependencies=[dependency],
                    dependency_install_attempted=True,
                    execution_status="blocked",
                    summary="Dependency is not allowlisted for installation.",
                    blocked_reason=dependency,
                    error_code=BLOCKED_DEPENDENCY_INSTALL_FAILED,
                )
            for command in commands:
                result = await self.command_tool.execute(
                    command=command,
                    allow_unsafe=True,
                    timeout=300,
                )
                if not result.success:
                    return SkillUsabilityVerification(
                        dependency_ready=False,
                        missing_dependencies=[dependency],
                        dependency_install_attempted=True,
                        execution_status=result.status or "failed",
                        summary=result.error_summary or "Dependency installation failed.",
                        blocked_reason=(result.error or "")[:240],
                        error_code=BLOCKED_DEPENDENCY_INSTALL_FAILED,
                    )
        still_missing = self.missing_dependencies(dependencies)
        if still_missing:
            return SkillUsabilityVerification(
                dependency_ready=False,
                missing_dependencies=still_missing,
                dependency_install_attempted=True,
                execution_status="failed",
                summary="Dependency installation completed but dependencies are still missing.",
                blocked_reason=", ".join(still_missing),
                error_code=BLOCKED_DEPENDENCY_INSTALL_FAILED,
            )
        return SkillUsabilityVerification(
            dependency_ready=True,
            dependency_install_attempted=True,
            execution_status="completed",
            summary="Allowlisted dependencies installed.",
        )

    async def _verify_execution(
        self,
        *,
        bundle: SkillBundle,
        need: SkillAcquisitionNeed,
        verification_inputs: dict[str, Any],
        dependency_install_attempted: bool,
        selected_command: str = "",
        parsed: Any | None = None,
        identity_evidence: dict[str, Any] | None = None,
    ) -> UsabilityGateResult:
        parsed = parsed or parse_skill_markdown(bundle.skill_markdown)
        markdown = bundle.skill_markdown
        if parsed.fallback_cli:
            if not selected_command:
                return UsabilityGateResult(
                    verification=SkillUsabilityVerification(
                        dependency_ready=True,
                        dependency_install_attempted=dependency_install_attempted,
                        execution_verified=False,
                        execution_status="failed",
                        summary="No safe minimum verification command could be selected.",
                        blocked_reason="no safe command",
                        error_code=BLOCKED_EXECUTION_VERIFICATION_FAILED,
                        identity_match=bool(identity_evidence),
                        identity_evidence=identity_evidence or {},
                    )
                )
            selected_command_template = selected_command
            placeholder_mapping = await self._map_command_placeholders(
                bundle=bundle,
                need=need,
                parsed=parsed,
                selected_command=selected_command_template,
                verification_inputs=verification_inputs,
                identity_evidence=identity_evidence or {},
            )
            identity_evidence = {
                **(identity_evidence or {}),
                **placeholder_mapping["evidence"],
            }
            if placeholder_mapping.get("blocked_reason"):
                return UsabilityGateResult(
                    verification=SkillUsabilityVerification(
                        dependency_ready=True,
                        dependency_install_attempted=dependency_install_attempted,
                        execution_verified=False,
                        execution_status="failed",
                        selected_command=selected_command_template,
                        summary="Selected verification command placeholders could not be mapped safely.",
                        blocked_reason=placeholder_mapping["blocked_reason"],
                        error_code=BLOCKED_SEMANTIC_OUTPUT_MISMATCH,
                        identity_match=bool(identity_evidence),
                        identity_evidence=identity_evidence,
                    )
                )
            verification_inputs = placeholder_mapping["inputs"]
            selected_command = self._substitute_document_placeholders(
                selected_command_template,
                verification_inputs,
                placeholder_mapping["detected_placeholders"],
            )
            selected_command = str(
                substitute_inputs(selected_command, verification_inputs or {})
            )
            identity_evidence["selected_command"] = selected_command
            placeholder_reason = self._placeholder_failure(selected_command)
            if placeholder_reason:
                return UsabilityGateResult(
                    verification=SkillUsabilityVerification(
                        dependency_ready=True,
                        dependency_install_attempted=dependency_install_attempted,
                        execution_verified=False,
                        execution_status="failed",
                        selected_command=selected_command,
                        summary="Selected verification command contains an unresolved placeholder.",
                        blocked_reason=placeholder_reason,
                        error_code=BLOCKED_SEMANTIC_OUTPUT_MISMATCH,
                        identity_match=bool(identity_evidence),
                        identity_evidence=identity_evidence or {},
                    )
                )
            markdown = self._single_command_skill_markdown(
                name=parsed.name or bundle.manifest.name,
                description=parsed.description or bundle.manifest.description,
                command=selected_command,
            )

        result = await self.skill_engine.execute(
            skill_markdown=markdown,
            inputs=verification_inputs,
        )
        report_path = ""
        try:
            payload = json.loads(str(result.output))
            report_path = str(payload.get("result_path") or "")
        except Exception:
            report_path = ""
        if not result.success:
            failure_text = " ".join(
                [
                    str(result.error_summary or ""),
                    str(result.error or ""),
                    str(result.output or ""),
                ]
            )
            blocked_reason = self._blocked_reason_from_failure(failure_text)
            return UsabilityGateResult(
                verification=SkillUsabilityVerification(
                    dependency_ready=True,
                    dependency_install_attempted=dependency_install_attempted,
                    execution_verified=False,
                    execution_status=result.status or "failed",
                    selected_command=selected_command,
                    report_path=report_path,
                    summary=result.error_summary or "Remote skill execution verification failed.",
                    blocked_reason=blocked_reason,
                    error_code=self._error_code_from_blocked_reason(blocked_reason),
                    output_summary=self._bounded_output_summary(failure_text),
                    identity_match=bool(identity_evidence),
                    identity_evidence=identity_evidence or {},
                )
            )
        output_summary = self._bounded_output_summary(
            self._collect_execution_text(str(result.output or ""), report_path)
        )
        semantic_failure = self.validate_semantic_output(
            result_output=str(result.output or ""),
            report_path=report_path,
            selected_command=selected_command,
            need=need,
            bundle=bundle,
            parsed=parsed,
        )
        if semantic_failure:
            return UsabilityGateResult(
                verification=SkillUsabilityVerification(
                    dependency_ready=True,
                    dependency_install_attempted=dependency_install_attempted,
                    execution_verified=False,
                    execution_status=result.status or "failed",
                    selected_command=selected_command,
                    report_path=report_path,
                    summary="Remote skill execution output did not satisfy the acquisition need.",
                    blocked_reason=semantic_failure,
                    error_code=self._error_code_from_blocked_reason(semantic_failure),
                    output_summary=output_summary,
                    identity_match=bool(identity_evidence),
                    identity_evidence=identity_evidence or {},
                    is_mock_or_demo=semantic_failure == BLOCKED_MOCK_OR_DEMO_OUTPUT,
                )
            )
        return UsabilityGateResult(
            verification=SkillUsabilityVerification(
                dependency_ready=True,
                dependency_install_attempted=dependency_install_attempted,
                execution_verified=True,
                execution_status=result.status or "completed",
                selected_command=selected_command,
                report_path=report_path,
                output_summary=output_summary,
                summary="Remote skill passed minimum execution verification.",
                identity_match=bool(identity_evidence),
                identity_evidence=identity_evidence or {},
            )
        )

    async def _map_command_placeholders(
        self,
        *,
        bundle: SkillBundle,
        need: SkillAcquisitionNeed,
        parsed: Any,
        selected_command: str,
        verification_inputs: dict[str, Any],
        identity_evidence: dict[str, Any],
    ) -> dict[str, Any]:
        placeholders = self._detect_command_placeholders(selected_command)
        if not placeholders:
            return {
                "inputs": dict(verification_inputs or {}),
                "detected_placeholders": [],
                "blocked_reason": "",
                "evidence": {
                    "selected_command_template": selected_command,
                    "detected_placeholders": [],
                    "placeholder_mapping": {},
                    "placeholder_policy_evidence": {},
                    "placeholder_failure_reason": "",
                },
            }
        explicit_inputs = {
            key: value for key, value in (verification_inputs or {}).items() if value not in (None, "")
        }
        explicit_placeholder_inputs = {
            key: value
            for key, value in explicit_inputs.items()
            if key not in {"query", "search_query", "keyword"}
        }
        known_inputs = self._seed_placeholder_inputs(explicit_inputs, need=need)
        allowed_fields = [
            "query",
            "search_query",
            "keyword",
            "city",
            "location",
            "destination",
            "to_city",
            "from_city",
            "date",
            "date_range",
            "start_date",
            "end_date",
            "travelers",
        ]
        decision = await policy_service.normalize_arguments(
            PolicyContext(
                policy_task=PolicyTask.COMMAND_PLACEHOLDERS,
                user_text=need.normalized_query or need.original_query,
                original_user_input=need.original_query,
                known_inputs=known_inputs,
                required_inputs=[],
                skill_context={
                    "need": need.model_dump(mode="json"),
                    "candidate": identity_evidence,
                    "manifest": bundle.manifest.model_dump(mode="json"),
                    "parsed_skill": {
                        "name": getattr(parsed, "name", ""),
                        "description": getattr(parsed, "description", ""),
                    },
                },
                tool_context={
                    "tool_name": "remote_command_placeholder_mapping",
                    "selected_command_template": selected_command,
                    "detected_placeholders": placeholders,
                    "allowed_fields": allowed_fields,
                    "expected_contract": {
                        "location_like_placeholders": [
                            item["raw"] for item in placeholders if item["concept"] == "location"
                        ],
                        "query_like_placeholders": [
                            item["raw"] for item in placeholders if item["concept"] == "query"
                        ],
                    },
                },
                risk_level=PolicyRisk.MEDIUM,
            ),
            fallback_inputs=known_inputs,
        )
        mapped = dict(known_inputs)
        for key, value in (decision.normalized_inputs or {}).items():
            if key in allowed_fields and value not in (None, ""):
                mapped[key] = value
        blocked_reason = self._placeholder_mapping_failure(
            mapped,
            placeholders,
            need,
            decision_safety_blocks=policy_service.evidence(decision).get("safety_blocks") or [],
            policy_source=policy_service.evidence(decision).get("policy_source") or "",
            policy_confidence=float(policy_service.evidence(decision).get("confidence") or 0.0),
            explicit_inputs=explicit_placeholder_inputs,
        )
        evidence = {
            "selected_command_template": selected_command,
            "detected_placeholders": placeholders,
            "placeholder_mapping": {
                key: value for key, value in mapped.items() if value not in (None, "")
            },
            "placeholder_policy_evidence": policy_service.evidence(decision),
            "placeholder_failure_reason": blocked_reason,
        }
        return {
            "inputs": mapped,
            "detected_placeholders": placeholders,
            "blocked_reason": blocked_reason,
            "evidence": evidence,
        }

    @staticmethod
    def _seed_placeholder_inputs(
        inputs: dict[str, Any], *, need: SkillAcquisitionNeed | None = None
    ) -> dict[str, Any]:
        seeded = dict(inputs or {})
        if need is not None and not any(
            seeded.get(key) for key in ("location", "city", "destination")
        ):
            extracted = SkillUsabilityVerifier._generic_location_from_text(
                need.original_query or need.normalized_query
            )
            if extracted:
                seeded["location"] = extracted
                seeded["city"] = extracted
        if seeded.get("city") and not seeded.get("location"):
            seeded["location"] = seeded["city"]
        if seeded.get("destination") and not seeded.get("location"):
            seeded["location"] = seeded["destination"]
        if seeded.get("location") and not seeded.get("city"):
            seeded["city"] = seeded["location"]
        return seeded

    @staticmethod
    def _generic_location_from_text(text: str) -> str:
        text = text or ""
        english = re.search(
            r"\b(?:for|in|near|around)\s+([A-Z][A-Za-z]+(?:\s+[A-Z][A-Za-z]+){0,3})(?=\s+(?:today|tomorrow|weather|forecast|restaurant|restaurants|hotel|hotels|near|around)|[?.!,]|$)",
            text,
        )
        if english:
            candidate = english.group(1).strip()
            if candidate.lower() not in {"the", "a", "an"}:
                return candidate
        chinese = re.search(
            r"(?:查一下|查询|搜索|找|在|去|到|附近)([\u4e00-\u9fff]{2,8})(?:天气|预报|餐厅|吃饭|酒店|景点|门票|附近|玩|旅游|旅行)",
            text,
        )
        if chinese:
            return chinese.group(1).strip()
        return ""

    @staticmethod
    def _detect_command_placeholders(command: str) -> list[dict[str, str]]:
        patterns = [
            (r"\{\{\s*([^}]+?)\s*\}\}", "braces"),
            (r"\[\s*([A-Za-z][A-Za-z0-9_ -]{1,40})\s*\]", "square"),
            (r"<\s*([A-Za-z][A-Za-z0-9_ -]{1,40})\s*>", "angle"),
            (r"\b(LOCATION|CITY|DESTINATION|QUERY|KEYWORD)\b", "upper"),
            (r"\b(City,\s*State|City|State|Location|Destination|Query|Keyword)\b", "doc_text"),
        ]
        found: list[dict[str, str]] = []
        seen: set[tuple[str, str]] = set()
        for pattern, style in patterns:
            for match in re.finditer(pattern, command):
                raw = match.group(0)
                label = match.group(1) if match.groups() else raw
                concept = SkillUsabilityVerifier._placeholder_concept(label)
                key = (raw, concept)
                if key in seen:
                    continue
                seen.add(key)
                found.append({"raw": raw, "label": label.strip(), "concept": concept, "style": style})
        return found

    @staticmethod
    def _placeholder_concept(label: str) -> str:
        lowered = re.sub(r"[^a-z0-9]+", "_", (label or "").lower()).strip("_")
        if lowered in {"location", "city", "city_state", "state", "destination", "place", "where"}:
            return "location"
        if lowered in {"query", "search_query", "keyword", "keywords", "topic", "prompt", "input"}:
            return "query"
        if "date" in lowered or "time" in lowered:
            return "date_range"
        return lowered or "query"

    @staticmethod
    def _placeholder_mapping_failure(
        inputs: dict[str, Any],
        placeholders: list[dict[str, str]],
        need: SkillAcquisitionNeed,
        *,
        decision_safety_blocks: list[dict[str, Any]],
        policy_source: str = "",
        policy_confidence: float = 0.0,
        explicit_inputs: dict[str, Any] | None = None,
    ) -> str:
        explicit_inputs = explicit_inputs or {}
        if policy_source not in {"llm_agent", "test_fake"} and not explicit_inputs:
            return "placeholder_policy_unavailable"
        if policy_confidence < policy_service.min_confidence and not explicit_inputs:
            return "placeholder_policy_unavailable"
        if decision_safety_blocks and not any(inputs.get(key) for key in ("location", "city", "query", "keyword")):
            return "placeholder_policy_blocked"
        concepts = {item["concept"] for item in placeholders}
        if "location" in concepts:
            location = _first_input(inputs, "location", "city", "destination")
            if not location:
                return BLOCKED_UNRESOLVED_PLACEHOLDER
            if SkillUsabilityVerifier._looks_like_whole_query_location(location, need):
                return "whole_query_location_mapping"
        if "query" in concepts and not _first_input(inputs, "query", "search_query", "keyword"):
            return BLOCKED_UNRESOLVED_PLACEHOLDER
        return ""

    @staticmethod
    def _looks_like_whole_query_location(value: str, need: SkillAcquisitionNeed) -> bool:
        normalized_value = re.sub(r"\s+", " ", str(value or "")).strip().lower()
        if not normalized_value:
            return False
        queries = [
            need.original_query or "",
            need.normalized_query or "",
        ]
        for query in queries:
            normalized_query = re.sub(r"\s+", " ", query).strip().lower()
            if normalized_query and normalized_value == normalized_query:
                return True
        token_count = len(re.findall(r"[\w\u4e00-\u9fff]+", normalized_value))
        return token_count > 6 and any(
            term in normalized_value
            for term in ("weather", "forecast", "please", "get", "查询", "查一下", "帮我")
        )

    @staticmethod
    def _substitute_document_placeholders(
        command: str, inputs: dict[str, Any], placeholders: list[dict[str, str]]
    ) -> str:
        out = command
        for item in placeholders:
            raw = item["raw"]
            concept = item["concept"]
            if concept == "location":
                value = _first_input(inputs, "location", "city", "destination")
            elif concept == "query":
                value = _first_input(inputs, "query", "search_query", "keyword")
            elif concept == "date_range":
                value = _first_input(inputs, "date_range", "date", "start_date")
            else:
                value = _first_input(inputs, concept, "query")
            if not value:
                continue
            out = out.replace(raw, _quote_placeholder_value(value))
        return out

    @staticmethod
    def extract_dependencies(
        skill_markdown: str,
        *,
        verification_command: str = "",
        minimum_only: bool = False,
    ) -> list[str]:
        deps: list[str] = []
        front_matter_bins = _extract_front_matter_bins(skill_markdown)
        if minimum_only:
            # Documentation-style skills can include many usage examples and optional
            # bins. The P2-2 gate verifies the selected minimum command, while still
            # honoring allowlisted front-matter dependencies that need confirmation.
            deps.extend(
                dep for dep in front_matter_bins if dep in _ALLOWLISTED_DEPENDENCY_INSTALLERS
            )
            deps.extend(re.findall(r"Bash\(([a-zA-Z0-9_.-]+)(?::|\))", skill_markdown))
            binary = _command_binary(verification_command)
            if binary:
                deps.append(binary)
        else:
            deps.extend(front_matter_bins)
            deps.extend(re.findall(r"Bash\(([a-zA-Z0-9_.-]+)(?::|\))", skill_markdown))
            for command in extract_cli_commands_from_skill_md(skill_markdown, max_commands=20):
                binary = _command_binary(command)
                if binary:
                    deps.append(binary)
        unique = []
        for dep in deps:
            dep = dep.strip()
            if not dep or dep in _BUILTIN_COMMANDS:
                continue
            if dep not in unique:
                unique.append(dep)
        return unique

    @staticmethod
    def missing_dependencies(dependencies: list[str]) -> list[str]:
        return [dependency for dependency in dependencies if shutil.which(dependency) is None]

    @staticmethod
    def select_minimum_command(skill_markdown: str, need: SkillAcquisitionNeed) -> str:
        commands = extract_cli_commands_from_skill_md(skill_markdown, max_commands=20)
        safe = [command for command in commands if _is_safe_minimum_command(command)]
        if not safe:
            return ""
        terms = [need.normalized_query, need.platform or "", need.category or "", *need.search_terms]
        lowered_terms = [term.lower() for term in terms if term]
        scored = []
        for command in safe:
            lowered = command.lower()
            score = sum(1 for term in lowered_terms if term and term in lowered)
            if "forecast_days" in lowered:
                score += 3
            if "open-meteo" in lowered:
                score += 3
            scored.append((score, len(command), command))
        scored.sort(key=lambda item: (-item[0], item[1]))
        return scored[0][2]

    @staticmethod
    def build_identity_evidence(
        *,
        bundle: SkillBundle,
        need: SkillAcquisitionNeed,
        parsed: Any | None = None,
        selected_command: str = "",
        candidate_evidence: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        manifest = bundle.manifest
        parsed = parsed or parse_skill_markdown(bundle.skill_markdown)
        candidate_evidence = candidate_evidence or {}
        capabilities = manifest.capabilities
        capability_terms: list[str] = []
        if capabilities:
            capability_terms.extend(capabilities.domains or [])
            capability_terms.extend(capabilities.resources or [])
            capability_terms.extend(capabilities.intents or [])
        return {
            "candidate_source_ref": candidate_evidence.get("source_ref") or manifest.source_ref,
            "candidate_name": candidate_evidence.get("name", ""),
            "candidate_description": candidate_evidence.get("description", ""),
            "candidate_metadata_summary": candidate_evidence.get("metadata_summary", ""),
            "installed_skill_id": manifest.skill_id,
            "installed_path": manifest.skill_dir or "",
            "manifest_name": manifest.name or "",
            "manifest_description": manifest.description or "",
            "manifest_platform": manifest.platform or "",
            "manifest_category": manifest.category or "",
            "manifest_source_ref": manifest.source_ref or "",
            "parsed_name": parsed.name or "",
            "parsed_description": parsed.description or "",
            "selected_command": selected_command,
            "capability_terms": [str(term) for term in capability_terms if term][:20],
            "need_terms": _semantic_terms(
                [
                    need.platform or "",
                    need.category or "",
                    *need.search_terms,
                    need.normalized_query,
                    need.original_query,
                ]
            ),
        }

    @staticmethod
    def validate_installed_identity(identity_evidence: dict[str, Any]) -> str:
        identity_text = " ".join(
            [
                str(identity_evidence.get("installed_skill_id") or ""),
                str(identity_evidence.get("manifest_name") or ""),
                str(identity_evidence.get("manifest_description") or ""),
                str(identity_evidence.get("manifest_platform") or ""),
                str(identity_evidence.get("manifest_category") or ""),
                str(identity_evidence.get("manifest_source_ref") or ""),
                str(identity_evidence.get("parsed_name") or ""),
                str(identity_evidence.get("parsed_description") or ""),
                str(identity_evidence.get("selected_command") or ""),
                " ".join(identity_evidence.get("capability_terms") or []),
            ]
        ).lower()
        if not identity_text.strip():
            return BLOCKED_INSTALLED_SKILL_MISMATCH
        meaningful = [
            str(term).lower()
            for term in identity_evidence.get("need_terms") or []
            if str(term).lower() not in {"query", "skill", "data", "result", "request"}
        ]
        if meaningful and not any(term in identity_text for term in meaningful):
            return BLOCKED_INSTALLED_SKILL_MISMATCH
        parsed_identity_text = " ".join(
            [
                str(identity_evidence.get("parsed_name") or ""),
                str(identity_evidence.get("parsed_description") or ""),
                str(identity_evidence.get("selected_command") or ""),
            ]
        ).lower()
        if parsed_identity_text.strip() and meaningful and not any(
            term in parsed_identity_text for term in meaningful
        ):
            return BLOCKED_INSTALLED_SKILL_MISMATCH
        candidate_text = " ".join(
            [
                str(identity_evidence.get("candidate_source_ref") or ""),
                str(identity_evidence.get("candidate_name") or ""),
                str(identity_evidence.get("candidate_description") or ""),
                str(identity_evidence.get("candidate_metadata_summary") or ""),
            ]
        )
        candidate_terms = [
            term
            for term in _semantic_terms([candidate_text])
            if term
            not in {
                "skill",
                "data",
                "result",
                "github",
                "main",
                "tree",
                "workspace",
                "skills",
                "source",
            }
        ]
        if candidate_terms and not any(term in identity_text for term in candidate_terms):
            if not any(term in identity_text for term in meaningful):
                return BLOCKED_INSTALLED_SKILL_MISMATCH
        return ""

    def validate_semantic_output(
        self,
        *,
        result_output: str,
        report_path: str,
        selected_command: str,
        need: SkillAcquisitionNeed,
        bundle: SkillBundle,
        parsed: Any | None = None,
    ) -> str:
        text = self._collect_execution_text(result_output, report_path)
        combined = "\n".join([selected_command or "", text]).strip()
        placeholder = self._placeholder_failure(combined)
        if placeholder:
            return placeholder
        lowered = combined.lower()
        if "command not found or missing dependency" in lowered:
            return BLOCKED_COMMAND_NOT_FOUND
        if re.search(r"\b(command not found|no such file or directory)\b", lowered):
            return BLOCKED_COMMAND_NOT_FOUND
        if re.search(r"\bno skills? found\b", lowered):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        if re.search(r'"error"\s*:\s*true', lowered) or "data corrupted" in lowered:
            return BLOCKED_EXECUTION_VERIFICATION_FAILED
        if re.search(r"\busage\s*[:\n]", lowered):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        if re.search(r"\bhelp\s*[:\n]", lowered):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        if re.search(r"\b(mock|demo|example output|sample output|placeholder)\b", lowered):
            return BLOCKED_MOCK_OR_DEMO_OUTPUT
        stripped = re.sub(r"\s+", " ", text).strip().lower()
        step_outputs = self._structured_step_outputs(result_output)
        actual_output_text = "\n".join(step_outputs).strip() if step_outputs else text
        output_lowered = actual_output_text.lower()
        if step_outputs and all(
            re.sub(r"\s+", " ", item).strip().lower()
            in {"", "command executed successfully", "ok", "success", "completed"}
            for item in step_outputs
        ):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        if not stripped or stripped in {
            "command executed successfully",
            "ok",
            "success",
            "completed",
        }:
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH

        parsed = parsed or parse_skill_markdown(bundle.skill_markdown)
        expects_data_result = (
            (bundle.manifest.output_schema or "").lower() == "dataresult@v1"
            or any(step.tool == "data_ingest_fetch" for step in parsed.steps)
        )
        terms = _semantic_terms(
            [
                need.platform or "",
                need.category or "",
                need.normalized_query,
                *need.search_terms,
            ]
        )
        required_terms = _required_relevance_terms(need)
        if required_terms and _contains_conflicting_location(combined, required_terms):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        if expects_data_result:
            if self._looks_like_data_result(text):
                if required_terms and not any(term in output_lowered for term in required_terms):
                    return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
                return ""
            if required_terms and not any(term in output_lowered for term in required_terms):
                return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
            if not required_terms and not any(term in lowered for term in terms):
                return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
            return ""
        if required_terms and not any(term in output_lowered for term in required_terms):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        if not required_terms and terms and not any(term in lowered for term in terms):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        return ""

    @staticmethod
    def _looks_like_data_result(text: str) -> bool:
        lowered = (text or "").lower()
        return (
            "dataresult" in lowered
            or '"records"' in lowered
            or '"items"' in lowered
            or '"total_records"' in lowered
            or '"platform"' in lowered
        )

    @staticmethod
    def _structured_step_outputs(result_output: str) -> list[str]:
        try:
            parsed = json.loads(result_output or "{}")
        except Exception:
            return []
        if not isinstance(parsed, dict):
            return []
        outputs: list[str] = []
        for step in parsed.get("steps") or []:
            if isinstance(step, dict):
                outputs.append(str(step.get("output") or ""))
        return outputs

    @staticmethod
    def _collect_execution_text(result_output: str, report_path: str) -> str:
        chunks = [result_output or ""]
        if report_path:
            path = WORKSPACE_ROOT / report_path
            try:
                if path.exists():
                    chunks.append(path.read_text(encoding="utf-8"))
            except Exception:
                pass
        return "\n".join(chunk for chunk in chunks if chunk)

    @staticmethod
    def _placeholder_failure(text: str) -> str:
        lowered = text.lower()
        if re.search(r"\[(query|city|location|keyword|input|topic|prompt)\]", lowered):
            return BLOCKED_UNRESOLVED_PLACEHOLDER
        if re.search(r"<\s*(query|city|location|keyword|input|topic|prompt)\s*>", lowered):
            return BLOCKED_UNRESOLVED_PLACEHOLDER
        if re.search(r"\{\{\s*[^}]+\s*\}\}", text):
            return BLOCKED_UNRESOLVED_PLACEHOLDER
        if re.search(r"\b(LOCATION|CITY|DESTINATION|QUERY|KEYWORD)\b", text):
            return BLOCKED_UNRESOLVED_PLACEHOLDER
        if re.search(r"\b(City,\s*State|City|State|Location|Destination|Query|Keyword)\b", text):
            return BLOCKED_UNRESOLVED_PLACEHOLDER
        return ""

    @staticmethod
    def _blocked_reason_from_failure(text: str) -> str:
        lowered = (text or "").lower()
        if "command not found or missing dependency" in lowered:
            return BLOCKED_COMMAND_NOT_FOUND
        if re.search(r"\b(command not found|no such file or directory)\b", lowered):
            return BLOCKED_COMMAND_NOT_FOUND
        placeholder = SkillUsabilityVerifier._placeholder_failure(text)
        if placeholder:
            return placeholder
        return (text or "remote usability verification failed")[:240]

    @staticmethod
    def _error_code_from_blocked_reason(reason: str) -> str:
        lowered = (reason or "").lower()
        if BLOCKED_COMMAND_NOT_FOUND in lowered:
            return BLOCKED_COMMAND_NOT_FOUND
        if BLOCKED_INSTALLED_SKILL_MISMATCH in lowered:
            return BLOCKED_INSTALLED_SKILL_MISMATCH
        if BLOCKED_MOCK_OR_DEMO_OUTPUT in lowered:
            return BLOCKED_MOCK_OR_DEMO_OUTPUT
        if "dependency" in lowered:
            return BLOCKED_DEPENDENCY_INSTALL_FAILED
        if "placeholder" in lowered or "semantic" in lowered or "mismatch" in lowered:
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        return BLOCKED_EXECUTION_VERIFICATION_FAILED

    @staticmethod
    def _bounded_output_summary(text: str, limit: int = 480) -> str:
        return re.sub(r"\s+", " ", text or "").strip()[:limit]

    @staticmethod
    def _single_command_skill_markdown(
        *, name: str, description: str, command: str
    ) -> str:
        payload = {
            "name": name,
            "description": description,
            "steps": [
                {
                    "id": "minimum_verification",
                    "tool": "command_execute",
                    "args": {
                        "command": command,
                        "allow_unsafe": True,
                        "timeout": 60,
                    },
                    "description": "Minimum remote skill execution verification.",
                }
            ],
            "parameters": {},
        }
        return (
            "---\n"
            f'name: "{name}"\n'
            f'description: "{description}"\n'
            "---\n\n"
            "```json\n"
            f"{json.dumps(payload, ensure_ascii=False, indent=2)}\n"
            "```\n"
        )

    @staticmethod
    def _build_skill_engine() -> SkillEngineExecuteTool:
        engine = SkillEngineExecuteTool()
        engine.bind_tool_collection(ToolCollection(DataIngestFetchTool(), CommandExecute()))
        return engine


def _extract_front_matter_bins(skill_markdown: str) -> list[str]:
    match = re.search(r"^---\s*$\n(.*?)\n---\s*$", skill_markdown, flags=re.S | re.M)
    if not match:
        return []
    block = match.group(1)
    bins: list[str] = []
    in_bins = False
    for raw in block.splitlines():
        line = raw.strip()
        if line.startswith("bins:"):
            in_bins = True
            continue
        if in_bins and re.match(r"^[a-zA-Z0-9_-]+:", line):
            break
        if in_bins and line.startswith("-"):
            value = line[1:].strip().strip('"').strip("'")
            if value:
                bins.append(value)
    return bins


def _command_binary(command: str) -> str:
    try:
        parts = shlex.split(command, posix=True)
    except Exception:
        parts = command.split()
    if not parts:
        return ""
    if "=" in parts[0] and not parts[0].startswith("="):
        parts = parts[1:]
    if not parts:
        return ""
    binary = parts[0]
    if binary in {"sudo", "env", "time", "timeout"} and len(parts) > 1:
        binary = parts[1]
    return binary.strip()


def _is_safe_minimum_command(command: str) -> bool:
    stripped = command.strip()
    if not stripped:
        return False
    safety_view = re.sub(
        r"<\s*(query|city|location|keyword|input|topic|prompt|destination|place|where)\s*>",
        "PLACEHOLDER",
        stripped,
        flags=re.I,
    )
    if any(token in safety_view for token in ("|", ">", "&&", "||", ";", "`", "$(")):
        return False
    if re.search(r"<[^>]+>", safety_view):
        return False
    lowered = stripped.lower()
    if any(word in lowered for word in (" login", " password", " token", "secret")):
        return False
    binary = _command_binary(stripped)
    return bool(binary and shutil.which(binary))


def _first_input(inputs: dict[str, Any], *keys: str) -> str:
    for key in keys:
        value = inputs.get(key)
        if value not in (None, ""):
            return str(value)
    return ""


def _quote_placeholder_value(value: Any) -> str:
    return quote_plus(str(value).strip())


def _semantic_terms(values: list[str]) -> list[str]:
    terms: list[str] = []
    stop = {
        "for",
        "the",
        "and",
        "with",
        "from",
        "tomorrow",
        "today",
        "query",
        "request",
        "skill",
        "data",
        "result",
    }
    for value in values:
        for token in re.split(r"[^a-zA-Z0-9]+", str(value or "").lower()):
            if len(token) < 3 or token in stop:
                continue
            if token not in terms:
                terms.append(token)
    return terms[:12]


def _required_relevance_terms(need: SkillAcquisitionNeed) -> list[str]:
    text = " ".join(
        [
            need.original_query or "",
            need.normalized_query or "",
            json.dumps(need.constraints, ensure_ascii=False),
            *need.search_terms,
        ]
    )
    terms: list[str] = []
    city_aliases = {
        "上海": ["上海", "shanghai"],
        "北京": ["北京", "beijing"],
        "广州": ["广州", "guangzhou"],
        "深圳": ["深圳", "shenzhen"],
        "杭州": ["杭州", "hangzhou"],
        "成都": ["成都", "chengdu"],
        "南京": ["南京", "nanjing"],
        "苏州": ["苏州", "suzhou"],
        "伦敦": ["伦敦", "london"],
        "london": ["london", "伦敦"],
        "shanghai": ["shanghai", "上海"],
        "san diego": ["san diego", "sandiego", "san+diego"],
    }
    lowered = text.lower()
    for key, aliases in city_aliases.items():
        if key.lower() in lowered:
            terms.extend(alias.lower() for alias in aliases)
            break
    for key in ("city", "location", "destination", "to_city"):
        value = need.constraints.get(key)
        if isinstance(value, str) and value.strip() and not _is_generic_location_value(value):
            terms.append(value.strip().lower())
    unique: list[str] = []
    for term in terms:
        if term and term not in unique:
            unique.append(term)
    return unique[:6]


def _is_generic_location_value(value: str) -> bool:
    lowered = value.strip().lower()
    if not lowered:
        return True
    generic_markers = (
        "某",
        "some city",
        "some location",
        "a city",
        "any city",
        "unknown",
        "location",
    )
    return any(marker in lowered for marker in generic_markers)


def _contains_conflicting_location(text: str, required_terms: list[str]) -> bool:
    lowered = (text or "").lower()
    required = set()
    for term in required_terms:
        required.update(_location_aliases(str(term).lower()))
    if not required:
        return False
    for aliases in _known_location_alias_groups():
        alias_set = {alias.lower() for alias in aliases}
        if alias_set & required:
            continue
        if any(re.search(rf"\b{re.escape(alias)}\b", lowered) for alias in alias_set if alias):
            return True
    return False


def _location_aliases(term: str) -> set[str]:
    normalized = (term or "").strip().lower()
    aliases = {normalized} if normalized else set()
    for group in _known_location_alias_groups():
        lowered_group = {alias.lower() for alias in group}
        if normalized in lowered_group:
            aliases.update(lowered_group)
    return aliases


def _known_location_alias_groups() -> list[list[str]]:
    return [
        ["上海", "shanghai"],
        ["北京", "beijing"],
        ["广州", "guangzhou"],
        ["深圳", "shenzhen"],
        ["杭州", "hangzhou"],
        ["成都", "chengdu"],
        ["南京", "nanjing"],
        ["苏州", "suzhou"],
        ["天津", "tianjin"],
        ["伦敦", "london"],
        ["san diego", "sandiego", "san+diego"],
        ["hong kong", "hongkong", "香港"],
    ]
