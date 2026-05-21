import { useEffect, useState, useCallback } from "react";
import { fetchConfig, saveConfig, type ConfigResponse, type ConfigPayload } from "@/lib/api";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";

const SECTION = "typeless-panel p-5 md:p-6";
const SETTING_ROW =
  "typeless-row flex w-full flex-col md:flex-row md:items-center justify-between gap-3 px-4 py-3 text-left";
const INPUT_CONTAINER = "flex items-center gap-3 w-80 justify-end";
const INPUT_FIELD = "typeless-input text-sm flex-1 min-w-0";

// Provider 预定义的模型列表
const PROVIDER_MODELS: Record<string, string[]> = {
  deepseek: ["deepseek-chat", "deepseek-coder", "deepseek-v4-pro", "deepseek-v4-flash"],
  anthropic: ["claude-opus-4", "claude-sonnet-4", "claude-haiku-4", "claude-3-5-sonnet", "claude-3-opus"],
  openai: ["gpt-4o", "gpt-4o-mini", "gpt-4-turbo", "gpt-4", "gpt-3.5-turbo"],
  moonshot: ["moonshot-v1-8k", "moonshot-v1-32k", "moonshot-v1-128k"],
  zhipu: ["glm-4", "glm-4-plus", "glm-4-flash"],
  dashscope: ["qwen-max", "qwen-plus", "qwen-turbo", "qwen-coder-plus"],
  siliconflow: ["deepseek-ai/deepseek-chat", "Qwen/Qwen2.5-72B-Instruct"],
  openrouter: ["anthropic/claude-3.5-sonnet", "openai/gpt-4o"],
};

// 获取 Ollama 本地模型列表
async function fetchOllamaModels(): Promise<string[]> {
  try {
    const res = await fetch("http://localhost:11434/api/tags");
    if (!res.ok) return [];
    const data = await res.json() as { models?: { name: string }[] };
    return (data.models || []).map((m) => m.name);
  } catch {
    return [];
  }
}

/** 判断字段修改是否需要重启 */
function requiresRestart(fieldPath: string, restartFields: string[]): boolean {
  return restartFields.some((rf) => fieldPath === rf || fieldPath.startsWith(`${rf}.`));
}

/** 判断字段是否被修改（与原始值不同） */
function isFieldEdited(
  edits: ConfigPayload,
  section: keyof ConfigPayload,
  key: string
): boolean {
  const sectionEdits = edits[section];
  if (!sectionEdits) return false;
  return key in sectionEdits;
}

