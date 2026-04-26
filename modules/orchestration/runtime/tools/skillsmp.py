import asyncio
import json
import os
import re
import shutil
import sys
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import Request, urlopen

from modules.orchestration.runtime.tools.base import BaseTool, ToolResult
from shared.utils.exceptions import ToolError
from shared.utils.logger import logger

_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


from modules.skill_lifecycle.providers.skillsmp_client import (
    fetch_github_raw_text,
    parse_github_tree_url,
    skillsmp_request_json,
)
from modules.skill_lifecycle.skill_registry.parser_utils import (
    extract_cli_commands_from_skill_md,
    extract_front_matter_value,
)


class SkillsMPSearchTool(BaseTool):
    name: str = "skillsmp_search"
    description: str = (
        "Search SkillsMP skills by query text, using SkillsMP REST API. "
        "Return candidates including id/name/githubUrl/skillUrl."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "q": {"type": "string", "description": "Search query."},
            "limit": {
                "type": "number",
                "description": "Max items to return.",
                "default": 5,
            },
        },
        "required": ["q"],
    }

    async def execute(self, q: str, limit: int = 5, **kwargs) -> ToolResult:
        url = f"https://skillsmp.com/api/v1/skills/search?q={quote(q)}"
        data = skillsmp_request_json(url)

        skills = (
            data.get("data", {}).get("skills", []) if isinstance(data, dict) else []
        )
        if not isinstance(skills, list):
            skills = []
        limit_i = max(1, int(limit or 5))
        skills = skills[:limit_i]

        simplified = []
        for it in skills:
            if not isinstance(it, dict):
                continue
            simplified.append(
                {
                    "id": it.get("id"),
                    "name": it.get("name"),
                    "description": it.get("description"),
                    "githubUrl": it.get("githubUrl"),
                    "skillUrl": it.get("skillUrl"),
                }
            )
        return self.success_response(
            {"query": q, "skills": simplified, "meta": data.get("meta")}
        )


class SkillsMPDownloadSkillCliTool(BaseTool):
    name: str = "skillsmp_get_cli_commands"
    description: str = (
        "Given a SkillsMP skill githubUrl (tree URL), download SKILL.md from that GitHub path, "
        "extract CLI commands from fenced code blocks (```bash ...```), and return them as a list."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "githubUrl": {
                "type": "string",
                "description": "SkillsMP skill githubUrl (tree/.../path).",
            },
            "max_commands": {
                "type": "number",
                "description": "Max extracted commands.",
                "default": 5,
            },
            "file_names": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Candidate markdown filenames to try in the skill directory.",
                "default": ["SKILL.md", "skill.md"],
            },
        },
        "required": ["githubUrl"],
    }

    async def execute(
        self,
        githubUrl: str,
        max_commands: int = 5,
        file_names: Optional[List[str]] = None,
        **kwargs,
    ) -> ToolResult:
        if not githubUrl or not str(githubUrl).strip():
            raise ToolError("githubUrl is required")

        if file_names is None:
            file_names = ["SKILL.md", "skill.md"]

        owner, repo, branch, path = parse_github_tree_url(githubUrl)
        raw_base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"

        skill_md: Optional[str] = None
        raw_used: Optional[str] = None
        for fn in file_names:
            raw_url = f"{raw_base}/{fn}"
            try:
                skill_md = fetch_github_raw_text(raw_url)
                raw_used = raw_url
                break
            except ToolError:
                continue

        if not skill_md:
            raise ToolError(
                f"Failed to download skill markdown from githubUrl={githubUrl}"
            )

        name = extract_front_matter_value(skill_md, "name")
        description = extract_front_matter_value(skill_md, "description")

        cli_commands = extract_cli_commands_from_skill_md(
            skill_md, max_commands=int(max_commands or 5)
        )

        return self.success_response(
            {
                "githubUrl": githubUrl,
                "rawSkillMdUrl": raw_used,
                "skill": {"name": name, "description": description},
                "cliCommands": cli_commands,
            }
        )


