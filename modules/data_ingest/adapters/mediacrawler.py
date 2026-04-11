import asyncio
import json
import os
import shutil
from pathlib import Path
from typing import Any, Dict, List, Optional, Set


def get_mediacrawler_dir() -> Path:
    # project root is parents[3] from modules/data_ingest/adapters/mediacrawler.py
    project_root = Path(__file__).resolve().parents[3]
    return project_root / "third_party" / "MediaCrawler"


def snapshot_files(path: Path) -> Set[Path]:
    if not path.exists():
        return set()
    return {p for p in path.rglob("*") if p.is_file()}


def format_paths(paths: List[Path], root: Path) -> List[str]:
    output: List[str] = []
    for p in paths:
        try:
            output.append(str(p.relative_to(root)))
        except ValueError:
            output.append(str(p))
    return sorted(output)


async def precheck_mediacrawler(crawler_dir: Path) -> tuple[bool, str]:
    if not crawler_dir.exists():
        return False, f"MediaCrawler directory not found: {crawler_dir}"

    uv_bin = shutil.which("uv")
    if not uv_bin:
        return False, "`uv` not found in PATH. Please install uv."

    proxy_env = (
        os.environ.get("all_proxy", "")
        or os.environ.get("https_proxy", "")
        or os.environ.get("http_proxy", "")
        or os.environ.get("ALL_PROXY", "")
        or os.environ.get("HTTPS_PROXY", "")
        or os.environ.get("HTTP_PROXY", "")
    )
    if "socks" in proxy_env.lower():
        proc = await asyncio.create_subprocess_exec(
            uv_bin,
            "run",
            "python",
            "-c",
            "import socksio",
            cwd=str(crawler_dir),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            await asyncio.wait_for(proc.communicate(), timeout=5.0)
            if proc.returncode != 0:
                return (
                    False,
                    "SOCKS proxy detected but 'socksio' is missing in MediaCrawler env. Please install it.",
                )
        except asyncio.TimeoutError:
            try:
                proc.kill()
            except Exception:
                pass
            return False, "Timeout checking 'socksio' dependency."

    return True, ""


async def run_mediacrawler(
    mode: str,
    note_url: Optional[str] = None,
    keywords: Optional[str] = None,
    save_data_option: str = "json",
    get_comment: bool = False,
    headless: bool = True,
    login_type: str = "qrcode",
    timeout: float = 60.0,
) -> Dict[str, Any]:
    """
    Run the MediaCrawler and return the result dictionary.
    Returns:
        A dictionary with:
        - success (bool): True if exit_code == 0
        - output (str): JSON summary
        - error (Optional[str]): Error message if any
        - exit_code (int): The process exit code
    """
    mode = (mode or "").strip().lower()
    if mode not in {"detail", "search"}:
        raise ValueError("mode must be one of: detail, search")

    if mode == "detail" and not (note_url and note_url.strip()):
        raise ValueError("note_url is required when mode=detail")
    if mode == "search" and not (keywords and keywords.strip()):
        raise ValueError("keywords is required when mode=search")
    if save_data_option not in {
        "csv",
        "db",
        "json",
        "jsonl",
        "sqlite",
        "excel",
        "postgres",
    }:
        raise ValueError(
            "save_data_option must be one of: csv, db, json, jsonl, sqlite, excel, postgres"
        )
    if login_type not in {"qrcode", "phone", "cookie"}:
        raise ValueError("login_type must be one of: qrcode, phone, cookie")

    crawler_dir = get_mediacrawler_dir()
    ok, msg = await precheck_mediacrawler(crawler_dir)
    if not ok:
        return {
            "success": False,
            "output": "{}",
            "error": msg,
            "exit_code": 1,
        }

    uv_bin = shutil.which("uv")
    if not uv_bin:
        # Fallback just in case, though precheck handles it
        return {
            "success": False,
            "output": "{}",
            "error": "`uv` not found in PATH.",
            "exit_code": 1,
        }

    args: List[str] = [
        uv_bin,
        "run",
        "python",
        "main.py",
        "--platform",
        "xhs",
        "--lt",
        login_type,
        "--type",
        mode,
        "--save_data_option",
        save_data_option,
        "--headless",
        "true" if headless else "false",
        "--get_comment",
        "true" if get_comment else "false",
    ]

    if mode == "detail":
        args.extend(["--specified_id", note_url.strip()])
    else:
        args.extend(["--keywords", keywords.strip()])

    output_root = crawler_dir / "data" / "xhs"
    before = snapshot_files(output_root)

    try:
        proc = await asyncio.create_subprocess_exec(
            *args,
            cwd=str(crawler_dir),
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout_b, stderr_b = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        raise TimeoutError(f"MediaCrawler command timed out after {timeout}s.")

    stdout = (stdout_b or b"").decode(errors="replace")
    stderr = (stderr_b or b"").decode(errors="replace")

    after = snapshot_files(output_root)
    new_files = [p for p in after if p not in before]
    latest_files = sorted(after, key=lambda p: p.stat().st_mtime, reverse=True)[:10]

    summary = {
        "mode": mode,
        "cwd": str(crawler_dir),
        "command": args,
        "exit_code": proc.returncode,
        "new_output_files": format_paths(new_files, crawler_dir),
        "latest_output_files": format_paths(latest_files, crawler_dir),
    }

    if proc.returncode != 0:
        return {
            "success": False,
            "output": json.dumps(summary, ensure_ascii=False, indent=2),
            "error": stderr
            or stdout
            or f"MediaCrawler exited with code {proc.returncode}",
            "exit_code": proc.returncode,
        }

    return {
        "success": True,
        "output": json.dumps(summary, ensure_ascii=False, indent=2),
        "error": stderr if stderr.strip() else None,
        "exit_code": proc.returncode,
    }
