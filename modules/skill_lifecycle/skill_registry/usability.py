from __future__ import annotations

import hashlib
import json
import re
import shlex
import shutil
from dataclasses import dataclass
from typing import Any

from modules.skill_lifecycle.skill_registry.models import SkillBundle
from modules.skill_lifecycle.skill_registry.parser import parse_skill_markdown
from modules.skill_lifecycle.skill_registry.parser_utils import (
    extract_cli_commands_from_skill_md,
)
from modules.orchestration.runtime.tools.command_execute import CommandExecute
from modules.orchestration.runtime.tools.data_ingest_fetch import DataIngestFetchTool
from modules.orchestration.runtime.tools.tool_collection import ToolCollection
from modules.orchestration.skill_runtime.tools import SkillEngineExecuteTool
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
BLOCKED_SEMANTIC_OUTPUT_MISMATCH = "semantic_output_mismatch"
BLOCKED_UNRESOLVED_PLACEHOLDER = "unresolved_placeholder"
BLOCKED_COMMAND_NOT_FOUND = "command_not_found"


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
                    ),
                    pending_dependency_plan=self.pending_plan(bundle, missing),
                )
            install = await self.install_dependencies(missing)
            if not install.dependency_ready:
                return UsabilityGateResult(verification=install)

        identity_failure = self.validate_installed_identity(
            bundle=bundle,
            need=need,
            parsed=parsed,
        )
        if identity_failure:
            return UsabilityGateResult(
                verification=SkillUsabilityVerification(
                    dependency_ready=True,
                    dependency_install_attempted=bool(missing and dependency_install_confirmed),
                    execution_verified=False,
                    execution_status="blocked",
                    summary="Installed remote skill identity does not match the acquisition need.",
                    blocked_reason=identity_failure,
                )
            )

        return await self._verify_execution(
            bundle=bundle,
            need=need,
            verification_inputs=verification_inputs,
            dependency_install_attempted=bool(missing and dependency_install_confirmed),
            selected_command=selected_command,
            parsed=parsed,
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
                    )
                )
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
            return UsabilityGateResult(
                verification=SkillUsabilityVerification(
                    dependency_ready=True,
                    dependency_install_attempted=dependency_install_attempted,
                    execution_verified=False,
                    execution_status=result.status or "failed",
                    selected_command=selected_command,
                    report_path=report_path,
                    summary=result.error_summary or "Remote skill execution verification failed.",
                    blocked_reason=self._blocked_reason_from_failure(failure_text),
                )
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
                summary="Remote skill passed minimum execution verification.",
            )
        )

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
    def validate_installed_identity(
        *,
        bundle: SkillBundle,
        need: SkillAcquisitionNeed,
        parsed: Any | None = None,
    ) -> str:
        manifest = bundle.manifest
        parsed = parsed or parse_skill_markdown(bundle.skill_markdown)
        platform = (need.platform or "").lower()
        category = (need.category or "").lower()
        if platform and (manifest.platform or "").lower() != platform:
            return BLOCKED_INSTALLED_SKILL_MISMATCH
        if category and (manifest.category or "").lower() != category:
            return BLOCKED_INSTALLED_SKILL_MISMATCH

        identity_text = " ".join(
            [
                manifest.name or "",
                manifest.description or "",
                parsed.name or "",
                parsed.description or "",
            ]
        ).lower()
        if not identity_text.strip():
            return BLOCKED_INSTALLED_SKILL_MISMATCH

        core_terms = [
            need.platform or "",
            need.category or "",
            *need.search_terms,
            need.normalized_query,
        ]
        meaningful = _semantic_terms(core_terms)
        if meaningful and not any(term in identity_text for term in meaningful):
            return BLOCKED_INSTALLED_SKILL_MISMATCH
        parsed_text = " ".join([parsed.name or "", parsed.description or ""]).lower()
        if parsed_text.strip() and meaningful and not any(
            term in parsed_text for term in meaningful
        ):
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
        if re.search(r"(^|\n)\s*usage\s*[:\n]", lowered):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        if re.search(r"(^|\n)\s*help\s*[:\n]", lowered):
            return BLOCKED_SEMANTIC_OUTPUT_MISMATCH
        stripped = re.sub(r"\s+", " ", text).strip().lower()
        output_lowered = text.lower()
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
        if re.search(r"\{\{\s*[^}]+\s*\}\}", text):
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
    if any(token in stripped for token in ("|", ">", "&&", "||", ";", "`", "$(")):
        return False
    if re.search(r"<[^>]+>", stripped):
        return False
    lowered = stripped.lower()
    if any(word in lowered for word in (" login", " password", " token", "secret")):
        return False
    binary = _command_binary(stripped)
    return bool(binary and shutil.which(binary))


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
    }
    lowered = text.lower()
    for key, aliases in city_aliases.items():
        if key.lower() in lowered:
            terms.extend(alias.lower() for alias in aliases)
            break
    for key in ("city", "location", "destination", "to_city"):
        value = need.constraints.get(key)
        if isinstance(value, str) and value.strip():
            terms.append(value.strip().lower())
    unique: list[str] = []
    for term in terms:
        if term and term not in unique:
            unique.append(term)
    return unique[:6]
