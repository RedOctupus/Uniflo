import { useCallback, useEffect, useMemo, useState } from "react";
import {
  fetchMCPServers,
  fetchMCPServer,
  createMCPServer,
  updateMCPServer,
  deleteMCPServer,
  testMCPServer,
} from "@/lib/api";
import type { MCPServerSummary, MCPServerPayload, MCPTransportType } from "@/types/mcp";

type ModalMode =
  | { mode: "closed" }
  | { mode: "create"; type: MCPTransportType }
  | { mode: "edit"; name: string; type: MCPTransportType };

export function MCPManage({ toast }: { toast: (m: string, t?: "ok" | "err" | "info") => void }) {
  const [servers, setServers] = useState<MCPServerSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [busyName, setBusyName] = useState<string | null>(null);
  const [testingName, setTestingName] = useState<string | null>(null);
  const [modal, setModal] = useState<ModalMode>({ mode: "closed" });
  const [saving, setSaving] = useState(false);

  const [formName, setFormName] = useState("");
  const [formCommand, setFormCommand] = useState("");
  const [formArgs, setFormArgs] = useState("");
  const [formEnv, setFormEnv] = useState("");
  const [formUrl, setFormUrl] = useState("");
  const [formHeaders, setFormHeaders] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const res = await fetchMCPServers();
      if (res.ok) {
        setServers(res.data.servers || []);
      } else {
        toast("加载 MCP 服务器列表失败", "err");
      }
    } catch {
      toast("加载 MCP 服务器列表失败", "err");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void load();
  }, [load]);

  const openCreate = (type: MCPTransportType) => {
    setFormName("");
    setFormCommand("");
    setFormArgs("");
    setFormEnv("");
    setFormUrl("");
    setFormHeaders("");
    setModal({ mode: "create", type });
  };

  const openEdit = (server: MCPServerSummary) => {
    setBusyName(server.name);
    void (async () => {
      try {
        const res = await fetchMCPServer(server.name);
        if (res.ok && res.data) {
          const cfg = res.data;
          setFormName(server.name);
          if (cfg.type === "stdio") {
            setFormCommand(cfg.command || "");
            setFormArgs((cfg.args || []).join(" "));
            setFormEnv(
              cfg.env_keys
                ? cfg.env_keys.map((k) => `${k}=`).join("\n")
                : ""
            );
            setFormUrl("");
            setFormHeaders("");
            setModal({ mode: "edit", name: server.name, type: "stdio" });
          } else {
            setFormCommand("");
            setFormArgs("");
            setFormEnv("");
            setFormUrl(cfg.url || "");
            setFormHeaders(
              cfg.headers_keys
                ? cfg.headers_keys.map((k) => `${k}: `).join("\n")
                : ""
            );
            setModal({ mode: "edit", name: server.name, type: cfg.type });
          }
        } else {
          toast("无法加载服务器配置", "err");
        }
      } catch {
        toast("加载服务器详情失败", "err");
      } finally {
        setBusyName(null);
      }
    })();
  };

  const submit = async () => {
    if (!formName.trim()) {
      toast("名称不能为空", "err");
      return;
    }
    setSaving(true);
    try {
      let payload: MCPServerPayload;
      if (modal.mode === "create") {
        const t = modal.type;
        if (t === "stdio") {
          payload = {
            name: formName.trim(),
            type: "stdio",
            command: formCommand.trim() || undefined,
            args: formArgs.trim() ? formArgs.trim().split(/\s+/) : undefined,
            env: parseEnv(formEnv),
          };
        } else {
          payload = {
            name: formName.trim(),
            type: t,
            url: formUrl.trim() || undefined,
            headers: parseHeaders(formHeaders),
          };
        }
        const res = await createMCPServer(payload);
        if (res.ok) {
          toast("创建成功", "ok");
          setModal({ mode: "closed" });
          void load();
        } else {
          toast(res.message || "创建失败", "err");
        }
      } else if (modal.mode === "edit") {
        const t = modal.type;
        if (t === "stdio") {
          payload = {
            type: "stdio",
            command: formCommand.trim() || undefined,
            args: formArgs.trim() ? formArgs.trim().split(/\s+/) : undefined,
            env: parseEnv(formEnv),
          };
        } else {
          payload = {
            type: t,
            url: formUrl.trim() || undefined,
            headers: parseHeaders(formHeaders),
          };
        }
        const res = await updateMCPServer(modal.name, payload);
        if (res.ok) {
          toast("保存成功", "ok");
          setModal({ mode: "closed" });
          void load();
        } else {
          toast(res.message || "保存失败", "err");
        }
      }
    } finally {
      setSaving(false);
    }
  };

  const onDelete = async (name: string) => {
    if (!window.confirm(`确定删除 MCP 服务器「${name}」？`)) return;
    setBusyName(name);
    try {
      const res = await deleteMCPServer(name);
      if (res.ok) {
        toast("删除成功", "ok");
        void load();
      } else {
        toast(res.message || "删除失败", "err");
      }
    } finally {
      setBusyName(null);
    }
  };

  const onTest = async (name: string) => {
    setTestingName(name);
    try {
      const res = await testMCPServer(name);
      if (res.ok) {
        if (res.data?.connected) {
          toast(`连接测试成功${res.data.tools_count ? `，发现 ${res.data.tools_count} 个工具` : ""}`, "ok");
        } else {
          toast(`连接测试失败: ${res.data?.error || res.message || "未知错误"}`, "err");
        }
      } else {
        toast(res.message || "测试失败", "err");
      }
    } finally {
      setTestingName(null);
    }
  };

  const currentType = useMemo(() => {
    if (modal.mode === "create") return modal.type;
    if (modal.mode === "edit") return modal.type;
    return "stdio" as MCPTransportType;
  }, [modal]);

  return (
    <div className="mx-auto flex h-full min-h-0 max-w-5xl flex-col gap-4 p-4 md:p-6">
      <header className="shrink-0 space-y-1">
        <h1 className="text-xl font-semibold text-ink dark:text-white">MCP 服务器管理</h1>
        <p className="text-sm text-ink-muted">管理 Model Context Protocol (MCP) 服务器配置，支持 stdio、SSE 和 streamableHttp 传输方式。</p>
      </header>

      <div className="flex shrink-0 flex-wrap gap-2">
        <button
          type="button"
          onClick={() => openCreate("stdio")}
          className="rounded-xl border border-brand bg-brand/10 px-3 py-1.5 text-sm font-medium text-brand hover:bg-brand/20 dark:text-white"
        >
          + Stdio 服务器
        </button>
        <button
          type="button"
          onClick={() => openCreate("sse")}
          className="rounded-xl border border-brand bg-brand/10 px-3 py-1.5 text-sm font-medium text-brand hover:bg-brand/20 dark:text-white"
        >
          + SSE 服务器
        </button>
        <button
          type="button"
          onClick={() => openCreate("streamableHttp")}
          className="rounded-xl border border-brand bg-brand/10 px-3 py-1.5 text-sm font-medium text-brand hover:bg-brand/20 dark:text-white"
        >
          + HTTP 服务器
        </button>
      </div>

      <div className="min-h-0 flex-1 overflow-auto rounded-2xl border border-surface-border bg-white dark:bg-ink">
        {loading ? (
          <div className="p-8 text-center text-sm text-ink-muted">加载中…</div>
        ) : servers.length === 0 ? (
          <div className="p-8 text-center text-sm text-ink-muted">暂无 MCP 服务器配置</div>
        ) : (
          <ul className="divide-y divide-surface-border">
            {servers.map((s) => {
              const busy = busyName === s.name;
              const testing = testingName === s.name;
              return (
                <li key={s.name} className="flex flex-col gap-3 p-4 md:flex-row md:items-center md:justify-between">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink dark:text-white">{s.name}</span>
                      <span className="rounded-md bg-surface-muted px-2 py-0.5 text-xs text-ink-muted uppercase">
                        {s.type}
                      </span>
                      {s.enabled === false && (
                        <span className="rounded-md bg-gray-200 px-2 py-0.5 text-xs text-gray-600 dark:bg-gray-700 dark:text-gray-300">
                          已禁用
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-ink-muted">
                      {s.type === "stdio" ? (
                        <span>
                          命令: {s.command_preview || "-"}
                          {s.args_count ? ` (+${s.args_count} 个参数)` : ""}
                        </span>
                      ) : (
                        <span>URL: {s.url_host || "-"}</span>
                      )}
                    </div>
                    {s.enabled_tools.length > 0 && (
                      <div className="text-xs text-ink-muted">
                        可用工具: {s.enabled_tools.join(", ")}
                      </div>
                    )}
                  </div>
                  <div className="flex shrink-0 flex-wrap gap-2">
                    <button
                      type="button"
                      disabled={busy || testing}
                      onClick={() => void onTest(s.name)}
                      className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-ink hover:border-brand/40 disabled:opacity-50 dark:text-white"
                    >
                      {testing ? "测试中…" : "测试连接"}
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => openEdit(s)}
                      className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-ink hover:border-brand/40 disabled:opacity-50 dark:text-white"
                    >
                      编辑
                    </button>
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => void onDelete(s.name)}
                      className="rounded-lg border border-surface-border px-3 py-1.5 text-sm font-medium text-red-700 hover:border-red-500/40 disabled:opacity-50 dark:text-red-300"
                    >
                      删除
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </div>

      {modal.mode !== "closed" && (
        <div className="fixed inset-0 z-50 flex items-end justify-center bg-black/40 p-4 sm:items-center">
          <div className="max-h-[90vh] w-full max-w-lg overflow-y-auto rounded-2xl border border-surface-border bg-white p-5 shadow-xl dark:bg-ink">
            <h3 className="text-lg font-semibold text-ink dark:text-white">
              {modal.mode === "create"
                ? `新建 ${currentType.toUpperCase()} 服务器`
                : "编辑服务器"}
            </h3>
            <div className="mt-4 space-y-3">
              <label className="block text-sm">
                <span className="text-ink-muted">名称 *</span>
                <input
                  value={formName}
                  onChange={(e) => setFormName(e.target.value)}
                  disabled={modal.mode === "edit"}
                  placeholder="唯一标识符，如 my-mcp-server"
                  className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink disabled:bg-gray-100 dark:bg-night-soft dark:text-onDark dark:disabled:bg-gray-800"
                />
              </label>

              {currentType === "stdio" ? (
                <>
                  <label className="block text-sm">
                    <span className="text-ink-muted">命令</span>
                    <input
                      value={formCommand}
                      onChange={(e) => setFormCommand(e.target.value)}
                      placeholder="例如: npx 或 python"
                      className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                    />
                  </label>
                  <label className="block text-sm">
                    <span className="text-ink-muted">参数（空格分隔）</span>
                    <input
                      value={formArgs}
                      onChange={(e) => setFormArgs(e.target.value)}
                      placeholder="例如: -y @modelcontextprotocol/server-filesystem /path/to/dir"
                      className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                    />
                  </label>
                  <label className="block text-sm">
                    <span className="text-ink-muted">环境变量（每行一个 KEY=value）</span>
                    <textarea
                      value={formEnv}
                      onChange={(e) => setFormEnv(e.target.value)}
                      placeholder="例如:&#10;API_KEY=secret&#10;DEBUG=1"
                      rows={3}
                      className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                    />
                  </label>
                </>
              ) : (
                <>
                  <label className="block text-sm">
                    <span className="text-ink-muted">URL *</span>
                    <input
                      value={formUrl}
                      onChange={(e) => setFormUrl(e.target.value)}
                      placeholder={currentType === "sse" ? "例如: http://localhost:3000/sse" : "例如: http://localhost:3000/mcp"}
                      className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                    />
                  </label>
                  <label className="block text-sm">
                    <span className="text-ink-muted">请求头（每行一个 Header: value）</span>
                    <textarea
                      value={formHeaders}
                      onChange={(e) => setFormHeaders(e.target.value)}
                      placeholder="例如:&#10;Authorization: Bearer token&#10;X-Custom: value"
                      rows={3}
                      className="mt-1 w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink dark:bg-night-soft dark:text-onDark"
                    />
                  </label>
                </>
              )}
            </div>
            <div className="mt-5 flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setModal({ mode: "closed" })}
                className="rounded-xl border border-surface-border px-4 py-2 text-sm text-ink-muted"
              >
                取消
              </button>
              <button
                type="button"
                disabled={saving || !formName.trim() || (currentType !== "stdio" && !formUrl.trim())}
                onClick={() => void submit()}
                className="rounded-xl border border-brand bg-brand/10 px-4 py-2 text-sm font-medium text-brand disabled:opacity-50 dark:text-white"
              >
                {saving ? "保存中…" : modal.mode === "create" ? "创建" : "保存"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function parseEnv(input: string): Record<string, string> | undefined {
  if (!input.trim()) return undefined;
  const result: Record<string, string> = {};
  input.split("\n").forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) return;
    const eq = trimmed.indexOf("=");
    if (eq > 0) {
      const key = trimmed.slice(0, eq).trim();
      const value = trimmed.slice(eq + 1).trim();
      if (key) result[key] = value;
    }
  });
  return Object.keys(result).length > 0 ? result : undefined;
}

function parseHeaders(input: string): Record<string, string> | undefined {
  if (!input.trim()) return undefined;
  const result: Record<string, string> = {};
  input.split("\n").forEach((line) => {
    const trimmed = line.trim();
    if (!trimmed || trimmed.startsWith("#")) return;
    const colon = trimmed.indexOf(":");
    if (colon > 0) {
      const key = trimmed.slice(0, colon).trim();
      const value = trimmed.slice(colon + 1).trim();
      if (key) result[key] = value;
    }
  });
  return Object.keys(result).length > 0 ? result : undefined;
}
