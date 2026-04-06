"""
LarkCliTool — wraps `lark-cli` as an OpenManus BaseTool so the agent
can operate Feishu/Lark (messages, calendar, docs, tasks, …) via
natural-language instructions that the LLM converts into CLI calls.
"""

from __future__ import annotations

import asyncio
import os
import shlex
import shutil
from pathlib import Path
from typing import Optional

from modules.orchestration.runtime.tools.base import BaseTool, CLIResult, ToolResult


_NPM_GLOBAL_BIN = os.path.expanduser("~/.npm-global/bin")
_BACKEND_NODE_BIN = str(Path(__file__).resolve().parents[4] / "node_modules" / ".bin")


def _is_executable_file(path: str) -> bool:
    return os.path.isfile(path) and os.access(path, os.X_OK)

_DESCRIPTION = """\
Execute a lark-cli command to interact with Feishu/Lark.

Covers 11 domains: IM (messaging), Calendar, Docs, Drive, Sheets, Bitable,
Task, Mail, Contact, Wiki, and Video Conference.

## Quick Reference (Shortcuts — use these first)

### IM (messaging)
  +messages-send   --chat-id oc_xxx --text "Hello"          # send message
  +messages-reply  --message-id om_xxx --text "Got it"      # reply
  +chat-messages-list --chat-id oc_xxx                      # list messages
  +messages-search --query "keyword"                        # search messages
  +chat-search     --query "group name"                     # find chat by name
  +chat-create     --name "New Group"                       # create group

### Calendar
  +agenda                                                   # today's schedule
  +create --summary "Meeting" --start "2026-03-30T10:00:00+08:00" --end "..." --attendee-ids "ou_xxx"
  +freebusy --user-ids "ou_xxx" --start "..." --end "..."   # check availability
  +suggestion --start "..." --end "..." --attendee-ids "ou_xxx" --duration-minutes 30

### Docs
  +create  --title "Title" --markdown "# Content"           # create doc
  +fetch   --document-id "docxXXX"                          # read doc
  +update  --document-id "docxXXX" --markdown "new content" # update doc
  +search  --query "keyword"                                # search docs/files

### Task
  +create --summary "Do X" --due "2026-04-01T18:00:00+08:00"
  +get-my-tasks                                             # list my tasks
  +complete --task-id "..."                                  # mark done
  +update   --task-id "..." --summary "Updated title"

### Sheets
  +create --title "Sheet Name"
  +read   --spreadsheet-id "shtXXX" --sheet-id "sheetName"
  +write  --spreadsheet-id "shtXXX" --sheet-id "sheetName" --range "A1:B2" --values '[["a","b"]]'

### Mail
  +list                                                     # recent emails
  +read --mail-id "..."                                     # read email
  +send --to "user@example.com" --subject "Hi" --body "..."

### Contact
  +search --query "name or email"

### Bitable (multi-dimensional table)
  +records-list  --app-token "appXXX" --table-id "tblXXX"
  +records-create --app-token "appXXX" --table-id "tblXXX" --records '[{"fields":{...}}]'

### Auth helpers
  auth status                                               # check login
  auth login --recommend                                    # re-login

## Output formats
  --format json | pretty | table | csv | ndjson

## Safety
  Add --dry-run to preview write/delete operations before executing.
"""

_PARAMS = {
    "type": "object",
    "properties": {
        "command": {
            "type": "string",
            "description": (
                "The lark-cli sub-command to run (everything after 'lark-cli'). "
                "Examples: 'im +messages-send --chat-id oc_xxx --text Hello', "
                "'calendar +agenda', 'docs +create --title T --markdown M'."
            ),
        },
        "dry_run": {
            "type": "boolean",
            "description": "Append --dry-run to preview the request without side-effects.",
            "default": False,
        },
        "output_format": {
            "type": "string",
            "description": "Override output format (json/pretty/table/csv/ndjson). Default: json.",
            "enum": ["json", "pretty", "table", "csv", "ndjson"],
            "default": "json",
        },
    },
    "required": ["command"],
}


def _find_lark_cli() -> str:
    """Locate lark-cli from env override, PATH, project-local, and npm-global."""
    env_override = (os.getenv("LARK_CLI_BIN") or "").strip()
    if env_override and _is_executable_file(env_override):
        return env_override

    found = shutil.which("lark-cli")
    if found:
        return found

    project_candidate = os.path.join(_BACKEND_NODE_BIN, "lark-cli")
    if _is_executable_file(project_candidate):
        return project_candidate
    if os.name == "nt":
        project_cmd = f"{project_candidate}.cmd"
        if os.path.isfile(project_cmd):
            return project_cmd

    candidate = os.path.join(_NPM_GLOBAL_BIN, "lark-cli")
    if _is_executable_file(candidate):
        return candidate
    if os.name == "nt":
        candidate_cmd = f"{candidate}.cmd"
        if os.path.isfile(candidate_cmd):
            return candidate_cmd

    return "lark-cli"


