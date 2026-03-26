import React from "react";

type Json = unknown;

function getApiBase() {
  return (import.meta.env.VITE_API_URL as string | undefined) ?? "http://localhost:8000";
}

async function fetchJson(path: string): Promise<Json> {
  const res = await fetch(`${getApiBase()}${path}`);
  return await res.json();
}

export function App() {
  const [health, setHealth] = React.useState<Json>(null);
  const [mcp, setMcp] = React.useState<Json>(null);
  const [error, setError] = React.useState<string | null>(null);

  async function runHealth() {
    setError(null);
    try {
      setHealth(await fetchJson("/health"));
    } catch (e) {
      setError(String(e));
    }
  }

  async function runMcpPing() {
    setError(null);
    try {
      setMcp(await fetchJson("/mcp/ping"));
    } catch (e) {
      setError(String(e));
    }
  }

  return (
    <div className="page">
      <div className="card">
        <div className="title">OpenManus + SkillsMP MCP（最小联调）</div>
        <div className="sub">
          前端通过 <code>apps/api</code> 对应的服务访问后端；后端可选对接 <code>integrations/skillsmp-mcp</code> 提供的 MCP 包装器。
        </div>

        <div className="row">
          <button onClick={runHealth}>请求 /health</button>
          <button onClick={runMcpPing}>请求 /mcp/ping</button>
        </div>

        {error ? (
          <pre className="pre error">{error}</pre>
        ) : (
          <>
            <div className="section">
              <div className="label">/health</div>
              <pre className="pre">{JSON.stringify(health, null, 2)}</pre>
            </div>
            <div className="section">
              <div className="label">/mcp/ping</div>
              <pre className="pre">{JSON.stringify(mcp, null, 2)}</pre>
            </div>
          </>
        )}
      </div>
    </div>
  );
}
