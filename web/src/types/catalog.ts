/** Unified catalog row — mirrors ``GET /api/catalog/items`` (see ``docs/CATALOG_APP_ITEM.md``). */

export type AppItemKind =
  | "asset_application"
  | "asset_file"
  | "skill"
  | "workflow_app"
  | "second_level_run_skill"
  | "mcp_server";

export type AppItem = {
  id: string;
  kind: AppItemKind;
  title: string;
  subtitle?: string | null;
  description?: string | null;
  path?: string | null;
  source?: string | null;
  api_detail?: string | null;
  provenance: Record<string, unknown>;
};

export type CatalogSchemaPayload = {
  version: number;
  app_item_fields: Record<string, string>;
  kinds: string[];
};
