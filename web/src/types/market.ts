export type MarketSource = "uniflo" | "clawhub" | "skillmp";

export type MarketDataMode = "live" | "mock" | "local";

export type MarketItemRow = {
  id: string;
  source: MarketSource;
  name: string;
  description: string;
  installed: boolean;
  data_mode: MarketDataMode;
  catalog_id?: string | null;
  kind?: string;
  /** mock 来源的稳定 id，供 install/uninstall */
  item_id?: string;
  /** SkillsMP 技能页（live 时可能有） */
  skill_url?: string | null;
  stars?: number | null;
  /** 工作区二级技能 id（sls_*），可 PATCH/DELETE */
  second_level_skill_id?: string;
  /** 后端标记：二级技能或本地市场条目可在 UI 中管理 */
  editable?: boolean;
};

export type MarketSourceMeta = {
  data_mode: MarketDataMode | string;
  note?: string;
  future?: string;
  api?: string;
  /** 是否已从环境读到 SkillsMP 密钥 */
  env_configured?: boolean;
  /** 自定义市场条目 JSON 路径（相对工作区） */
  user_items_path?: string;
  /** ClawHub：是否启用 clawhub.ai 实时列表（与 UNIFLO_CLAWHUB_LIVE 对应） */
  live_enabled?: boolean;
};

export type MarketMetaPayload = {
  sources: Partial<Record<MarketSource, MarketSourceMeta>>;
  installed_store_path: string;
  /** 与 sources.skillmp.env_configured 一致，便于前端读取 */
  skillmp_env_configured?: boolean;
  /** 是否启用 ClawHub 实时 API（默认开；UNIFLO_CLAWHUB_LIVE=0 关闭） */
  clawhub_live_enabled?: boolean;
};
