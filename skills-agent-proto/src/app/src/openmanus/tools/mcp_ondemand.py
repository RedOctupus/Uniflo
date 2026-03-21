import os
from typing import Any, Dict, Optional

import aiohttp

from openmanus.tools.base import BaseTool


class MCPSkillsMPOnDemandTool(BaseTool):
    name = "mcp_skillsmp_ondemand"
    description = "通过 MCP 从 SkillsMP 按需调用单个 Skill（最小实现）"

    def __init__(self, mcp_url: Optional[str] = None):
        self.mcp_url = mcp_url or os.getenv("SKILLSMP_MCP_URL", "http://localhost:8080/mcp")
        self.session = aiohttp.ClientSession()

    async def call_raw(self, method: str, params: Dict[str, Any], *, request_id: int = 1) -> Any:
        payload = {"jsonrpc": "2.0", "method": method, "params": params, "id": request_id}
        async with self.session.post(
            self.mcp_url,
            json=payload,
            headers={"Content-Type": "application/json"},
        ) as resp:
            data = await resp.json(content_type=None)
            return data.get("result", data)

    async def call_skill(self, skill_name: str, **params: Any) -> Any:
        return await self.call_raw(method=f"skillsmp.{skill_name}", params=params)

    async def close(self) -> None:
        await self.session.close()

