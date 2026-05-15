/** MCP Server Configuration Types */

export type MCPTransportType = "stdio" | "sse" | "streamableHttp";

/** MCP Server summary (from list API) */
export type MCPServerSummary = {
  name: string;
  type: MCPTransportType;
  enabled: boolean;
  command_preview?: string | null;
  args_count?: number;
  url_host?: string | null;
  tool_timeout_s: number;
  enabled_tools: string[];
};

/** MCP Server full configuration (from get API) */
export type MCPServerConfig = {
  name: string;
  type: MCPTransportType;
  enabled: boolean;
  command?: string;
  args?: string[];
  env_keys?: string[];  // Only keys, not values (security)
  url?: string;
  headers_keys?: string[];  // Only keys
  tool_timeout: number;
  enabled_tools: string[];
};

/** Payload for creating/updating MCP server */
export type MCPServerPayload = {
  name?: string;
  type?: MCPTransportType;
  command?: string;
  args?: string[];
  env?: Record<string, string>;
  url?: string;
  headers?: Record<string, string>;
  tool_timeout?: number;
  enabled_tools?: string[];
};

/** MCP test connection result */
export type MCPTestResult = {
  connected: boolean;
  tools_count?: number;
  resources_count?: number;
  prompts_count?: number;
  error?: string;
};

/** API response wrapper */
export type MCPApiResponse<T> = {
  ok: boolean;
  data?: T;
  message?: string;
};
