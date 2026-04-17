import asyncio
import sys
from typing import Dict

from modules.orchestration.runtime.tools.base import BaseTool, ToolResult


class PythonExecute(BaseTool):
    name: str = "python_execute"
    description: str = (
        "Executes Python code string. Note: Only print outputs are visible, "
        "function return values are not captured. Use print statements to see results."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "code": {
                "type": "string",
                "description": "The Python code to execute.",
            },
        },
        "required": ["code"],
    }

    async def execute(self, code: str, timeout: int = 5) -> ToolResult:
        try:
            # We use asyncio.create_subprocess_exec to run Python code safely and capture outputs.
            proc = await asyncio.create_subprocess_exec(
                sys.executable,
                "-c",
                code,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )

            try:
                stdout, stderr = await asyncio.wait_for(
                    proc.communicate(), timeout=timeout
                )
            except asyncio.TimeoutError:
                try:
                    proc.kill()
                except OSError:
                    pass
                return self.fail_response(
                    msg=f"Execution timeout after {timeout} seconds",
                    summary="Execution timeout",
                )

            stdout_str = stdout.decode(errors="replace")
            stderr_str = stderr.decode(errors="replace")

            if proc.returncode == 0:
                # If there's stderr but returncode is 0, it might just be warnings, but we still consider it successful.
                # However, we only show stdout as user_visible_result typically.
                return ToolResult(
                    output=stdout_str + ("\n" + stderr_str if stderr_str else ""),
                    success=True,
                    user_visible_result=stdout_str.strip()
                    or "Code executed successfully without output.",
                )
            else:
                # Identify the actual exception type if possible from the traceback
                err_lines = stderr_str.strip().split("\n")
                error_summary = "Python Execution Failed"
                if err_lines and err_lines[-1].strip():
                    error_summary = err_lines[-1].strip()

                return self.fail_response(
                    msg=stderr_str or stdout_str, summary=error_summary
                )
        except Exception as e:
            return self.fail_response(
                msg=str(e), summary=f"Failed to execute python code: {type(e).__name__}"
            )
