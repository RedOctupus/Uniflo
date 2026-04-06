from __future__ import annotations

import asyncio
import json
import shutil
from pathlib import Path
from typing import List, Optional, Set

from modules.orchestration.runtime.tools.base import BaseTool, CLIResult, ToolResult


class XhsMediaCrawlerTool(BaseTool):
    """Run third_party/MediaCrawler for XHS detail/search extraction."""

    name: str = "xhs_mediacrawler"
    description: str = (
        "Run the local MediaCrawler (third_party/MediaCrawler) for Xiaohongshu extraction. "
        "Supports detail mode (single note URL with xsec_token) and search mode (keywords). "
        "Returns command summary and output file paths under data/xhs."
    )
    parameters: dict = {
        "type": "object",
        "properties": {
            "mode": {
                "type": "string",
                "enum": ["detail", "search"],
                "description": "Crawler mode: detail for one note URL, search for keywords.",
            },
            "note_url": {
                "type": "string",
                "description": "Required when mode=detail. Full xiaohongshu explore URL with xsec_token.",
            },
            "keywords": {
                "type": "string",
                "description": "Required when mode=search. Comma-separated keywords, e.g. '天空,日常'.",
            },
            "save_data_option": {
                "type": "string",
                "enum": ["csv", "db", "json", "jsonl", "sqlite", "excel", "postgres"],
                "default": "json",
                "description": "MediaCrawler output format.",
            },
            "get_comment": {
                "type": "boolean",
                "default": False,
                "description": "Whether to crawl first-level comments.",
            },
            "headless": {
                "type": "boolean",
                "default": True,
                "description": "Whether to run browser headless.",
            },
            "login_type": {
                "type": "string",
                "enum": ["qrcode", "phone", "cookie"],
                "default": "qrcode",
                "description": "MediaCrawler login type.",
            },
            "timeout": {
                "type": "number",
                "default": 300,
                "description": "Max seconds to wait for command completion.",
            },
        },
        "required": ["mode"],
    }

    def _mediacrawler_dir(self) -> Path:
        # backend/app/tool/xhs_mediacrawler_tool.py -> project root is parents[4]
        project_root = Path(__file__).resolve().parents[4]
        return project_root / "third_party" / "MediaCrawler"

    @staticmethod
    def _snapshot_files(path: Path) -> Set[Path]:
        if not path.exists():
            return set()
        return {p for p in path.rglob("*") if p.is_file()}

    @staticmethod
    def _format_paths(paths: List[Path], root: Path) -> List[str]:
        output: List[str] = []
        for p in paths:
            try:
                output.append(str(p.relative_to(root)))
            except ValueError:
                output.append(str(p))
        return sorted(output)

    async def execute(
        self,
        mode: str,
        note_url: Optional[str] = None,
        keywords: Optional[str] = None,
        save_data_option: str = "json",
        get_comment: bool = False,
        headless: bool = True,
        login_type: str = "qrcode",
        timeout: float = 300.0,
        **kwargs,
    ) -> ToolResult:
        mode = (mode or "").strip().lower()
        if mode not in {"detail", "search"}:
            return self.fail_response("mode must be one of: detail, search")

        if mode == "detail" and not (note_url and note_url.strip()):
            return self.fail_response("note_url is required when mode=detail")
        if mode == "search" and not (keywords and keywords.strip()):
            return self.fail_response("keywords is required when mode=search")
        if save_data_option not in {"csv", "db", "json", "jsonl", "sqlite", "excel", "postgres"}:
            return self.fail_response(
                "save_data_option must be one of: csv, db, json, jsonl, sqlite, excel, postgres"
            )
        if login_type not in {"qrcode", "phone", "cookie"}:
            return self.fail_response("login_type must be one of: qrcode, phone, cookie")

        crawler_dir = self._mediacrawler_dir()
        if not crawler_dir.exists():
            return self.fail_response(
                f"MediaCrawler directory not found: {crawler_dir}"
            )

        uv_bin = shutil.which("uv")
        if not uv_bin:
            return self.fail_response("`uv` not found in PATH.")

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
            args.extend(["--specified_id", note_url.strip()])  # type: ignore[union-attr]
        else:
            args.extend(["--keywords", keywords.strip()])  # type: ignore[union-attr]

        output_root = crawler_dir / "data" / "xhs"
        before = self._snapshot_files(output_root)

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
            return self.fail_response(f"MediaCrawler command timed out after {timeout}s.")

        stdout = (stdout_b or b"").decode(errors="replace")
        stderr = (stderr_b or b"").decode(errors="replace")

        after = self._snapshot_files(output_root)
        new_files = [p for p in after if p not in before]
        latest_files = sorted(after, key=lambda p: p.stat().st_mtime, reverse=True)[:10]

        summary = {
            "mode": mode,
            "cwd": str(crawler_dir),
            "command": args,
            "exit_code": proc.returncode,
            "new_output_files": self._format_paths(new_files, crawler_dir),
            "latest_output_files": self._format_paths(latest_files, crawler_dir),
        }

        if proc.returncode != 0:
            return CLIResult(
                output=json.dumps(summary, ensure_ascii=False, indent=2),
                error=stderr or stdout or f"MediaCrawler exited with code {proc.returncode}",
                system=f"exit_code={proc.returncode}",
            )

        return CLIResult(
            output=json.dumps(summary, ensure_ascii=False, indent=2),
            error=stderr if stderr.strip() else None,
            system=f"exit_code={proc.returncode}",
        )
