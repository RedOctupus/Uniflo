from __future__ import annotations

import json
from typing import Optional

from modules.data_ingest.core.models import FetchContext
from modules.data_ingest.core.service import data_ingest_service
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
                "default": 60,
                "description": "Max seconds to wait for command completion.",
            },
        },
        "required": ["mode"],
    }

    async def execute(
        self,
        mode: str,
        note_url: Optional[str] = None,
        keywords: Optional[str] = None,
        save_data_option: str = "json",
        get_comment: bool = False,
        headless: bool = True,
        login_type: str = "qrcode",
        timeout: float = 60.0,
        **kwargs,
    ) -> ToolResult:
        query = keywords if mode == "search" else (note_url or "")

        adapter_config = {
            "mode": mode,
            "note_url": note_url,
            "keywords": keywords,
            "save_data_option": save_data_option,
            "get_comment": get_comment,
            "headless": headless,
            "login_type": login_type,
            "timeout": timeout,
        }

        context = FetchContext(
            adapter_name="mediacrawler",
            adapter_config=adapter_config,
            force_refresh=True,
            ttl_seconds=0,
        )

        try:
            result = await data_ingest_service.fetch(
                platform="xiaohongshu",
                category="content",
                query=query,
                context=context,
            )
        except Exception as e:
            return self.fail_response(f"MediaCrawler execution failed: {e}")

        if result.errors:
            return self.fail_response(result.errors[0])

        if not result.records:
            return self.fail_response(
                "MediaCrawler execution failed: no records returned"
            )

        # Reconstruct CLIResult from record extra to maintain backward compatibility
        record = result.records[0]
        extra = record.extra
        cli_output = extra.get("cli_output", "")
        cli_error = extra.get("cli_error", "")
        cli_exit_code = extra.get("cli_exit_code", 0)

        return CLIResult(
            output=cli_output,
            error=cli_error,
            system=f"exit_code={cli_exit_code}",
        )
