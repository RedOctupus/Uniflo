import os

from fastapi import FastAPI

from openmanus.tools.mcp_ondemand import MCPSkillsMPOnDemandTool


app = FastAPI(title="OpenManus Backend (minimal)")


@app.get("/health")
async def health():
    return {
        "ok": True,
        "skillsmp_mcp_url": os.getenv("SKILLSMP_MCP_URL", ""),
    }


@app.get("/mcp/ping")
async def mcp_ping():
    tool = MCPSkillsMPOnDemandTool()
    try:
        res = await tool.call_raw(method="skillsmp.ping", params={})
        return {"ok": True, "result": res}
    finally:
        await tool.close()


@app.get("/skillsmp/search")
async def skillsmp_search(q: str):
    tool = MCPSkillsMPOnDemandTool()
    try:
        res = await tool.call_raw(method="skillsmp_search", params={"q": q})
        return {"ok": True, "result": res}
    finally:
        await tool.close()


@app.get("/skillsmp/ai-search")
async def skillsmp_ai_search(q: str):
    tool = MCPSkillsMPOnDemandTool()
    try:
        res = await tool.call_raw(method="skillsmp_ai_search", params={"q": q})
        return {"ok": True, "result": res}
    finally:
        await tool.close()

