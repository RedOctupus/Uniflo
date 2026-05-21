import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

type ThemeMode = "light" | "dark" | "system";

export type MemoryKey =
  | "behavior"
  | "fileLinks"
  | "sortPreference"
  | "searchHabits"
  | "editPreference"
  | "voiceCorrections";

type OrganizeRuleKey = "byTopic" | "byTime" | "autoTag";

const LS = {
  theme: "uniflo.theme",
  memory: "uniflo.memorySwitches",
  organize: "uniflo.organizeRules",
  proactive: "uniflo.proactiveSuggestions",
  voice: "uniflo.voiceInput",
  desktopAlerts: "uniflo.desktopAlerts",
  sidebarCollapsed: "uniflo.sidebarCollapsed",
  rightSidebarCollapsed: "uniflo.rightSidebarCollapsed",
  recentSearches: "uniflo.recentSearches",
  apiConnected: "uniflo.apiConnected",
  aiWebSearch: "uniflo.aiWebSearch",
  aiWorkspaceSearch: "uniflo.aiWorkspaceSearch",
  taskWorkspaceMode: "uniflo.taskWorkspaceMode",
  workspaceLedgerAlerts: "uniflo.workspaceLedgerAlerts",
};

function loadJson<T>(key: string, fallback: T): T {
  try {
    const raw = localStorage.getItem(key);
    if (!raw) return fallback;
    return JSON.parse(raw) as T;
  } catch {
    return fallback;
  }
}

type AppStateValue = {
  theme: ThemeMode;
  setTheme: (t: ThemeMode) => void;
  resolvedDark: boolean;
  memorySwitches: Record<MemoryKey, boolean>;
  setMemorySwitch: (k: MemoryKey, v: boolean) => void;
  /** 将所有记忆类开关置为关闭（仅本地偏好） */
  clearAllMemorySwitches: () => void;
  organizeRules: Record<OrganizeRuleKey, boolean>;
  setOrganizeRule: (k: OrganizeRuleKey, v: boolean) => void;
  proactiveSuggestions: boolean;
  setProactiveSuggestions: (v: boolean) => void;
  voiceInput: boolean;
  setVoiceInput: (v: boolean) => void;
  desktopAlerts: boolean;
  setDesktopAlerts: (v: boolean) => void;
  sidebarCollapsed: boolean;
  setSidebarCollapsed: (v: boolean) => void;
  rightSidebarCollapsed: boolean;
  setRightSidebarCollapsed: (v: boolean) => void;
  recentSearches: string[];
  addRecentSearch: (q: string) => void;
  /** 移除一条与 *q* 完全相同的最近搜索（去重后列表中可能有多条时一并移除） */
  removeRecentSearch: (q: string) => void;
  clearRecentSearches: () => void;
  apiConnected: boolean | null;
  setApiConnected: (v: boolean | null) => void;
  /** 是否在对话中允许联网搜索（web_search / web_fetch） */
  aiWebSearch: boolean;
  setAiWebSearch: (v: boolean) => void;
  /** 是否允许在工作区/用户文件夹内检索（grep / glob / list_dir） */
  aiWorkspaceSearch: boolean;
  setAiWorkspaceSearch: (v: boolean) => void;
  /** 「任务工作区」模式为开时，才允许在对话侧按阈值自动新建/复用任务工作区；关闭时仅工作台或显式绑定 */
  taskWorkspaceMode: boolean;
  setTaskWorkspaceMode: (v: boolean) => void;
  /** 轮询当前任务工作区账本，任意字段变化时用弹框提示 */
  workspaceLedgerAlerts: boolean;
  setWorkspaceLedgerAlerts: (v: boolean) => void;
  /** 从欢迎封面带入 /chat 的首条待发送消息，仅保存在当前 React 会话中。 */
  pendingChatDraft: string;
  setPendingChatDraft: (v: string) => void;
};

const Ctx = createContext<AppStateValue | null>(null);

const defaultMemory: Record<MemoryKey, boolean> = {
  behavior: true,
  fileLinks: true,
  sortPreference: true,
  searchHabits: true,
  editPreference: true,
  voiceCorrections: true,
};

const defaultOrganize: Record<OrganizeRuleKey, boolean> = {
  byTopic: true,
  byTime: true,
  autoTag: true,
};

