import type { DbmsUiAuthScope } from "@/types/dbms";

/**
 * Resolves DBMS UI auth scope: if ``VITE_DBMS_AUTH_SCOPE`` is set to a known value, it wins;
 * otherwise use the server-reported ``ui_auth_scope`` from ``/api/runtime/status``.
 */
export function resolveDbmsUiAuthScope(
  viteRaw: string | undefined,
  serverScope: string | undefined,
): DbmsUiAuthScope {
  const v = (viteRaw ?? "").trim().toLowerCase();
  if (v === "off" || v === "settings" || v === "full") {
    return v;
  }
  const s = (serverScope ?? "off").trim().toLowerCase();
  if (s === "settings" || s === "full") {
    return s;
  }
  return "off";
}
