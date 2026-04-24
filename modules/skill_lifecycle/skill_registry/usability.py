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
            return UsabilityGateResult(
                verification=SkillUsabilityVerification(
                    dependency_ready=True,
                    dependency_install_attempted=dependency_install_attempted,
                    execution_verified=False,
                    execution_status=result.status or "failed",
                    selected_command=selected_command,
                    report_path=report_path,
                    summary=result.error_summary or "Remote skill execution verification failed.",
                    blocked_reason=(result.error or "")[:240],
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