export function AppStateProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = useState<ThemeMode>(() => {
    const raw = localStorage.getItem(LS.theme);
    return raw === "light" || raw === "dark" || raw === "system" ? raw : "system";
  });
  const [memorySwitches, setMemorySwitches] = useState(() => ({
    ...defaultMemory,
    ...loadJson(LS.memory, {} as Record<MemoryKey, boolean>),
  }));
  const [organizeRules, setOrganizeRulesState] = useState(() =>
    loadJson(LS.organize, defaultOrganize),
  );
  const [proactiveSuggestions, setProactiveSuggestionsState] = useState(
    () => localStorage.getItem(LS.proactive) !== "false",
  );
  const [voiceInput, setVoiceInputState] = useState(
    () => localStorage.getItem(LS.voice) !== "false",
  );
  const [desktopAlerts, setDesktopAlertsState] = useState(
    () => localStorage.getItem(LS.desktopAlerts) !== "false",
  );
  const [sidebarCollapsed, setSidebarCollapsedState] = useState(
    () => localStorage.getItem(LS.sidebarCollapsed) === "true",
  );
  const [rightSidebarCollapsed, setRightSidebarCollapsedState] = useState(
    () => localStorage.getItem(LS.rightSidebarCollapsed) === "true",
  );
  const [recentSearches, setRecentSearches] = useState<string[]>(() => loadJson(LS.recentSearches, []));
  const [apiConnected, setApiConnectedState] = useState<boolean | null>(() => {
    const v = localStorage.getItem(LS.apiConnected);
    if (v === "1") return true;
    if (v === "0") return false;
    return null;
  });
  const [aiWebSearch, setAiWebSearchState] = useState(
    () => localStorage.getItem(LS.aiWebSearch) !== "false",
  );
  const [aiWorkspaceSearch, setAiWorkspaceSearchState] = useState(
    () => localStorage.getItem(LS.aiWorkspaceSearch) !== "false",
  );
  const [taskWorkspaceMode, setTaskWorkspaceModeState] = useState(
    () => localStorage.getItem(LS.taskWorkspaceMode) === "true",
  );
  const [workspaceLedgerAlerts, setWorkspaceLedgerAlertsState] = useState(
    () => localStorage.getItem(LS.workspaceLedgerAlerts) !== "false",
  );
  const [pendingChatDraft, setPendingChatDraft] = useState("");

  const [systemDark, setSystemDark] = useState(
    () => window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches,
  );

  useEffect(() => {
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const fn = () => setSystemDark(mq.matches);
    mq.addEventListener("change", fn);
    return () => mq.removeEventListener("change", fn);
  }, []);

  const resolvedDark =
    theme === "dark" || (theme === "system" && systemDark);

  useEffect(() => {
    document.documentElement.classList.toggle("dark", resolvedDark);
  }, [resolvedDark]);

  const setTheme = useCallback((t: ThemeMode) => {
    setThemeState(t);
    localStorage.setItem(LS.theme, t);
  }, []);

  const setMemorySwitch = useCallback((k: MemoryKey, v: boolean) => {
    setMemorySwitches((prev) => {
      const next = { ...prev, [k]: v };
      localStorage.setItem(LS.memory, JSON.stringify(next));
      return next;
    });
  }, []);

  const clearAllMemorySwitches = useCallback(() => {
    const off: Record<MemoryKey, boolean> = {
      behavior: false,
      fileLinks: false,
      sortPreference: false,
      searchHabits: false,
      editPreference: false,
      voiceCorrections: false,
    };
    setMemorySwitches(off);
    localStorage.setItem(LS.memory, JSON.stringify(off));
  }, []);

  const setOrganizeRule = useCallback((k: OrganizeRuleKey, v: boolean) => {
    setOrganizeRulesState((prev) => {
      const next = { ...prev, [k]: v };
      localStorage.setItem(LS.organize, JSON.stringify(next));
      return next;
    });
  }, []);

  const setProactiveSuggestions = useCallback((v: boolean) => {
    setProactiveSuggestionsState(v);
    localStorage.setItem(LS.proactive, v ? "true" : "false");
  }, []);

  const setVoiceInput = useCallback((v: boolean) => {
    setVoiceInputState(v);
    localStorage.setItem(LS.voice, v ? "true" : "false");
  }, []);

  const setDesktopAlerts = useCallback((v: boolean) => {
    setDesktopAlertsState(v);
    localStorage.setItem(LS.desktopAlerts, v ? "true" : "false");
  }, []);

  const setSidebarCollapsed = useCallback((v: boolean) => {
    setSidebarCollapsedState(v);
    localStorage.setItem(LS.sidebarCollapsed, v ? "true" : "false");
  }, []);

  const setRightSidebarCollapsed = useCallback((v: boolean) => {
    setRightSidebarCollapsedState(v);
    localStorage.setItem(LS.rightSidebarCollapsed, v ? "true" : "false");
  }, []);

  const addRecentSearch = useCallback((q: string) => {
    const t = q.trim();
    if (!t) return;
    setRecentSearches((prev) => {
      const next = [t, ...prev.filter((x) => x !== t)].slice(0, 12);
      localStorage.setItem(LS.recentSearches, JSON.stringify(next));
      return next;
    });
  }, []);

  const removeRecentSearch = useCallback((q: string) => {
    setRecentSearches((prev) => {
      const next = prev.filter((x) => x !== q);
      localStorage.setItem(LS.recentSearches, JSON.stringify(next));
      return next;
    });
  }, []);

  const clearRecentSearches = useCallback(() => {
    setRecentSearches([]);
    localStorage.setItem(LS.recentSearches, "[]");
  }, []);

  const setApiConnected = useCallback((v: boolean | null) => {
    setApiConnectedState(v);
    if (v === true) localStorage.setItem(LS.apiConnected, "1");
    else if (v === false) localStorage.setItem(LS.apiConnected, "0");
    else localStorage.removeItem(LS.apiConnected);
  }, []);

  const setAiWebSearch = useCallback((v: boolean) => {
    setAiWebSearchState(v);
    localStorage.setItem(LS.aiWebSearch, v ? "true" : "false");
  }, []);

  const setAiWorkspaceSearch = useCallback((v: boolean) => {
    setAiWorkspaceSearchState(v);
    localStorage.setItem(LS.aiWorkspaceSearch, v ? "true" : "false");
  }, []);

  const setTaskWorkspaceMode = useCallback((v: boolean) => {
    setTaskWorkspaceModeState(v);
    localStorage.setItem(LS.taskWorkspaceMode, v ? "true" : "false");
  }, []);

  const setWorkspaceLedgerAlerts = useCallback((v: boolean) => {
    setWorkspaceLedgerAlertsState(v);
    localStorage.setItem(LS.workspaceLedgerAlerts, v ? "true" : "false");
  }, []);

  const value = useMemo(
    () => ({
      theme,
      setTheme,
      resolvedDark,
      memorySwitches,
      setMemorySwitch,
      clearAllMemorySwitches,
      organizeRules,
      setOrganizeRule,
      proactiveSuggestions,
      setProactiveSuggestions,
      voiceInput,
      setVoiceInput,
      desktopAlerts,
      setDesktopAlerts,
      sidebarCollapsed,
      setSidebarCollapsed,
      rightSidebarCollapsed,
      setRightSidebarCollapsed,
      recentSearches,
      addRecentSearch,
      removeRecentSearch,
      clearRecentSearches,
      apiConnected,
      setApiConnected,
      aiWebSearch,
      setAiWebSearch,
      aiWorkspaceSearch,
      setAiWorkspaceSearch,
      taskWorkspaceMode,
      setTaskWorkspaceMode,
      workspaceLedgerAlerts,
      setWorkspaceLedgerAlerts,
      pendingChatDraft,
      setPendingChatDraft,
    }),
    [
      theme,
      setTheme,
      resolvedDark,
      memorySwitches,
      setMemorySwitch,
      clearAllMemorySwitches,
      organizeRules,
      setOrganizeRule,
      proactiveSuggestions,
      setProactiveSuggestions,
      voiceInput,
      setVoiceInput,
      desktopAlerts,
      setDesktopAlerts,
      sidebarCollapsed,
      setSidebarCollapsed,
      rightSidebarCollapsed,
      setRightSidebarCollapsed,
      recentSearches,
      addRecentSearch,
      removeRecentSearch,
      clearRecentSearches,
      apiConnected,
      setApiConnected,
      aiWebSearch,
      setAiWebSearch,
      aiWorkspaceSearch,
      setAiWorkspaceSearch,
      taskWorkspaceMode,
      setTaskWorkspaceMode,
      workspaceLedgerAlerts,
      setWorkspaceLedgerAlerts,
      pendingChatDraft,
      setPendingChatDraft,
    ],
  );

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAppState() {
  const v = useContext(Ctx);
  if (!v) throw new Error("useAppState outside provider");
  return v;
}
