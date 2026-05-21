"""Shell execution tool."""

import asyncio
import json
import os
import re
import shlex
import shutil
import sys
import time
from pathlib import Path
from typing import Any

from loguru import logger

from uniflo.agent.tools.base import Tool, tool_parameters
from uniflo.agent.access_policy import ToolAccessPolicy
from uniflo.agent.tool_access import (
    AccessRequestInterrupt,
    grant_allows,
    is_file_locked_error,
    make_file_blocked_interrupt,
)
from uniflo.agent.tools.sandbox import wrap_command
from uniflo.agent.tools.schema import IntegerSchema, StringSchema, tool_parameters_schema
from uniflo.config.paths import get_media_dir

_IS_WINDOWS = sys.platform == "win32"


@tool_parameters(
    tool_parameters_schema(
        command=StringSchema("The shell command to execute"),
        working_dir=StringSchema("Optional working directory for the command"),
        timeout=IntegerSchema(
            300,
            description=(
                "Idle timeout in seconds. The timer resets whenever stdout/stderr "
                "emits output; increase for quiet long-running commands "
                "(default 300, max 3600)."
            ),
            minimum=1,
            maximum=3600,
        ),
        required=["command"],
    )
)
class ExecTool(Tool):
    """Tool to execute shell commands."""

    def __init__(
        self,
        timeout: int = 300,
        working_dir: str | None = None,
        deny_patterns: list[str] | None = None,
        allow_patterns: list[str] | None = None,
        restrict_to_workspace: bool = False,
        sandbox: str = "",
        path_append: str = "",
        allowed_env_keys: list[str] | None = None,
        allow_exec_for_file_ops: bool = True,
        python_runtime_guard: bool = True,
        access_policy: ToolAccessPolicy | None = None,
        tool_access_service: Any = None,
    ):
        self.timeout = timeout
        self.working_dir = working_dir
        self.sandbox = sandbox
        self.allow_exec_for_file_ops = allow_exec_for_file_ops
        self.python_runtime_guard = python_runtime_guard
        self.deny_patterns = deny_patterns or [
            r"\brm\s+-[rf]{1,2}\b",          # rm -r, rm -rf, rm -fr
            r"\bdel\s+/[fq]\b",              # del /f, del /q
            r"\brmdir\s+/s\b",               # rmdir /s
            r"(?:^|[;&|]\s*)format\b",       # format (as standalone command only)
            r"\b(mkfs|diskpart)\b",          # disk operations
            r"\bdd\s+if=",                   # dd
            r">\s*/dev/sd",                  # write to disk
            r"\b(shutdown|reboot|poweroff)\b",  # system power
            r":\(\)\s*\{.*\};\s*:",          # fork bomb
            # Block writes to uniflo internal state files (#2989).
            # history.jsonl / .dream_cursor are managed by append_history();
            # direct writes corrupt the cursor format and crash /dream.
            r">>?\s*\S*(?:history\.jsonl|\.dream_cursor)",            # > / >> redirect
            r"\btee\b[^|;&<>]*(?:history\.jsonl|\.dream_cursor)",     # tee / tee -a
            r"\b(?:cp|mv)\b(?:\s+[^\s|;&<>]+)+\s+\S*(?:history\.jsonl|\.dream_cursor)",  # cp/mv target
            r"\bdd\b[^|;&<>]*\bof=\S*(?:history\.jsonl|\.dream_cursor)",  # dd of=
            r"\bsed\s+-i[^|;&<>]*(?:history\.jsonl|\.dream_cursor)",  # sed -i
        ]
        self.allow_patterns = allow_patterns or []
        self.restrict_to_workspace = restrict_to_workspace
        self.path_append = path_append
        self.allowed_env_keys = allowed_env_keys or []
        self.access_policy = access_policy
        self.tool_access_service = tool_access_service

    @property
    def name(self) -> str:
        return "exec"

    _MAX_TIMEOUT = 3600
    _MAX_OUTPUT = 10_000
    _RUNTIME_GUARD_SENTINEL = "__UNIFLO_RUNTIME_GUARD__"
    _SCRIPT_EXTENSIONS = {
        ".bat",
        ".cmd",
        ".cjs",
        ".js",
        ".mjs",
        ".ps1",
        ".py",
        ".rb",
        ".sh",
    }
    _MAX_SCRIPT_SCAN_CHARS = 200_000

    @property
    def description(self) -> str:
        return (
            "Execute a shell command and return its output. "
            "Prefer read_file/write_file/edit_file over cat/echo/sed, "
            "and grep/glob over shell find/grep. "
            "Do not use this as the normal way to save generated files to Desktop/Documents/Downloads "
            "or to copy/move/delete local files; use local_document_apply or file_manage so Uniflo "
            "can authorize, snapshot, and audit local file changes. "
            "Only use exec for local files when the user explicitly asks for local command execution. "
            "Use -y or --yes flags to avoid interactive prompts. "
            "Output is truncated at 10 000 chars; idle timeout defaults to 300s "
            "and resets whenever the command emits stdout/stderr."
        )

    @property
    def exclusive(self) -> bool:
        return True

    async def execute(
        self, command: str, working_dir: str | None = None,
        timeout: int | None = None,
        _progress_callback: Any | None = None,
        **kwargs: Any,
    ) -> str:
        cwd = working_dir or self.working_dir or os.getcwd()
        session_key = kwargs.get("_runtime_session_key")
        access_grant = kwargs.get("_access_grant")
        exec_grant_allowed = False
        cwd_path = Path(cwd).expanduser().resolve(strict=False)
        grant_context = {"command": command, "working_dir": str(cwd_path)}
        blocked_candidate_paths: list[Path] = []
        approved_exec_grant_paths = self._approved_exec_grant_paths(access_grant, grant_context)
        active_exec_roots = (
            self.tool_access_service.active_exec_grant_roots(session_key=session_key)
            if self.tool_access_service is not None
            else []
        )

        if self.access_policy is not None:
            decision = self.access_policy.check_exec(command, cwd)
            if not decision.allowed:
                active_grant = (
                    self.tool_access_service.active_grant_for(
                        session_key=session_key,
                        tool_name=self.name,
                        operation="exec",
                        path=cwd_path,
                        context=grant_context,
                    )
                    if decision.requestable and self.tool_access_service is not None
                    else None
                )
                if active_grant:
                    exec_grant_allowed = True
                elif grant_allows(
                    access_grant,
                    tool_name=self.name,
                    operation="exec",
                    path=cwd_path,
                    context=grant_context,
                ):
                    exec_grant_allowed = True
                elif decision.requestable and self.tool_access_service is not None:
                    request = self.tool_access_service.make_request(
                        session_key=session_key,
                        tool_name=self.name,
                        operation="exec",
                        paths=[cwd_path],
                        reason=decision.reason,
                        matched_rule=decision.matched_rule,
                        context=grant_context,
                    )
                    raise AccessRequestInterrupt(request)
                else:
                    return f"Error: {decision.error_message()}"

            external_exec_paths = self._external_exec_paths(command)
            blocked_candidate_paths = list(external_exec_paths)
            if external_exec_paths:
                missing_grants = [
                    path
                    for path in external_exec_paths
                    if not grant_allows(
                        access_grant,
                        tool_name=self.name,
                        operation="exec",
                        path=path,
                        context=grant_context,
                    )
                    and not (
                        self.tool_access_service is not None
                        and self.tool_access_service.active_grant_for(
                            session_key=session_key,
                            tool_name=self.name,
                            operation="exec",
                            path=path,
                            context=grant_context,
                        )
                    )
                ]
                if missing_grants:
                    if self.tool_access_service is not None:
                        request = self.tool_access_service.make_request(
                            session_key=session_key,
                            tool_name=self.name,
                            operation="exec",
                            paths=missing_grants,
                            reason=(
                                "This command may directly operate on local files outside "
                                "the workspace."
                            ),
                            matched_rule="deny.exec.command_path_outside_workspace",
                            context=grant_context,
                        )
                        raise AccessRequestInterrupt(request)
                    return (
                        "Error: Command may operate on local files outside the workspace. "
                        "User authorization is required."
                    )
                exec_grant_allowed = True

        has_exec_grant = exec_grant_allowed or bool(approved_exec_grant_paths) or bool(active_exec_roots)

        # Prevent an LLM-supplied working_dir from escaping the configured
        # workspace when restrict_to_workspace is enabled (#2826). Without
        # this, a caller can pass working_dir="/etc" and then all absolute
        # paths under /etc would pass the _guard_command check that anchors
        # on cwd.
        if self.restrict_to_workspace and self.working_dir and not exec_grant_allowed:
            try:
                requested = Path(cwd).expanduser().resolve()
                workspace_root = Path(self.working_dir).expanduser().resolve()
            except Exception:
                return "Error: working_dir could not be resolved"
            if requested != workspace_root and workspace_root not in requested.parents:
                return "Error: working_dir is outside the configured workspace"

        original_restrict = self.restrict_to_workspace
        if exec_grant_allowed:
            self.restrict_to_workspace = False
        guard_error = self._guard_command(command, cwd)
        self.restrict_to_workspace = original_restrict
        if guard_error:
            return guard_error

        if not self.allow_exec_for_file_ops:
            block = self._guard_shell_file_ops(command)
            if block:
                return block

        if self.sandbox:
            if _IS_WINDOWS:
                logger.warning(
                    "Sandbox '{}' is not supported on Windows; running unsandboxed",
                    self.sandbox,
                )
            else:
                workspace = self.working_dir or cwd
                command = wrap_command(self.sandbox, command, workspace, cwd)
                cwd = str(Path(workspace).resolve())

        effective_timeout = min(timeout or self.timeout, self._MAX_TIMEOUT)
        env = self._build_env()
        if self.python_runtime_guard:
            self._apply_python_runtime_guard_env(
                env,
                cwd_path=cwd_path,
                access_grant=access_grant,
                grant_context=grant_context,
                session_key=session_key,
            )

        if self.path_append:
            if _IS_WINDOWS:
                env["PATH"] = env.get("PATH", "") + os.pathsep + self.path_append
            else:
                env["UNIFLO_PATH_APPEND"] = self.path_append
                command = f'export PATH="$PATH{os.pathsep}$UNIFLO_PATH_APPEND"; {command}'

        try:
            process = await self._spawn(command, cwd, env)
            stdout_parts: list[str] = []
            stderr_parts: list[str] = []
            last_output_at = time.monotonic()

            def _mark_output() -> None:
                nonlocal last_output_at
                last_output_at = time.monotonic()

            readers = [
                asyncio.create_task(
                    self._collect_pipe(
                        process.stdout,
                        stdout_parts,
                        label="STDOUT",
                        on_output=_mark_output,
                        progress_callback=_progress_callback,
                    )
                ),
                asyncio.create_task(
                    self._collect_pipe(
                        process.stderr,
                        stderr_parts,
                        label="STDERR",
                        on_output=_mark_output,
                        progress_callback=_progress_callback,
                    )
                ),
            ]
            wait_task = asyncio.create_task(process.wait())

            try:
                while not wait_task.done():
                    idle_for = time.monotonic() - last_output_at
                    remaining = max(0.0, float(effective_timeout) - idle_for)
                    if remaining <= 0:
                        await self._kill_process(process)
                        return (
                            f"Error: Command timed out after {effective_timeout} seconds "
                            "without output"
                        )
                    try:
                        await asyncio.wait_for(asyncio.shield(wait_task), timeout=min(1.0, remaining))
                    except asyncio.TimeoutError:
                        continue
                await asyncio.gather(*readers, return_exceptions=True)
            except asyncio.CancelledError:
                await self._kill_process(process)
                raise
            finally:
                for reader in readers:
                    if not reader.done():
                        reader.cancel()
                await asyncio.gather(*readers, return_exceptions=True)
                if not wait_task.done():
                    wait_task.cancel()
                    await asyncio.gather(wait_task, return_exceptions=True)

            output_parts = []

            stdout = "".join(stdout_parts)
            stderr = "".join(stderr_parts)

            if stdout:
                output_parts.append(stdout)

            if stderr:
                stderr_text = stderr
                if stderr_text.strip():
                    output_parts.append(f"STDERR:\n{stderr_text}")

            output_parts.append(f"\nExit code: {process.returncode}")

            result = "\n".join(output_parts) if output_parts else "(no output)"

            runtime_event = self._parse_runtime_guard_event(result)
            if runtime_event is not None:
                self._raise_or_return_runtime_guard_event(
                    runtime_event,
                    session_key=session_key,
                    command=command,
                    cwd_path=cwd_path,
                    grant_context=grant_context,
                    access_grant=access_grant,
                )

            if has_exec_grant and is_file_locked_error(result):
                blocked_path = self._file_blocked_path(
                    blocked_candidate_paths=blocked_candidate_paths,
                    approved_exec_grant_paths=approved_exec_grant_paths,
                    fallback=cwd_path,
                )
                raise make_file_blocked_interrupt(
                    session_key=session_key,
                    tool_name=self.name,
                    operation="exec",
                    path=blocked_path,
                    error=result,
                    context=grant_context,
                )

            max_len = self._MAX_OUTPUT
            if len(result) > max_len:
                half = max_len // 2
                result = (
                    result[:half]
                    + f"\n\n... ({len(result) - max_len:,} chars truncated) ...\n\n"
                    + result[-half:]
                )

            return result

        except Exception as e:
            if has_exec_grant and is_file_locked_error(e):
                blocked_path = self._file_blocked_path(
                    blocked_candidate_paths=blocked_candidate_paths,
                    approved_exec_grant_paths=approved_exec_grant_paths,
                    fallback=cwd_path,
                )
                raise make_file_blocked_interrupt(
                    session_key=session_key,
                    tool_name=self.name,
                    operation="exec",
                    path=blocked_path,
                    error=e,
                    context=grant_context,
                )
            return f"Error executing command: {str(e)}"

    def _approved_exec_grant_paths(
        self,
        access_grant: Any,
        grant_context: dict[str, Any],
    ) -> list[Path]:
        if access_grant is None:
            return []
        data = access_grant.to_dict() if hasattr(access_grant, "to_dict") else access_grant
        if not isinstance(data, dict) or not data.get("approved"):
            return []
        paths: list[Path] = []
        for raw in data.get("paths") or []:
            try:
                path = Path(raw).expanduser().resolve(strict=False)
            except Exception:
                continue
            if grant_allows(
                data,
                tool_name=self.name,
                operation="exec",
                path=path,
                context=grant_context,
            ):
                paths.append(path)
        return paths

    def _apply_python_runtime_guard_env(
        self,
        env: dict[str, str],
        *,
        cwd_path: Path,
        access_grant: Any,
        grant_context: dict[str, Any],
        session_key: str | None,
    ) -> None:
        if not (self.restrict_to_workspace and self.working_dir):
            return
        try:
            workspace_root = Path(self.working_dir).expanduser().resolve(strict=False)
        except Exception:
            return
        guard_dir = Path(__file__).with_name("runtime_guard").resolve(strict=False)
        existing_pythonpath = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            str(guard_dir)
            if not existing_pythonpath
            else str(guard_dir) + os.pathsep + existing_pythonpath
        )
        runtime_tmp = workspace_root / ".uniflo" / "exec_tmp"
        try:
            runtime_tmp.mkdir(parents=True, exist_ok=True)
        except OSError:
            runtime_tmp = workspace_root
        env["UNIFLO_RUNTIME_GUARD"] = "1"
        env["UNIFLO_WORKSPACE_ROOT"] = str(workspace_root)
        env["UNIFLO_RUNTIME_ALLOW_ROOTS"] = json.dumps([str(runtime_tmp)])
        env["UNIFLO_LIBRARY_ROOT"] = (
            str(self.access_policy.library_root)
            if self.access_policy is not None and self.access_policy.library_root is not None
            else ""
        )
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        env["TMPDIR"] = str(runtime_tmp)
        env["TEMP"] = str(runtime_tmp)
        env["TMP"] = str(runtime_tmp)

        approved_paths = self._approved_exec_grant_paths(access_grant, grant_context)
        env["UNIFLO_EXEC_GRANT_PATHS"] = json.dumps([str(path) for path in approved_paths])
        active_roots = (
            self.tool_access_service.active_exec_grant_roots(session_key=session_key)
            if self.tool_access_service is not None
            else []
        )
        env["UNIFLO_EXEC_GRANT_ROOTS"] = json.dumps(active_roots)
        grant_data = access_grant.to_dict() if hasattr(access_grant, "to_dict") else access_grant
        runtime_op = ""
        if isinstance(grant_data, dict):
            context = grant_data.get("context")
            if isinstance(context, dict):
                runtime_op = str(context.get("operation") or context.get("runtime_operation") or "")
        active_ops = (
            self.tool_access_service.active_exec_grant_operations(session_key=session_key)
            if self.tool_access_service is not None
            else []
        )
        env["UNIFLO_EXEC_GRANT_OPS"] = json.dumps([runtime_op] if runtime_op else active_ops)

    @classmethod
    def _parse_runtime_guard_event(cls, text: str) -> dict[str, Any] | None:
        if cls._RUNTIME_GUARD_SENTINEL not in text:
            return None
        for line in text.splitlines():
            if cls._RUNTIME_GUARD_SENTINEL not in line:
                continue
            _, _, raw = line.partition(cls._RUNTIME_GUARD_SENTINEL)
            try:
                event = json.loads(raw.strip())
            except json.JSONDecodeError:
                continue
            if isinstance(event, dict):
                return event
        return None

    def _raise_or_return_runtime_guard_event(
        self,
        event: dict[str, Any],
        *,
        session_key: str | None,
        command: str,
        cwd_path: Path,
        grant_context: dict[str, Any],
        access_grant: Any,
    ) -> None:
        raw_path = event.get("path")
        try:
            path = Path(str(raw_path)).expanduser().resolve(strict=False)
        except Exception:
            path = cwd_path
        if grant_allows(
            access_grant,
            tool_name=self.name,
            operation="exec",
            path=path,
            context=grant_context,
        ):
            return
        requestable = bool(event.get("requestable", True))
        reason = str(event.get("reason") or "Python code may operate on local files outside the workspace.")
        matched_rule = str(event.get("matched_rule") or "deny.exec.runtime_external_path")
        if requestable and self.tool_access_service is not None:
            request = self.tool_access_service.make_request(
                session_key=session_key,
                tool_name=self.name,
                operation="exec",
                paths=[path],
                reason=reason,
                matched_rule=matched_rule,
                context={
                    **grant_context,
                    "runtime_guard": True,
                    "operation": str(event.get("operation") or "write"),
                    "runtime_operation": str(event.get("operation") or "write"),
                    "runtime_path": str(path),
                    "command": command,
                    "working_dir": str(cwd_path),
                },
            )
            raise AccessRequestInterrupt(request)
        raise RuntimeError(f"Python runtime guard blocked {path}: {reason}")

    @staticmethod
    def _file_blocked_path(
        *,
        blocked_candidate_paths: list[Path],
        approved_exec_grant_paths: list[Path],
        fallback: Path,
    ) -> Path:
        if blocked_candidate_paths:
            return blocked_candidate_paths[0]
        if approved_exec_grant_paths:
            return approved_exec_grant_paths[0]
        return fallback

    @staticmethod
    async def _collect_pipe(
        pipe: asyncio.StreamReader | None,
        out: list[str],
        *,
        label: str,
        on_output: Any,
        progress_callback: Any | None,
    ) -> None:
        if pipe is None:
            return
        while True:
            chunk = await pipe.read(4096)
            if not chunk:
                break
            text = chunk.decode("utf-8", errors="replace")
            out.append(text)
            on_output()
            if progress_callback is None:
                continue
            preview = text.strip()
            if not preview:
                continue
            if len(preview) > 1200:
                preview = preview[:1200] + "\n...[truncated live output]..."
            try:
                await progress_callback(f"{label}:\n{preview}")
            except TypeError:
                await progress_callback(f"{label}:\n{preview}", tool_hint=False)
            except Exception as exc:
                logger.debug("Exec progress callback failed: {}", exc)

    @staticmethod
    async def _spawn(
        command: str, cwd: str, env: dict[str, str],
    ) -> asyncio.subprocess.Process:
        """Launch *command* in a platform-appropriate shell."""
        if _IS_WINDOWS:
            comspec = env.get("COMSPEC", os.environ.get("COMSPEC", "cmd.exe"))
            return await asyncio.create_subprocess_exec(
                comspec, "/c", command,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                cwd=cwd,
                env=env,
            )
        bash = shutil.which("bash") or "/bin/bash"
        return await asyncio.create_subprocess_exec(
            bash, "-l", "-c", command,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            cwd=cwd,
            env=env,
        )

    @staticmethod
    async def _kill_process(process: asyncio.subprocess.Process) -> None:
        """Kill a subprocess and reap it to prevent zombies."""
        process.kill()
        try:
            await asyncio.wait_for(process.wait(), timeout=5.0)
        except asyncio.TimeoutError:
            pass
        finally:
            if not _IS_WINDOWS:
                try:
                    os.waitpid(process.pid, os.WNOHANG)
                except (ProcessLookupError, ChildProcessError) as e:
                    logger.debug("Process already reaped or not found: {}", e)

    def _build_env(self) -> dict[str, str]:
        """Build a minimal environment for subprocess execution.

        On Unix, a small curated environment is passed through.  PATH is
        preserved from the parent process so subprocesses see the same tool
        discovery surface without forwarding secrets or arbitrary variables.

        On Windows, ``cmd.exe`` has no login-profile mechanism, so a curated
        set of system variables (including PATH) is forwarded.  API keys and
        other secrets are still excluded.
        """
        if _IS_WINDOWS:
            sr = os.environ.get("SYSTEMROOT", r"C:\Windows")
            env = {
                "SYSTEMROOT": sr,
                "COMSPEC": os.environ.get("COMSPEC", f"{sr}\\system32\\cmd.exe"),
                "USERPROFILE": os.environ.get("USERPROFILE", ""),
                "HOMEDRIVE": os.environ.get("HOMEDRIVE", "C:"),
                "HOMEPATH": os.environ.get("HOMEPATH", "\\"),
                "TEMP": os.environ.get("TEMP", f"{sr}\\Temp"),
                "TMP": os.environ.get("TMP", f"{sr}\\Temp"),
                "PATHEXT": os.environ.get("PATHEXT", ".COM;.EXE;.BAT;.CMD"),
                "PATH": os.environ.get("PATH", f"{sr}\\system32;{sr}"),
                "APPDATA": os.environ.get("APPDATA", ""),
                "LOCALAPPDATA": os.environ.get("LOCALAPPDATA", ""),
                "ProgramData": os.environ.get("ProgramData", ""),
                "ProgramFiles": os.environ.get("ProgramFiles", ""),
                "ProgramFiles(x86)": os.environ.get("ProgramFiles(x86)", ""),
                "ProgramW6432": os.environ.get("ProgramW6432", ""),
            }
            for key in self.allowed_env_keys:
                val = os.environ.get(key)
                if val is not None:
                    env[key] = val
            return env
        home = os.environ.get("HOME", "/tmp")
        env = {
            "HOME": home,
            "LANG": os.environ.get("LANG", "C.UTF-8"),
            "PATH": os.environ.get("PATH", os.defpath),
            "TERM": os.environ.get("TERM", "dumb"),
        }
        for key in self.allowed_env_keys:
            val = os.environ.get(key)
            if val is not None:
                env[key] = val
        return env

    _FILE_OP_BLOCK_PATTERNS = (
        r"\bcp\b",
        r"\bcopy\b",
        r"\bxcopy\b",
        r"\brobocopy\b",
        r"\brm\b",
        r"\bmv\b",
        r"\bmkdir\b",
        r"\bmd\b",
        r"\brmdir\b",
        r"\bdel\b\s+[\\/]",
        r"\bCopy-Item\b",
        r"\bRemove-Item\b",
        r"\bMove-Item\b",
        r"\bNew-Item\b",
        r"\bshred\b",
        r"\bunlink\b",
    )

    def _guard_shell_file_ops(self, command: str) -> str | None:
        """When allow_exec_for_file_ops is False, refuse commands that often mutate paths."""
        for pattern in self._FILE_OP_BLOCK_PATTERNS:
            if re.search(pattern, command, re.IGNORECASE):
                return (
                    "Error: Shell file operations are disabled (tools.exec.allow_exec_for_file_ops=false). "
                    "Use the file_manage tool for copy/move/delete/mkdir."
                )
        return None

    def _guard_command(self, command: str, cwd: str) -> str | None:
        """Best-effort safety guard for potentially destructive commands."""
        cmd = command.strip()
        lower = cmd.lower()

        for pattern in self.deny_patterns:
            if re.search(pattern, lower):
                return "Error: Command blocked by safety guard (dangerous pattern detected)"

        if self.allow_patterns:
            if not any(re.search(p, lower) for p in self.allow_patterns):
                return "Error: Command blocked by safety guard (not in allowlist)"

        from uniflo.security.network import contains_internal_url
        if contains_internal_url(cmd):
            return "Error: Command blocked by safety guard (internal/private URL detected)"

        if self.restrict_to_workspace:
            if "..\\" in cmd or "../" in cmd:
                return "Error: Command blocked by safety guard (path traversal detected)"

            cwd_path = Path(cwd).resolve()

            for raw in self._extract_absolute_paths(cmd):
                try:
                    expanded = os.path.expandvars(raw.strip())
                    p = Path(expanded).expanduser().resolve()
                except Exception:
                    continue

                media_path = get_media_dir().resolve()
                if (p.is_absolute()
                    and cwd_path not in p.parents
                    and p != cwd_path
                    and media_path not in p.parents
                    and p != media_path
                ):
                    return "Error: Command blocked by safety guard (path outside working dir)"

        return None

    def _external_exec_paths(self, command: str) -> list[Path]:
        """External paths in the command or a workspace script require explicit authorization."""
        if not (self.restrict_to_workspace and self.working_dir):
            return []
        try:
            workspace_root = Path(self.working_dir).expanduser().resolve(strict=False)
        except Exception:
            return []
        external: list[Path] = []
        seen: set[str] = set()

        def add_if_external(raw: str) -> None:
            try:
                expanded = os.path.expandvars(raw.strip())
                path = Path(expanded).expanduser().resolve(strict=False)
            except Exception:
                return
            if not path.is_absolute():
                return
            if path == workspace_root or workspace_root in path.parents:
                return
            key = str(path)
            if key not in seen:
                seen.add(key)
                external.append(path)

        for raw in self._extract_absolute_paths(command):
            add_if_external(raw)

        for script_path in self._workspace_script_paths(command, workspace_root):
            try:
                with script_path.open("r", encoding="utf-8", errors="ignore") as fh:
                    script_text = fh.read(self._MAX_SCRIPT_SCAN_CHARS)
            except OSError:
                continue
            for raw in self._extract_absolute_paths(script_text):
                add_if_external(raw)

        return external

    def _workspace_script_paths(self, command: str, workspace_root: Path) -> list[Path]:
        """Return workspace scripts that a command appears to execute."""
        cwd = Path(self.working_dir or os.getcwd()).expanduser().resolve(strict=False)
        try:
            tokens = shlex.split(command, posix=not _IS_WINDOWS)
        except ValueError:
            tokens = re.findall(r'"[^"]+"|\'[^\']+\'|\S+', command)

        scripts: list[Path] = []
        seen: set[str] = set()
        for token in tokens:
            clean = token.strip().strip('"').strip("'")
            if not clean or clean.startswith("-"):
                continue
            suffix = Path(clean).suffix.lower()
            if suffix not in self._SCRIPT_EXTENSIONS:
                continue
            candidate = Path(os.path.expandvars(clean)).expanduser()
            if not candidate.is_absolute():
                candidate = cwd / candidate
            try:
                resolved = candidate.resolve(strict=False)
            except OSError:
                continue
            if not (resolved == workspace_root or workspace_root in resolved.parents):
                continue
            if not resolved.is_file():
                continue
            key = str(resolved)
            if key not in seen:
                seen.add(key)
                scripts.append(resolved)
        return scripts

    @staticmethod
    def _extract_absolute_paths(command: str) -> list[str]:
        # Windows: match drive-root paths like `C:\` as well as `C:\path\to\file`
        # NOTE: `*` is required so `C:\` (nothing after the slash) is still extracted.
        win_paths = re.findall(r"[A-Za-z]:\\[^\s\"'|><;]*", command)
        posix_paths = re.findall(r"(?:^|[\s|>'\"])(/[^\s\"'>;|<]+)", command) # POSIX: /absolute only
        # Match real home-relative paths such as ~/Desktop/file, but avoid
        # treating a bare "~" inside Python code (expanduser("~")) as the final
        # filesystem target; runtime guard handles that dynamic path.
        home_paths = re.findall(r"(?:^|[\s|>'\"])(~(?:[/\\][^\s\"'>;|<),\]]+|[A-Za-z0-9._-]+[/\\][^\s\"'>;|<),\]]+))", command)
        return win_paths + posix_paths + home_paths