/** 设置 → 运行时配置 */
export function SettingsRuntime() {
  const { toast } = useSettingsOutlet();

  // 原始配置（从服务器获取）
  const [config, setConfig] = useState<ConfigResponse | null>(null);
  // 编辑中的变更
  const [edits, setEdits] = useState<ConfigPayload>({});
  // 加载状态
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  // 上次保存结果
  const [lastSaveResult, setLastSaveResult] = useState<{
    requires_restart: boolean;
    affected_fields: string[];
    warnings?: string[];
  } | null>(null);
  // Ollama 模型列表
  const [ollamaModels, setOllamaModels] = useState<string[]>([]);
  // API Key 输入框的本地状态（用于取消时清空）
  const [apiKeyInputs, setApiKeyInputs] = useState<Record<string, string>>({});

  // 加载配置
  useEffect(() => {
    let alive = true;
    (async () => {
      const c = await fetchConfig();
      if (alive) {
        setConfig(c);
        setLoading(false);
      }
    })();
    return () => {
      alive = false;
    };
  }, []);

  // 计算当前值（编辑值优先，否则用原始值）
  const getCurrentValue = useCallback(
    <K extends keyof ConfigResponse>(
      section: K,
      key: keyof ConfigResponse[K]
    ): ConfigResponse[K][typeof key] | undefined => {
      const sectionEdits = edits[section as keyof ConfigPayload] as Record<string, unknown> | undefined;
      if (sectionEdits && key in sectionEdits) {
        return sectionEdits[key as string] as ConfigResponse[K][typeof key];
      }
      const sectionConfig = config?.[section] as Record<string, unknown> | undefined;
      return sectionConfig?.[key as string] as ConfigResponse[K][typeof key] | undefined;
    },
    [config, edits]
  );

  // 获取当前 provider
  const currentProvider = getCurrentValue("agents", "provider") || "auto";
  const currentModel = getCurrentValue("agents", "model") || "";

  // 当 provider 为 ollama 时，获取本地模型列表
  useEffect(() => {
    if (currentProvider !== "ollama") return;
    let alive = true;
    (async () => {
      const models = await fetchOllamaModels();
      if (alive) setOllamaModels(models);
    })();
    return () => {
      alive = false;
    };
  }, [currentProvider]);

  // 获取当前可用的模型列表
  const getAvailableModels = useCallback((): string[] => {
    if (currentProvider === "ollama") {
      return ollamaModels.length > 0 ? ollamaModels : ["llama3.2", "mistral", "qwen2.5"];
    }
    if (currentProvider && PROVIDER_MODELS[currentProvider]) {
      return PROVIDER_MODELS[currentProvider];
    }
    return [];
  }, [currentProvider, ollamaModels]);

  // 检查是否有修改
  const hasChanges = Object.keys(edits).length > 0 || Object.keys(apiKeyInputs).length > 0;

  // 更新字段
  const updateField = useCallback(
    <K extends keyof ConfigPayload>(section: K, key: string, value: unknown) => {
      setEdits((prev) => ({
        ...prev,
        [section]: {
          ...(prev[section] || {}),
          [key]: value,
        },
      }));
      // 清除上次保存结果
      setLastSaveResult(null);
    },
    []
  );

  // 更新 Provider 时同时清空模型（让用户重新选择）
  const updateProvider = useCallback((provider: string) => {
    setEdits((prev) => ({
      ...prev,
      agents: {
        ...(prev.agents || {}),
        provider,
        // 切换 provider 时清空模型，让用户重新选择
        model: "",
      },
    }));
    setLastSaveResult(null);
  }, []);

  // 更新 Provider API Key
  const updateProviderKey = useCallback((providerName: string, apiKey: string) => {
    setApiKeyInputs((prev) => ({ ...prev, [providerName]: apiKey }));
    setEdits((prev) => ({
      ...prev,
      providers: {
        ...(prev.providers || {}),
        [providerName]: {
          ...(prev.providers?.[providerName] || {}),
          api_key: apiKey,
        },
      },
    }));
    setLastSaveResult(null);
  }, []);

  // 保存配置
  const handleSave = useCallback(async () => {
    if (!hasChanges) return;

    setSaving(true);
    try {
      const result = await saveConfig(edits);

      if (result.success) {
        toast("Configuration saved", "ok");
        setLastSaveResult({
          requires_restart: result.requires_restart ?? false,
          affected_fields: result.affected_fields ?? [],
          warnings: result.warnings,
        });
        // 清空编辑状态
        setEdits({});
        setApiKeyInputs({});
        // 重新加载配置
        const newConfig = await fetchConfig();
        if (newConfig) setConfig(newConfig);
      } else {
        toast(result.message || "Save failed", "err");
      }
    } catch (e) {
      toast(e instanceof Error ? e.message : "Save failed", "err");
    } finally {
      setSaving(false);
    }
  }, [edits, hasChanges, toast]);

  // 取消编辑
  const handleCancel = useCallback(() => {
    setEdits({});
    setApiKeyInputs({}); // 清空 API Key 输入框
    setLastSaveResult(null);
  }, []);

  // 判断是否有字段需要重启
  const willRequireRestart = useCallback(() => {
    if (!config || !lastSaveResult) return false;
    return lastSaveResult.affected_fields.some((field) =>
      requiresRestart(field, config.meta.restart_required_fields)
    );
  }, [config, lastSaveResult]);

  if (loading) {
    return (
      <div className={SECTION}>
        <div className="flex items-center justify-center py-12">
          <div className="typeless-muted">Loading configuration...</div>
        </div>
      </div>
    );
  }

  if (!config) {
    return (
      <div className={SECTION}>
        <div className="rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm text-ink dark:text-onDark">
          Unable to load configuration. Confirm the backend is running with <code className="rounded bg-[rgba(255,250,246,0.26)] px-1">uniflo serve</code>.
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-5">
      {/* 配置来源信息 */}
      <section className={SECTION}>
        <p className="typeless-kicker">Configuration</p>
        <h2 className="typeless-heading mt-1 text-[28px]">Runtime Configuration</h2>
        <p className="typeless-muted mt-2 text-sm">
          Config file path:{" "}
          <code className="text-ink text-xs">{config.meta.config_path}</code>
        </p>

        {/* Agent 核心配置 */}
        <div className="mt-6 space-y-2">
          <h3 className="font-semibold text-ink dark:text-onDark px-4">Agent Settings</h3>

          {/* Provider */}
          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Provider</p>
              <p className="typeless-muted text-xs">Model provider</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <select
                value={currentProvider}
                onChange={(e) => updateProvider(e.target.value)}
                className={INPUT_FIELD}
              >
                <option value="auto">Auto Detect</option>
                <option value="anthropic">Anthropic</option>
                <option value="openai">OpenAI</option>
                <option value="deepseek">DeepSeek</option>
                <option value="zhipu">Zhipu AI</option>
                <option value="dashscope">DashScope</option>
                <option value="moonshot">Moonshot</option>
                <option value="openrouter">OpenRouter</option>
                <option value="siliconflow">SiliconFlow</option>
                <option value="ollama">Ollama</option>
              </select>
            </div>
          </div>

          {/* 模型 - 根据 Provider 显示下拉列表 */}
          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Default Model</p>
              <p className="typeless-muted text-xs">
                {currentProvider === "auto"
                  ? "No selection needed in auto-detect mode"
                  : currentProvider === "ollama"
                    ? "Choose a local Ollama model"
                    : `Choose an available ${currentProvider} model`}
              </p>
            </div>
            <div className={INPUT_CONTAINER}>
              {currentProvider === "auto" ? (
                <input
                  type="text"
                  disabled
                  value={currentModel || "Auto Detect"}
                  className={`${INPUT_FIELD} opacity-50 cursor-not-allowed`}
                />
              ) : (
                <select
                  value={currentModel}
                  onChange={(e) => updateField("agents", "model", e.target.value)}
                  className={INPUT_FIELD}
                >
                  <option value="">
                    {currentProvider === "ollama" && ollamaModels.length === 0
                      ? "No Ollama models detected"
                      : "Select a model..."}
                  </option>
                  {getAvailableModels().map((model) => (
                    <option key={model} value={model}>
                      {model}
                    </option>
                  ))}
                </select>
              )}
            </div>
          </div>

          {/* 工作区 */}
          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Workspace Path</p>
              <p className="typeless-muted text-xs">Root directory for AI file reads and writes</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="text"
                value={getCurrentValue("agents", "workspace") || ""}
                onChange={(e) => updateField("agents", "workspace", e.target.value)}
                className={INPUT_FIELD}
                placeholder="~/.uniflo/workspace"
              />
              {isFieldEdited(edits, "agents", "workspace") && (
                <span className="text-warn text-xs whitespace-nowrap flex-shrink-0">Restart required</span>
              )}
            </div>
          </div>

          {/* 温度 */}
          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Temperature</p>
              <p className="typeless-muted text-xs">Creativity level (0 = conservative, 2 = creative)</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="range"
                min="0"
                max="2"
                step="0.1"
                value={getCurrentValue("agents", "temperature") ?? 0.1}
                onChange={(e) => updateField("agents", "temperature", parseFloat(e.target.value))}
                className="flex-1 min-w-0 accent-accent"
              />
              <span className="text-ink dark:text-onDark w-12 text-right flex-shrink-0">
                {Number(getCurrentValue("agents", "temperature") ?? 0).toFixed(1)}
              </span>
            </div>
          </div>

          {/* Max Tokens */}
          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Max Tokens</p>
              <p className="typeless-muted text-xs">Maximum length of a single response</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="number"
                min="1024"
                max="128000"
                step="1024"
                value={getCurrentValue("agents", "max_tokens") ?? ""}
                placeholder="8192"
                onChange={(e) => {
                  const val = e.target.value;
                  updateField("agents", "max_tokens", val === "" ? "" : parseInt(val));
                }}
                className={INPUT_FIELD}
              />
            </div>
          </div>

          {/* 时区 */}
          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Timezone</p>
              <p className="typeless-muted text-xs">Timezone used by the AI runtime</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="text"
                value={getCurrentValue("agents", "timezone") ?? ""}
                placeholder="UTC"
                onChange={(e) => updateField("agents", "timezone", e.target.value)}
                className={INPUT_FIELD}
              />
            </div>
          </div>
        </div>

        {/* API 服务配置 */}
        <div className="mt-6 space-y-2">
          <h3 className="font-semibold text-ink dark:text-onDark px-4">API Service</h3>

          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Port</p>
              <p className="typeless-muted text-xs">Listening port for the API service</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="number"
                min="1"
                max="65535"
                value={getCurrentValue("api", "port") ?? ""}
                placeholder="8900"
                onChange={(e) => {
                  const val = e.target.value;
                  updateField("api", "port", val === "" ? "" : parseInt(val));
                }}
                className={INPUT_FIELD}
              />
              {isFieldEdited(edits, "api", "port") && (
                <span className="text-warn text-xs whitespace-nowrap flex-shrink-0">Restart required</span>
              )}
            </div>
          </div>

          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Bind Address</p>
              <p className="typeless-muted text-xs">127.0.0.1 is local only; 0.0.0.0 allows remote access</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="text"
                value={getCurrentValue("api", "host") ?? ""}
                placeholder="127.0.0.1"
                onChange={(e) => updateField("api", "host", e.target.value)}
                className={INPUT_FIELD}
              />
              {isFieldEdited(edits, "api", "host") && (
                <span className="text-warn text-xs whitespace-nowrap flex-shrink-0">Restart required</span>
              )}
            </div>
          </div>

          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Timeout (seconds)</p>
              <p className="typeless-muted text-xs">Timeout for a single request</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="number"
                min="30"
                max="3600"
                step="10"
                value={getCurrentValue("api", "timeout") ?? ""}
                placeholder="480"
                onChange={(e) => {
                  const val = e.target.value;
                  updateField("api", "timeout", val === "" ? "" : parseFloat(val));
                }}
                className={INPUT_FIELD}
              />
            </div>
          </div>
        </div>

        {/* Provider API Key 配置 */}
        {Object.keys(config.providers).length > 0 && (
          <div className="mt-6 space-y-2">
            <h3 className="font-semibold text-ink dark:text-onDark px-4">API Key Settings</h3>
            <p className="typeless-muted text-xs px-4">
              API keys are updated only when saved. Leave blank to keep the current value.
            </p>

            {Object.entries(config.providers).map(([name, info]) => (
              <div key={name} className={SETTING_ROW}>
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink dark:text-onDark capitalize">{name}</p>
                  <p className="typeless-muted text-xs">
                    {info.configured ? "API key configured" : "API key not configured"}
                    {info.api_base && ` · Custom endpoint: ${info.api_base}`}
                  </p>
                </div>
                <div className={INPUT_CONTAINER}>
                  <input
                    type="password"
                    value={apiKeyInputs[name] || ""}
                    placeholder={info.configured ? "*** Configured (leave blank to keep)" : "Enter API key"}
                    onChange={(e) => updateProviderKey(name, e.target.value)}
                    className={INPUT_FIELD}
                  />
                </div>
              </div>
            ))}
          </div>
        )}

        {/* DBMS 配置 */}
        <div className="mt-6 space-y-2">
          <h3 className="font-semibold text-ink dark:text-onDark px-4">Login and Permissions (DBMS)</h3>

          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Enable Login System</p>
              <p className="typeless-muted text-xs">Multi-user management mode</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <div className="flex-1 min-w-0" />
              <div className="flex items-center gap-3 flex-shrink-0">
                <Toggle
                  checked={Boolean(getCurrentValue("dbms", "enabled"))}
                  onChange={(v) => updateField("dbms", "enabled", v)}
                />
                {isFieldEdited(edits, "dbms", "enabled") && (
                  <span className="text-warn text-xs whitespace-nowrap">Restart required</span>
                )}
              </div>
            </div>
          </div>

          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">UI Auth Scope</p>
              <p className="typeless-muted text-xs">Which pages require login</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <input
                type="text"
                value={String(getCurrentValue("dbms", "ui_auth_scope") ?? "off")}
                onChange={(e) => updateField("dbms", "ui_auth_scope", e.target.value)}
                className={INPUT_FIELD}
                placeholder="off/settings/full"
              />
            </div>
          </div>

          <div className={SETTING_ROW}>
            <div className="min-w-0 flex-1">
              <p className="font-medium text-ink dark:text-onDark">Require Login for Chat</p>
              <p className="typeless-muted text-xs">Disable AI chat for unauthenticated users</p>
            </div>
            <div className={INPUT_CONTAINER}>
              <div className="flex-1 min-w-0" />
              <div className="flex-shrink-0">
                <Toggle
                  checked={Boolean(getCurrentValue("dbms", "require_auth_for_chat"))}
                  onChange={(v) => updateField("dbms", "require_auth_for_chat", v)}
                />
              </div>
            </div>
          </div>
        </div>

        {/* MCP 服务器状态（只读） */}
        {config.mcp.servers.length > 0 && (
          <div className="mt-6 space-y-2">
            <h3 className="font-semibold text-ink dark:text-onDark px-4">MCP Servers</h3>
            <p className="typeless-muted text-xs px-4">Edit MCP configuration directly in config.json</p>

            {config.mcp.servers.map((server) => (
              <div key={server.name} className={SETTING_ROW}>
                <div className="min-w-0 flex-1">
                  <p className="font-medium text-ink dark:text-onDark">{server.name}</p>
                  <p className="typeless-muted text-xs">
                    Type: {server.type} · {server.enabled ? "Enabled" : "Disabled"}
                  </p>
                </div>
                <span
                  className={`text-xs ${server.enabled ? "text-green-500" : "typeless-muted"}`}
                >
                  {server.enabled ? "● Running" : "○ Disabled"}
                </span>
              </div>
            ))}
          </div>
        )}

        {/* 保存按钮区域 */}
        <div className="mt-8 flex flex-col gap-4">
          {/* 警告提示 */}
          {lastSaveResult?.warnings && lastSaveResult.warnings.length > 0 && (
            <div className="rounded-xl border border-warn/40 bg-warn/10 px-4 py-3 text-sm">
              <p className="font-medium text-warn mb-1">Note:</p>
              <ul className="list-disc list-inside space-y-1 text-ink dark:text-onDark">
                {lastSaveResult.warnings.map((w, i) => (
                  <li key={i}>{w}</li>
                ))}
              </ul>
            </div>
          )}

          {/* 重启提示 */}
          {lastSaveResult && willRequireRestart() && (
            <div className="rounded-xl border border-accent/40 bg-accent/10 px-4 py-3 text-sm">
              <p className="font-medium text-accent mb-1">Restart Required</p>
              <p className="text-ink dark:text-onDark">
                The following fields require restarting uniflo serve:
              </p>
              <ul className="list-disc list-inside mt-1 text-ink dark:text-onDark">
                {lastSaveResult.affected_fields
                  .filter((f) => requiresRestart(f, config.meta.restart_required_fields))
                  .map((f) => (
                    <li key={f}>{f}</li>
                  ))}
              </ul>
            </div>
          )}

          {/* 保存成功提示 */}
          {lastSaveResult && !willRequireRestart() && (
            <div className="rounded-xl border border-green-500/40 bg-green-500/10 px-4 py-3 text-sm text-green-500">
              Configuration saved and applied immediately
            </div>
          )}

          {/* 保存按钮 */}
          <div className="flex items-center gap-3">
            {/* 保存按钮 */}
            <button
              onClick={handleSave}
              disabled={!hasChanges || saving}
              className={[
                "px-5 py-2.5 rounded-lg font-semibold text-sm transition-all duration-200",
                "border-2 shadow-sm",
                hasChanges
                  ? "bg-accent/20 border-accent text-ink hover:bg-accent/30 hover:shadow-md active:scale-95 dark:bg-accent/30 dark:border-accent dark:text-onDark"
                  : "bg-gray-100 border-gray-300 text-gray-600 cursor-not-allowed dark:bg-gray-800 dark:border-gray-600 dark:text-gray-400",
              ].join(" ")}
            >
              <span className="flex items-center gap-2">
                {saving && (
                  <svg className="animate-spin h-4 w-4" viewBox="0 0 24 24">
                    <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" fill="none" />
                    <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z" />
                  </svg>
                )}
                {saving ? "Saving..." : hasChanges ? "Save Configuration" : "No Changes"}
              </span>
            </button>

            {/* 取消按钮 */}
            {hasChanges && (
              <button
                onClick={handleCancel}
                className="px-5 py-2.5 rounded-lg font-semibold text-sm transition-all duration-200 border-2 border-gray-300 text-gray-700 hover:bg-gray-50 hover:border-gray-400 active:scale-95 dark:border-gray-600 dark:text-gray-300 dark:hover:bg-gray-800 dark:hover:border-gray-500"
              >
                Cancel
              </button>
            )}
          </div>
        </div>
      </section>
    </div>
  );
}

// Toggle 组件（本地定义，避免依赖未导入的组件）
function Toggle({
  checked,
  onChange,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={[
        "relative inline-flex h-6 w-11 items-center rounded-full transition-colors",
        checked ? "bg-accent" : "bg-gray-300 dark:bg-gray-600",
        disabled ? "opacity-50 cursor-not-allowed" : "cursor-pointer",
      ].join(" ")}
    >
      <span
        className={[
          "inline-block h-4 w-4 transform rounded-full bg-white transition-transform",
          checked ? "translate-x-6" : "translate-x-1",
        ].join(" ")}
      />
    </button>
  );
}
