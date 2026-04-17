import os
from typing import Any, Dict, Optional

import aiohttp

# 与 skillsmp-mcp/server.js 默认 PORT=3000、路径 POST /mcp 对齐
DEFAULT_SKILLSMP_MCP_URL = "http://localhost:3000/mcp"


class MCPSkillsMPOnDemandTool:
    """通过 HTTP JSON-RPC 调用本地 skillsmp-mcp 包装器（与主仓 openmanus 包解耦）。"""

    name = "mcp_skillsmp_ondemand"
    description = "通过 MCP 从 SkillsMP 按需调用单个 Skill（最小实现）"

    def __init__(self, mcp_url: Optional[str] = None):
        self.mcp_url = mcp_url or os.getenv("SKILLSMP_MCP_URL", DEFAULT_SKILLSMP_MCP_URL)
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