def _classify_lark_error(message: str) -> str:
    text = (message or "").lower()
    if any(
        key in text
        for key in (
            "command not found",
            "not recognized as an internal or external command",
            "no such file or directory",
            "cannot find the file",
            "is not executable",
        )
    ):
        return "missing_binary"

    if any(
        key in text
        for key in (
            "config init",
            "not initialized",
            "uninitialized",
            "app_secret",
            "app id",
            "app_id",
            "please configure",
            "please init",
            "未初始化",
            "未配置",
        )
    ):
        return "needs_config"

    if "permission" in text or "scope" in text:
        return "permission_scope"

    return "unknown"


class LarkCliTool(BaseTool):
    """Execute lark-cli commands to operate Feishu/Lark resources."""

    name: str = "lark_cli"
    description: str = _DESCRIPTION
    parameters: dict = _PARAMS

    _binary: Optional[str] = None
    _timeout: float = 120.0

    def _bin(self) -> str:
        if self._binary is None:
            self._binary = _find_lark_cli()
        return self._binary

    @staticmethod
    def _build_hint(error_kind: str) -> str:
        if error_kind == "missing_binary":
            return (
                "Hint: lark-cli is not available. In your repo's backend directory run:\n"
                "  npm install\n"
                "Then verify with:\n"
                "  npx lark-cli --version"
            )
        if error_kind == "needs_config":
            return (
                "Hint: lark-cli appears unconfigured. In your local terminal run:\n"
                "  lark-cli config init\n"
                "or:\n"
                "  lark-cli config init --new\n"
                "Follow the link printed in terminal to finish setup, then retry."
            )
        if error_kind == "permission_scope":
            return (
                "Hint: run 'lark_cli' with command "
                "'auth login --scope \"<missing_scope>\"' to grant the required permission."
            )
        return (
            "Hint: check whether lark-cli has been initialized and authorized:\n"
            "  lark-cli config init\n"
            "  lark-cli auth login --recommend"
        )

    async def execute(
        self,
        command: str,
        dry_run: bool = False,
        output_format: str = "json",
        **kwargs,
    ) -> ToolResult:
        if not command or not command.strip():
            return self.fail_response("command is required")

        cmd = command.strip()

        if dry_run and "--dry-run" not in cmd:
            cmd += " --dry-run"

        if output_format and f"--format" not in cmd:
            cmd += f" --format {output_format}"

        env = os.environ.copy()
        path = env.get("PATH", "")
        path_parts = path.split(os.pathsep) if path else []
        prepend_parts = [
            p for p in (_BACKEND_NODE_BIN, _NPM_GLOBAL_BIN) if p and p not in path_parts
        ]
        if prepend_parts:
            env["PATH"] = os.pathsep.join(prepend_parts + path_parts) if path_parts else os.pathsep.join(prepend_parts)

        binary = self._bin()
        if binary == "lark-cli" and shutil.which("lark-cli", path=env.get("PATH", "")) is None:
            return CLIResult(
                output=None,
                error=self._build_hint("missing_binary"),
                system="exit_code=127",
            )
        if binary != "lark-cli" and os.path.sep in binary and not os.path.exists(binary):
            return CLIResult(
                output=None,
                error=(
                    f"Configured lark-cli binary does not exist: {binary}\n\n"
                    f"{self._build_hint('missing_binary')}"
                ),
                system="exit_code=127",
            )

        full_cmd = f"{shlex.quote(binary)} {cmd}"

        try:
            proc = await asyncio.create_subprocess_shell(
                full_cmd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=env,
            )
            stdout_b, stderr_b = await asyncio.wait_for(
                proc.communicate(), timeout=self._timeout
            )
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except Exception:
                pass
            return self.fail_response(
                f"lark-cli command timed out after {self._timeout}s: {cmd}"
            )

        stdout = (stdout_b or b"").decode(errors="replace").strip()
        stderr = (stderr_b or b"").decode(errors="replace").strip()

        if proc.returncode != 0:
            error_msg = stderr or stdout or f"lark-cli exited with code {proc.returncode}"
            hint = self._build_hint(_classify_lark_error(error_msg))
            if hint:
                error_msg += f"\n\n{hint}"
            return CLIResult(
                output=stdout if stdout else None,
                error=error_msg,
                system=f"exit_code={proc.returncode}",
            )

        return CLIResult(
            output=stdout or "(no output)",
            error=stderr if stderr else None,
            system=f"exit_code={proc.returncode}",
        )
