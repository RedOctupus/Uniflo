import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .mcp_skillsmp import DEFAULT_SKILLSMP_MCP_URL, MCPSkillsMPOnDemandTool


def _effective_mcp_url() -> str:
    return os.getenv("SKILLSMP_MCP_URL", "") or DEFAULT_SKILLSMP_MCP_URL


@asynccontextmanager
async def _mcp_tool():
    tool = MCPSkillsMPOnDemandTool()
    try:
        yield tool
    finally:
        await tool.close()


app = FastAPI(title="OpenManus Backend (minimal)")


@app.get("/health")
async def health():
    return {
        "ok": True,
        "skillsmp_mcp_url": _effective_mcp_url(),
    }


@app.get("/mcp/ping")
async def mcp_ping():
    async with _mcp_tool() as tool:
        res = await tool.call_raw(method="skillsmp.ping", params={})
    return {"ok": True, "result": res}


@app.get("/skillsmp/search")
async def skillsmp_search(q: str):
    async with _mcp_tool() as tool:
        res = await tool.call_raw(method="skillsmp_search", params={"q": q})
    return {"ok": True, "result": res}


@app.get("/skillsmp/ai-search")
async def skillsmp_ai_search(q: str):
    async with _mcp_tool() as tool:
        res = await tool.call_raw(method="skillsmp_ai_search", params={"q": q})
    return {"ok": True, "result": res}
