import asyncio
import re
import sys
from typing import Optional

from modules.orchestration.runtime.tools.base import BaseTool, CLIResult
from shared.utils.exceptions import ToolError


class CommandExecute(BaseTool):
    name: str = "command_execute"
    description: str = (
        "Execute a local shell command (Windows cmd.exe / PowerShell shell, "
        "or the default shell on other OS). Use this to run CLI commands after "
        "converting skill usage examples into executable commands."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "command": {
                "type": "string",
                "description": "The shell command to execute.",
            },
            "allow_unsafe": {
                "type": "boolean",
                "description": "Whether to allow executing non-python commands. Defaults to false for safety.",
                "default": False,
            },
            "timeout": {
                "type": "number",
                "description": "Timeout in seconds before terminating the process.",
                "default": 120,
            },
            "cwd": {
                "type": "string",
                "description": "Working directory for the command (optional).",
            },
        },
        "required": ["command"],
    }

    async def execute(
        self,
        command: str,
        allow_unsafe: bool = False,
        timeout: float = 120.0,
        cwd: Optional[str] = None,
        **kwargs,
    ) -> CLIResult:
        if not command or not str(command).strip():
            raise ToolError("command is required")
        if not allow_unsafe:
            cmd = str(command).strip()
            allowed = (
                re.match(r"^(python(\.exe)?|py)(\s|$)", cmd, flags=re.IGNORECASE)
                is not None
                or re.search(r"\bpython\s+-m\s+", cmd, flags=re.IGNORECASE) is not None
            )
            if not allowed:
                raise ToolError(
                    "Refusing to execute non-python command by default. "
                    "If you trust the command, call command_execute with allow_unsafe=true."
                )
        try:
            cmd = command.strip()
            if sys.platform == "win32":
                cmd = re.sub(
                    r"^\s*python(\.exe)?\s+",
                    "py -3.10 ",
                    cmd,
                    count=1,
                    flags=re.IGNORECASE,
                )
                cmd = re.sub(
                    r"^\s*python(\.exe)?$",
                    "py -3.10",
                    cmd,
                    count=1,
                    flags=re.IGNORECASE,
                )
            else:
                cmd = re.sub(
                    r"^\s*python(\.exe)?\s+",
                    "python3 ",
                    cmd,
                    count=1,
                    flags=re.IGNORECASE,
                )
                cmd = re.sub(
                    r"^\s*python(\.exe)?$",
                    "python3",
                    cmd,
                    count=1,
                    flags=re.IGNORECASE,
                )
            proc = await asyncio.create_subprocess_shell(
                cmd,
                cwd=cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout_b, stderr_b = await asyncio.wait_for(
                proc.communicate(), timeout=timeout
            )
        except asyncio.TimeoutError as exc:
            try:
                proc.kill()
            except Exception:
                pass
            raise ToolError(f"Command timed out after {timeout}s") from exc
        stdout = (stdout_b or b"").decode(errors="replace")
        stderr = (stderr_b or b"").decode(errors="replace")
        system = f"return_code={proc.returncode}"

        if proc.returncode != 0:
            error_msg = (
                stderr
                if stderr.strip()
                else stdout or f"Command failed with exit code {proc.returncode}"
            )
            full_error = error_msg
            if len(error_msg) > 500:
                error_msg = error_msg[-500:] + " (truncated from end)"

            # Detect common errors
            summary = f"Command failed (exit code {proc.returncode})"
            if (
                "not found" in error_msg.lower()
                or "no such file or directory" in error_msg.lower()
            ):
                summary = "Command not found or missing dependency"
            elif "timeout" in error_msg.lower():
                summary = "Command timed out"

            return CLIResult(
                system=system,
                output=stdout,
                error=full_error,
                success=False,
                error_summary=summary,
                debug_output=full_error,
                user_visible_result=f"Failed: {summary}",
            )

        if stderr.strip():
            # Sometimes commands write to stderr even on success, but we treat it as success if return code is 0
            return CLIResult(
                system=system,
                output=stdout,
                error=stderr,
                success=True,
                user_visible_result=(
                    stdout.strip()
                    if stdout.strip()
                    else "Command executed successfully"
                ),
            )

        return CLIResult(
            system=system,
            output=stdout,
            success=True,
            user_visible_result=(
                stdout.strip() if stdout.strip() else "Command executed successfully"
            ),
        )
