import http from "node:http";
import cors from "cors";
import { config as loadDotenv } from "dotenv";
import { resolve } from "node:path";

loadDotenv({ path: resolve(process.cwd(), ".env"), override: false });
loadDotenv({ path: resolve(process.cwd(), "..", ".env"), override: false });

const PORT = Number(process.env.PORT ?? 3000);
const API_BASE = (process.env.SKILLSMP_API_BASE ?? "https://skillsmp.com").replace(/\/+$/, "");
const API_KEY = process.env.SKILLSMP_API_KEY ?? "";
const AUTH_SCHEME = (process.env.SKILLSMP_AUTH_SCHEME ?? "Bearer").trim();
const USER_AGENT =
  process.env.SKILLSMP_USER_AGENT ??
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36";

const applyCors = cors({ origin: "*", methods: ["POST", "OPTIONS"], allowedHeaders: ["Content-Type"] });

function readJson(req) {
  return new Promise((resolve, reject) => {
    let body = "";
    req.on("data", (chunk) => (body += chunk));
    req.on("end", () => {
      try {
        resolve(body ? JSON.parse(body) : {});
      } catch (e) {
        reject(e);
      }
    });
  });
}

function json(res, status, data) {
  const payload = JSON.stringify(data);
  res.writeHead(status, {
    "Content-Type": "application/json",
    "Content-Length": Buffer.byteLength(payload),
  });
  res.end(payload);
}

async function apiGet(path, query = {}) {
  if (!API_KEY) {
    const err = new Error("Missing SKILLSMP_API_KEY");
    // @ts-ignore
    err.status = 401;
    throw err;
  }

  const url = new URL(`${API_BASE}${path}`);
  for (const [k, v] of Object.entries(query)) {
    if (v === undefined || v === null) continue;
    url.searchParams.set(k, String(v));
  }

  const candidates =
    AUTH_SCHEME.toLowerCase() === "auto"
      ? ["Bearer", "Token", "ApiKey", "X-API-Key", "x-api-key"]
      : [AUTH_SCHEME];

  let lastErr = null;
  for (const scheme of candidates) {
    let headers = { Accept: "application/json", "User-Agent": USER_AGENT };
    if (scheme.toLowerCase() === "x-api-key") {
      headers = { ...headers, "x-api-key": API_KEY };
    } else if (scheme === "X-API-Key") {
      headers = { ...headers, "X-API-Key": API_KEY };
    } else if (scheme === "ApiKey") {
      headers = { ...headers, Authorization: `ApiKey ${API_KEY}` };
    } else if (scheme === "Token") {
      headers = { ...headers, Authorization: `Token ${API_KEY}` };
    } else {
      headers = { ...headers, Authorization: `Bearer ${API_KEY}` };
    }

    let res;
    try {
      res = await fetch(url, { method: "GET", headers });
    } catch (e) {
      const err = new Error(`fetch failed: ${e?.cause?.code ?? e?.code ?? e?.message ?? e}`);
      // @ts-ignore
      err.status = 502;
      // @ts-ignore
      err.body = { url: url.toString() };
      throw err;
    }

    const text = await res.text();
    let data;
    try {
      data = text ? JSON.parse(text) : null;
    } catch {
      data = { raw: text };
    }

    if (res.ok) return data;

    // if auth format issue, try next candidate (when auto)
    const code = data?.error?.code;
    if (candidates.length > 1 && res.status === 401 && code === "INVALID_API_KEY") {
      lastErr = { status: res.status, body: data, attempted: scheme };
      continue;
    }

    const err = new Error(`SkillsMP API error: ${res.status}`);
    // @ts-ignore
    err.status = res.status;
    // @ts-ignore
    err.body = data;
    throw err;
  }

  const err = new Error(`SkillsMP API error: ${lastErr?.status ?? 401}`);
  // @ts-ignore
  err.status = lastErr?.status ?? 401;
  // @ts-ignore
  err.body = lastErr?.body ?? { error: { code: "INVALID_API_KEY", message: "Invalid API key format" } };
  throw err;

}

async function handleRpc(rpc) {
  const { id = null, method, params } = rpc ?? {};

  if (!method || typeof method !== "string") {
    return { jsonrpc: "2.0", id, error: { code: -32600, message: "Invalid Request" } };
  }

  if (method === "skillsmp.ping") {
    return {
      jsonrpc: "2.0",
      id,
      result: {
        ok: true,
        service: "skillsmp-mcp-wrapper",
        api_base: API_BASE,
        has_api_key: Boolean(API_KEY),
        auth_scheme: AUTH_SCHEME
      }
    };
  }

  // 官网 REST API：
  // - GET https://skillsmp.com/api/v1/skills/search?q=...
  // - GET https://skillsmp.com/api/v1/skills/ai-search?q=...
  //
  // MCP method 兼容：
  // - skillsmp_search / skillsmp.search / skillsmp.keyword_search
  if (
    method === "skillsmp_search" ||
    method === "skillsmp.search" ||
    method === "skillsmp.keyword_search"
  ) {
    const q = params?.q ?? params?.query ?? "";
    const data = await apiGet("/api/v1/skills/search", { q });
    return { jsonrpc: "2.0", id, result: data };
  }

  // MCP method 兼容：
  // - skillsmp_ai_search / skillsmp.ai_search
  if (method === "skillsmp_ai_search" || method === "skillsmp.ai_search") {
    const q = params?.q ?? params?.query ?? "";
    const data = await apiGet("/api/v1/skills/ai-search", { q });
    return { jsonrpc: "2.0", id, result: data };
  }

  return { jsonrpc: "2.0", id, error: { code: -32601, message: `Method not found: ${method}` } };
}

const server = http.createServer(async (req, res) => {
  applyCors(req, res, async () => {
    if (req.method === "OPTIONS") {
      res.writeHead(204);
      res.end();
      return;
    }

    if (req.method === "POST" && req.url === "/mcp") {
      try {
        const rpc = await readJson(req);
        const response = Array.isArray(rpc) ? await Promise.all(rpc.map(handleRpc)) : await handleRpc(rpc);
        json(res, 200, response);
      } catch (e) {
        json(res, 400, { error: String(e?.message ?? e), details: e?.body ?? null });
      }
      return;
    }

    json(res, 404, { error: "not found" });
  });
});

server.listen(PORT, "0.0.0.0", () => {
  // eslint-disable-next-line no-console
  console.log(`[skillsmp-mcp-wrapper] listening on :${PORT}`);
});

