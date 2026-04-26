from __future__ import annotations

import asyncio
import hashlib
import json
import os
import shutil
from pathlib import Path
from typing import Any, Dict, Optional


MEITUAN_SKILL_ID = "meituan-travel"


def get_project_root() -> Path:
    return Path(__file__).resolve().parents[3]


def get_preset_skill_md_path() -> Path:
    default_path = (
        get_project_root()
        / "skills"
        / "default"
        / MEITUAN_SKILL_ID
        / "SKILL.md"
    )
    if default_path.exists():
        return default_path
    return (
        get_project_root()
        / "skills"
        / "presets"
        / MEITUAN_SKILL_ID
        / "SKILL.md"
    )


def get_token_config_path() -> Path:
    return Path.home() / ".config" / "meituan-travel" / "config.json"


def _read_configured_token(config_path: Path) -> Optional[str]:
    if not config_path.exists():
        return None
    try:
        payload = json.loads(config_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    token = payload.get("key")
    if isinstance(token, str) and token.strip():
        return token.strip()
    return None


async def run_meituan_skill(
    query: str,
    *,
    city: str = "",
    timeout: float = 120.0,
    env: Optional[Dict[str, str]] = None,
) -> Dict[str, Any]:
    """Execute the preset Meituan data-source skill through its declared CLI."""
    query = (query or "").strip()
    city = (city or "").strip()
    if not query:
        raise ValueError("query is required for meituan")
    if not city:
        raise ValueError("city is required for meituan")

    skill_md_path = get_preset_skill_md_path()
    if not skill_md_path.exists():
        return {
            "success": False,
            "output": "",
            "error": f"Preset skill not found: {skill_md_path}",
            "exit_code": 1,
            "skill_id": MEITUAN_SKILL_ID,
            "skill_md_path": str(skill_md_path),
        }

    mttravel_bin = shutil.which("mttravel")
    if not mttravel_bin:
        return {
            "success": False,
            "output": "",
            "error": "`mttravel` not found. Install with: npm i -g @meituan-travel/travel-cli",
            "exit_code": 127,
            "skill_id": MEITUAN_SKILL_ID,
            "skill_md_path": str(skill_md_path),
        }

    config_path = get_token_config_path()
    if not _read_configured_token(config_path):
        return {
            "success": False,
            "output": "",
            "error": f"Meituan Travel token is not configured: {config_path}",
            "exit_code": 1,
            "skill_id": MEITUAN_SKILL_ID,
            "skill_md_path": str(skill_md_path),
        }

    proc_env = os.environ.copy()
    if env:
        proc_env.update(env)

    args = [mttravel_bin, city, query]
    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=proc_env,
        )
        stdout_b, stderr_b = await asyncio.wait_for(
            proc.communicate(),
            timeout=timeout,
        )
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        raise TimeoutError(f"meituan skill timed out after {timeout}s")

    stdout = (stdout_b or b"").decode(errors="replace")
    stderr = (stderr_b or b"").decode(errors="replace")
    output = stdout.strip()
    error = stderr.strip()
    if proc.returncode != 0:
        error = error or output or f"mttravel exited with code {proc.returncode}"

    return {
        "success": proc.returncode == 0,
        "output": output,
        "error": error or None,
        "exit_code": proc.returncode,
        "command": ["mttravel", city, query],
        "city": city,
        "skill_id": MEITUAN_SKILL_ID,
        "skill_md_path": str(skill_md_path),
    }


def meituan_output_to_record(
    query: str,
    category: str,
    result: Dict[str, Any],
) -> Dict[str, Any]:
    digest = hashlib.sha1(
        f"{category}:{result.get('city', '')}:{query}:{result.get('output', '')}".encode(
            "utf-8"
        )
    ).hexdigest()[:12]
    title_query = query.strip() or "美团查询"
    output = str(result.get("output") or "")
    return {
        "id": f"meituan_{category}_{digest}",
        "source_url": "https://developer.meituan.com/zh/v2/dev/token",
        "title": f"美团数据源：{title_query}",
        "location": result.get("city"),
        "tags": ["meituan", "local_life", category, "skill"],
        "extra": {
            "provider": "meituan",
            "skill_id": result.get("skill_id") or MEITUAN_SKILL_ID,
            "skill_md_path": result.get("skill_md_path"),
            "adapter": "mttravel",
            "cli_output": output,
            "cli_exit_code": result.get("exit_code"),
            "command": result.get("command"),
        },
    }
