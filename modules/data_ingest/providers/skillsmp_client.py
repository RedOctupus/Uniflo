import json
import os
import re
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from shared.utils.exceptions import ToolError
from shared.utils.logger import logger

_DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/120.0.0.0 Safari/537.36"
)


def _find_and_load_env_from_parents(start: Path, max_levels: int = 6) -> None:
    """
    Load .env from ancestor directories into os.environ (only if keys are missing).

    This is needed because OpenManus is cloned into a subfolder, while your
    SkillsMP keys live in the parent project folder.
    """

    for i in range(max_levels):
        candidate = start.parents[i] / ".env"
        if not candidate.exists():
            continue
        try:
            for line in candidate.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip()
                if k and os.getenv(k) is None:
                    os.environ[k] = v
        except Exception as e:
            logger.debug(f"Failed to load env file {candidate}: {e}")


def _ensure_skillsmp_env_loaded() -> None:
    here = Path(__file__).resolve()
    _find_and_load_env_from_parents(here, max_levels=8)


def skillsmp_request_json(url: str) -> Dict[str, Any]:
    _ensure_skillsmp_env_loaded()

    api_key = os.getenv("SKILLSMP_API_KEY", "")
    if not api_key:
        raise ToolError("Missing SKILLSMP_API_KEY in environment or ancestor .env")
    api_base = os.getenv("SKILLSMP_API_BASE", "https://skillsmp.com").rstrip("/")
    request_url = url
    if url.startswith("/"):
        request_url = f"{api_base}{url}"

    auth_scheme = (os.getenv("SKILLSMP_AUTH_SCHEME", "auto") or "auto").strip()
    candidates = (
        ["Bearer", "Token", "ApiKey", "X-API-Key", "x-api-key"]
        if auth_scheme.lower() == "auto"
        else [auth_scheme]
    )

    last_err: Optional[str] = None
    for scheme in candidates:
        headers: Dict[str, str] = {
            "Accept": "application/json",
            "User-Agent": _DEFAULT_USER_AGENT,
        }
        if scheme.lower() == "x-api-key":
            headers["x-api-key"] = api_key
        elif scheme == "X-API-Key":
            headers["X-API-Key"] = api_key
        elif scheme == "ApiKey":
            headers["Authorization"] = f"ApiKey {api_key}"
        elif scheme == "Token":
            headers["Authorization"] = f"Token {api_key}"
        else:
            headers["Authorization"] = f"Bearer {api_key}"

        req = Request(request_url, headers=headers)
        try:
            with urlopen(req, timeout=60) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except HTTPError as e:
            try:
                body = e.read().decode("utf-8")
            except Exception:
                body = ""
            last_err = f"scheme={scheme} status={e.code} body_prefix={body[:140]}"

            # For invalid keys, retry next scheme; otherwise fail fast.
            try:
                j = json.loads(body) if body else {}
                code = j.get("error", {}).get("code")
            except Exception:
                code = None
            if len(candidates) > 1 and e.code == 401 and code == "INVALID_API_KEY":
                continue
            break

    raise ToolError(f"SkillsMP request failed: {last_err or 'unknown error'}")


def parse_github_tree_url(github_url: str) -> Tuple[str, str, str, str]:
    """
    Parse:
      https://github.com/{owner}/{repo}/tree/{branch}/{path...}
    into:
      (owner, repo, branch, path)
    """

    # Note: use github\.com (single escaped dot). github\\.com would match a literal backslash.
    m = re.match(
        r"^https?://github\.com/([^/]+)/([^/]+)/tree/([^/]+)/(.+)$",
        github_url.strip(),
    )
    if not m:
        raise ToolError(f"Unsupported githubUrl format: {github_url}")
    owner, repo, branch, path = m.group(1), m.group(2), m.group(3), m.group(4)
    return owner, repo, branch, path


def fetch_github_raw_text(raw_url: str) -> str:
    _ensure_skillsmp_env_loaded()
    headers: Dict[str, str] = {
        "Accept": "text/plain",
        "User-Agent": _DEFAULT_USER_AGENT,
    }
    req = Request(raw_url, headers=headers)
    try:
        with urlopen(req, timeout=60) as resp:
            return resp.read().decode("utf-8", errors="replace")
    except HTTPError as e:
        raise ToolError(
            f"Failed to fetch raw github content {raw_url}: status={e.code}"
        )


def load_skill_md_from_github(github_url: str) -> str:
    owner, repo, branch, path = parse_github_tree_url(github_url)
    raw_base = f"https://raw.githubusercontent.com/{owner}/{repo}/{branch}/{path}"
    for fn in ("SKILL.md", "skill.md"):
        url = f"{raw_base}/{fn}"
        try:
            return fetch_github_raw_text(url)
        except ToolError:
            continue
    raise ToolError(f"Could not fetch SKILL.md from githubUrl={github_url}")


async def install_skill_zip(
    source: str,
    cache_dir: str = "",
    timeout: float = 300.0,
    max_skills: int = 30,
) -> Dict[str, Any]:
    """
    Install a skill package using pnpm dlx skills add.
    Returns a dict with 'skills' list.
    """
    import asyncio

    src = (source or "").strip()
    if not src:
        raise ToolError("source is required")

    cache_base = (
        Path(cache_dir).expanduser()
        if cache_dir
        else (Path.cwd() / ".skillsmp_zip_cache")
    )
    cache_base.mkdir(parents=True, exist_ok=True)

    install_cmd = f'pnpm dlx skills add "{src}" --all --copy -y'
    
    proc = await asyncio.create_subprocess_shell(
        install_cmd,
        cwd=str(cache_base),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    out = (stdout_b or b"").decode(errors="replace")
    err = (stderr_b or b"").decode(errors="replace")
    rc = proc.returncode

    if rc != 0:
        raise ToolError(f"skills add failed rc={rc}: {err or out}")

    agents_dir = cache_base / ".agents" / "skills"
    results = []
    if agents_dir.exists():
        for skill_md in agents_dir.glob("*/SKILL.md"):
            results.append(
                {
                    "name": skill_md.parent.name,
                    "skillDir": str(skill_md.parent),
                    "skillMdPath": str(skill_md),
                }
            )
            if len(results) >= max(1, int(max_skills or 30)):
                break

    return {
        "source": src,
        "cacheDir": str(cache_base),
        "agentsSkillsDir": str(agents_dir),
        "skills": results,
        "stdout": out,
        "stderr": err,
    }