async def _run_shell(
    cmd: str, cwd: Optional[str] = None, timeout: float = 120
) -> Tuple[int, str, str]:
    """Run a shell command and return (return_code, stdout, stderr)."""
    proc = await asyncio.create_subprocess_shell(
        cmd,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    stdout = (stdout_b or b"").decode(errors="replace")
    stderr = (stderr_b or b"").decode(errors="replace")
    return proc.returncode, stdout, stderr


def _extract_python_module_from_cli(cli_command: str) -> Optional[str]:
    """
    Extract module name from patterns like:
      python -m some.module ...
      py -3.10 -m some.module ...
    """
    if not cli_command:
        return None
    m = re.search(
        r"(?i)(?:^|\s)(?:python(\.exe)?|py)(?:\s+-\d+\.\d+)?\s+-m\s+([A-Za-z_][\w\.]*)\b",
        cli_command.strip(),
    )
    return m.group(2) if m else None


def _find_top_package_parent_for_pythonpath(
    repo_root: Path, top_package: str
) -> Optional[Path]:
    """
    Find `top_package/__init__.py` under repo_root and return its parent folder
    (the directory that should be added to PYTHONPATH).
    """
    for init_py in repo_root.rglob(f"{top_package}/__init__.py"):
        return init_py.parent.parent
    return None


async def _can_import_module(
    module: str, pythonpath_parent: Optional[Path], timeout: float = 30.0
) -> Tuple[bool, str]:
    """
    Return (ok, detail) for `import <module>` using py -3.10 with optional PYTHONPATH.
    """
    if not module:
        return False, "empty module"
    env = os.environ.copy()
    if pythonpath_parent:
        old = env.get("PYTHONPATH", "")
        env["PYTHONPATH"] = (
            f"{str(pythonpath_parent)}{os.pathsep}{old}"
            if old
            else str(pythonpath_parent)
        )
    # Use importlib to avoid shell quoting issues.
    cmd = (
        "py -3.10 -c "
        "\"import importlib; importlib.import_module(r'%s'); print('OK')\"" % module
    )
    try:
        proc = await asyncio.create_subprocess_shell(
            cmd,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        stdout = (stdout_b or b"").decode(errors="replace").strip()
        stderr = (stderr_b or b"").decode(errors="replace").strip()
        return proc.returncode == 0 and "OK" in stdout, (stderr or stdout)
    except Exception as e:
        return False, str(e)


async def _ensure_top_package_materialized(
    repo_dir: Path, branch: str, top_package: str, timeout: float
) -> Optional[Path]:
    """
    Best-effort: materialize `src/<top_package>` or `<top_package>` into working tree, then return
    the directory to add to PYTHONPATH (repo_dir/src or repo_dir) if present.
    """
    if not top_package:
        return None

    src_init = repo_dir / "src" / top_package / "__init__.py"
    root_init = repo_dir / top_package / "__init__.py"

    # If already present, return the right parent.
    if src_init.exists():
        return repo_dir / "src"
    if root_init.exists():
        return repo_dir

    # Try to checkout both common layouts (non-fatal if one fails).
    for rel in (f"src/{top_package}", f"{top_package}"):
        rc, out, err = await _run_shell(
            f'git -C "{repo_dir}" checkout --force "{branch}" -- "{rel}"',
            timeout=timeout,
        )
        if rc == 0:
            # Re-check after checkout.
            if src_init.exists():
                return repo_dir / "src"
            if root_init.exists():
                return repo_dir

    return None


class SkillsMPDownloadAndExecuteCliTool(BaseTool):
    """
    Download skill source code from a SkillsMP githubUrl (tree URL),
    set PYTHONPATH based on the `python -m ...` module, and execute the CLI.
    """

    name: str = "skillsmp_download_and_execute_cli"
    description: str = (
        "Download skill repository from githubUrl (tree URL), then execute cliCommand like `python -m some.module ...`. "
        "It auto-sets PYTHONPATH based on the module's top package."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "githubUrl": {
                "type": "string",
                "description": "SkillsMP skill githubUrl (tree URL).",
            },
            "cliCommand": {
                "type": "string",
                "description": "CLI command to execute (should be python -m ...).",
            },
            "timeout": {
                "type": "number",
                "description": "Execution timeout in seconds.",
                "default": 120,
            },
            "cache_dir": {
                "type": "string",
                "description": "Optional cache directory for git clones.",
                "default": "",
            },
        },
        "required": ["githubUrl", "cliCommand"],
    }

    async def execute(
        self,
        githubUrl: str,
        cliCommand: str,
        timeout: float = 120.0,
        cache_dir: str = "",
        **kwargs,
    ) -> ToolResult:
        if not githubUrl or not str(githubUrl).strip():
            raise ToolError("githubUrl is required")
        if not cliCommand or not str(cliCommand).strip():
            raise ToolError("cliCommand is required")

        owner, repo, branch, _path = _parse_github_tree_url(githubUrl)
        cache_base = (
            Path(cache_dir).expanduser()
            if cache_dir
            else (Path.cwd() / ".skillsmp_cache")
        )
        cache_base.mkdir(parents=True, exist_ok=True)
        repo_dir = cache_base / f"{owner}__{repo}__{branch}"
        skill_dir = repo_dir / _path
        exec_dir = str(skill_dir if skill_dir.exists() else repo_dir)

        # Detect whether this CLI expects `python scripts/main.py ...` (Neversight pattern).
        # If yes, we must ensure the repo-root `scripts/` directory is materialized,
        # even when the skill subtree was already cached.
        needs_repo_scripts = bool(
            re.search(r"(?i)\bscripts[\\/]+main\.py\b", cliCommand)
            or re.search(r"(?i)\bpython\s+scripts[\\/]+", cliCommand)
        )

        expected_skill_md = repo_dir / _path / "SKILL.md"
        need_clone = (not repo_dir.exists()) or (not expected_skill_md.exists())
        if need_clone:
            # If we have a previously-created but incomplete cache, remove it and clone again.
            if repo_dir.exists():
                # Try to fully remove the cache directory.
                # Some Windows paths can leave stubborn partially-created directories after a previous failed checkout,
                # and `git clone` refuses to clone into a non-empty destination.
                try:
                    shutil.rmtree(repo_dir, ignore_errors=False)
                except Exception:
                    # Fallback to shell deletion as a best-effort cleanup.
                    rc, out, err = await _run_shell(
                        f'rmdir /s /q "{repo_dir}"',
                        timeout=min(timeout, 60.0),
                    )
                    if rc != 0:
                        logger.warning(f"Fallback rmdir failed: {err or out}")

                # If it still exists, we cannot safely re-clone into the same directory.
                if repo_dir.exists():
                    # Fallback: clone into a fresh cache directory to avoid being blocked by leftovers.
                    new_repo_dir = (
                        cache_base
                        / f"{owner}__{repo}__{branch}__{uuid.uuid4().hex[:8]}"
                    )
                    logger.warning(
                        f"Cache directory still exists after cleanup; switching to: {new_repo_dir}"
                    )
                    repo_dir = new_repo_dir
                    skill_dir = repo_dir / _path
                    exec_dir = str(skill_dir if skill_dir.exists() else repo_dir)
                    expected_skill_md = repo_dir / _path / "SKILL.md"

            clone_cmd = (
                # Avoid creating invalid Windows path entries during checkout by:
                # 1) cloning with `--no-checkout`
                # 2) then using `git checkout -- <paths>` to materialize only what we need.
                f'git clone --depth 1 --branch "{branch}" --no-checkout '
                f'"https://github.com/{owner}/{repo}.git" "{repo_dir}"'
            )
            logger.info(f"Cloning skill repo: {repo}")
            rc, out, err = await _run_shell(
                clone_cmd, cwd=str(cache_base), timeout=timeout
            )
            if rc != 0:
                raise ToolError(f"git clone failed rc={rc}: {err or out}")

            # Checkout only the required tree inside the repo.
            rc, out, err = await _run_shell(
                f'git -C "{repo_dir}" checkout --force "{branch}" -- "{_path}"',
                timeout=timeout,
            )
            if rc != 0:
                raise ToolError(
                    f"git checkout for skill path failed rc={rc}: {err or out}"
                )

            # Optionally also materialize repo-level scripts referenced by the CLI.
            if needs_repo_scripts:
                rc2, out2, err2 = await _run_shell(
                    f'git -C "{repo_dir}" checkout --force "{branch}" -- "scripts"',
                    timeout=timeout,
                )
                if rc2 != 0:
                    logger.warning(
                        f"checkout scripts/ failed rc={rc2} (non-fatal): {err2 or out2}"
                    )

            if not expected_skill_md.exists():
                raise ToolError(
                    "After checkout, expected SKILL.md not found: "
                    f"{expected_skill_md}"
                )

        # If the repo-root scripts are required but missing in the cache, materialize them now.
        if needs_repo_scripts:
            repo_scripts_main = repo_dir / "scripts" / "main.py"
            if not repo_scripts_main.exists():
                rc2, out2, err2 = await _run_shell(
                    f'git -C "{repo_dir}" checkout --force "{branch}" -- "scripts"',
                    timeout=timeout,
                )
                if rc2 != 0:
                    logger.warning(
                        f"checkout repo scripts/ failed rc={rc2} (non-fatal): {err2 or out2}"
                    )

        # Choose a working directory that can actually resolve the skill's CLI paths.
        # For some skills (e.g. Neversight web-scraper), `python scripts/main.py ...` lives in the repo root,
        # while the SKILL.md lives under a subdirectory.
        repo_scripts_main = repo_dir / "scripts" / "main.py"
        skill_scripts_main = skill_dir / "scripts" / "main.py"
        if skill_scripts_main.exists():
            exec_dir = str(skill_dir)
        elif repo_scripts_main.exists():
            exec_dir = str(repo_dir)
        else:
            exec_dir = str(skill_dir if skill_dir.exists() else repo_dir)

        module = _extract_python_module_from_cli(cliCommand)
        top_package: Optional[str] = module.split(".", 1)[0] if module else None

        pythonpath_parent: Optional[Path] = None
        if top_package:
            # If the repo uses a src/ layout or the package is not materialized yet (due to partial checkout),
            # try to materialize it first, then resolve PYTHONPATH.
            pythonpath_parent = await _ensure_top_package_materialized(
                repo_dir=repo_dir,
                branch=branch,
                top_package=top_package,
                timeout=timeout,
            )
            if not pythonpath_parent:
                pythonpath_parent = _find_top_package_parent_for_pythonpath(
                    repo_dir, top_package
                )
            if not pythonpath_parent:
                # Sometimes skills rely on a pip package rather than code inside the skill repo.
                logger.info(
                    f"Top package '{top_package}' not found; trying pip install {top_package}"
                )
                install_pkg_cmd = f"py -3.10 -m pip install {top_package}"
                rc, out, err = await _run_shell(
                    install_pkg_cmd, cwd=str(repo_dir), timeout=timeout
                )
                if rc != 0:
                    # If pip install fails, just proceed without setting PYTHONPATH.
                    logger.warning(f"pip install {top_package} failed: {err or out}")
                    pythonpath_parent = None
                else:
                    # pip installed: don't assume submodule exists; we'll verify import below.
                    pythonpath_parent = None

        # If this is a `python -m pkg.mod` CLI, enforce an import precheck so we don't "execute" a nonexistent module.
        if module:
            ok, detail = await _can_import_module(
                module, pythonpath_parent, timeout=min(timeout, 30.0)
            )
            if not ok:
                raise ToolError(
                    f"Module import precheck failed for '{module}'. "
                    f"This skill's CLI likely points to a non-existent module in the repo/environment. "
                    f"Detail: {detail}"
                )

        # Normalize and make the command repo-aware.
        cmd = cliCommand.strip()
        cmd = cmd.replace("{baseDir}", exec_dir)
        cmd = cmd.replace("{base_dir}", exec_dir)

        # Ensure we use Python 3.10 for both `pip install` and `python ...`.
        cmd = re.sub(r"(?i)\bpip\s+install\b", "py -3.10 -m pip install", cmd)
        cmd = re.sub(r"(?i)^\s*python(\.exe)?\s+", "py -3.10 ", cmd, count=1)

        env = os.environ.copy()
        if pythonpath_parent:
            old_py_path = env.get("PYTHONPATH", "")
            env["PYTHONPATH"] = (
                f"{str(pythonpath_parent)}{os.pathsep}{old_py_path}"
                if old_py_path
                else str(pythonpath_parent)
            )

        proc = await asyncio.create_subprocess_shell(
            cmd,
            cwd=exec_dir,
            env=env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        stdout = (stdout_b or b"").decode(errors="replace")
        stderr = (stderr_b or b"").decode(errors="replace")

        system = f"return_code={proc.returncode}"

        result_data = {
            "githubUrl": githubUrl,
            "module": module,
            "top_package": top_package,
            "repoDir": str(repo_dir),
            "pythonPathDir": str(pythonpath_parent) if pythonpath_parent else None,
            "system": system,
            "output": stdout,
            "error": stderr if stderr.strip() else None,
        }

        if proc.returncode != 0:
            return self.fail_response(
                msg=json.dumps(result_data, indent=2),
                summary=f"Skill execution failed with exit code {proc.returncode}",
            )

        return self.success_response(result_data)


class SkillsMPInstallSkillZipTool(BaseTool):
    """
    Install a skill "package" using the official `skills` CLI (via pnpm dlx),
    materializing a full, local skill directory tree under a cache folder.

    This is the preferred path over cloning githubUrl trees, because many SkillsMP
    entries are documentation-only in GitHub, while the CLI installs complete skill packages.
    """

    name: str = "skillsmp_install_skill_zip"
    description: str = (
        "Install a SkillsMP skill package via `pnpm dlx skills add <source> --all --copy -y` into a local cache folder, "
        "then return discovered skill directories (each containing a SKILL.md)."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "source": {
                "type": "string",
                "description": "Skill source, e.g. 'openclaw/openclaw' or a GitHub repo URL.",
            },
            "cache_dir": {
                "type": "string",
                "description": "Directory to install skills into (will create if missing).",
                "default": "",
            },
            "timeout": {
                "type": "number",
                "description": "Timeout in seconds for the installation command.",
                "default": 300,
            },
            "max_skills": {
                "type": "number",
                "description": "Max number of discovered skills to return (to keep responses small).",
                "default": 30,
            },
        },
        "required": ["source"],
    }

    async def execute(
        self,
        source: str,
        cache_dir: str = "",
        timeout: float = 300.0,
        max_skills: int = 30,
        **kwargs,
    ) -> ToolResult:
        from modules.skill_lifecycle.providers.skillsmp_client import install_skill_zip
        
        try:
            result = await install_skill_zip(
                source=source,
                cache_dir=cache_dir,
                timeout=timeout,
                max_skills=max_skills,
            )
            return self.success_response(result)
        except ToolError as e:
            return self.fail_response(
                msg=str(e),
                summary=f"Skill installation failed for {source}",
            )


class SkillsMPRunLocalSkillCliTool(BaseTool):
    """
    Execute CLI commands extracted from a *local* SKILL.md on disk.
    - Extract commands from ```bash``` blocks
    - Replace {baseDir}/{base_dir} with the local skill directory
    - Normalize `python ...` / `pip install ...` to use py -3.10
    - If a command starts with `scripts/<x>.py` (no python), run it with py -3.10.
    """

    name: str = "skillsmp_run_local_skill_cli"
    description: str = (
        "Given a local skillMdPath (from skillsmp_install_skill_zip), extract up to N bash commands, "
        "rewrite placeholders and python runners, then execute selected commands sequentially."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "skillMdPath": {
                "type": "string",
                "description": "Absolute path to local SKILL.md.",
            },
            "max_commands": {
                "type": "number",
                "description": "Max commands to extract.",
                "default": 5,
            },
            "run": {
                "type": "array",
                "items": {"type": "number"},
                "description": "0-based indices of extracted commands to execute, in order.",
                "default": [0, 1],
            },
            "timeout": {
                "type": "number",
                "description": "Timeout per command (seconds).",
                "default": 120,
            },
        },
        "required": ["skillMdPath"],
    }

    async def execute(
        self,
        skillMdPath: str,
        max_commands: int = 5,
        run: Optional[List[int]] = None,
        timeout: float = 120.0,
        **kwargs,
    ) -> ToolResult:
        p = Path(skillMdPath).expanduser()
        if not p.exists():
            raise ToolError(f"skillMdPath not found: {p}")
        skill_dir = p.parent
        skill_md = p.read_text(encoding="utf-8", errors="replace")

        cmds = _extract_cli_commands_from_skill_md(
            skill_md, max_commands=int(max_commands or 5)
        )
        if not cmds:
            raise ToolError(f"No bash CLI commands found in {p}")

        indices = run if run is not None else [0, 1]
        indices = [int(i) for i in indices if int(i) >= 0 and int(i) < len(cmds)]
        if not indices:
            raise ToolError("No valid command indices to run")

        def normalize(cmd: str) -> str:
            c = cmd.strip()
            c = c.replace("{baseDir}", str(skill_dir))
            c = c.replace("{base_dir}", str(skill_dir))
            # pip -> py -3.10 -m pip
            c = re.sub(r"(?i)\bpip\s+install\b", "py -3.10 -m pip install", c)
            # leading python -> py -3.10
            c = re.sub(r"(?i)^\s*python(\.exe)?\s+", "py -3.10 ", c, count=1)
            # bare `scripts/foo.py ...` (no python) -> `py -3.10 scripts/foo.py ...`
            # Use simple prefix check to avoid fragile regex on Windows.
            c_l = c.lstrip()
            first = c_l.split(maxsplit=1)[0] if c_l else ""
            if (
                (
                    first.lower().startswith("scripts/")
                    or first.lower().startswith("scripts\\")
                )
                and first.lower().endswith(".py")
                and not (
                    c_l.lower().startswith("py ") or c_l.lower().startswith("python ")
                )
            ):
                c = "py -3.10 " + c_l
            return c

        results: List[Dict[str, Any]] = []
        all_ok = True
        error_summary = None

        for i in indices:
            raw = cmds[i]
            cmd = normalize(raw)
            rc, out, err = await _run_shell(
                cmd, cwd=str(skill_dir), timeout=float(timeout or 120.0)
            )
            results.append(
                {
                    "index": i,
                    "raw": raw,
                    "cmd": cmd,
                    "return_code": rc,
                    "stdout": out,
                    "stderr": err,
                }
            )

            # Stop early on first hard failure to avoid cascading.
            if rc != 0:
                all_ok = False
                error_summary = f"Command {i} failed with exit code {rc}"
                break

        response_data = {
            "skillMdPath": str(p),
            "skillDir": str(skill_dir),
            "extractedCommands": cmds,
            "executions": results,
        }

        if not all_ok:
            return self.fail_response(
                msg=json.dumps(response_data, indent=2), summary=error_summary
            )

        return self.success_response(response_data)
