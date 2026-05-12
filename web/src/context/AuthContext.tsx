import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { dbmsLogin as apiDbmsLogin, dbmsLogout as apiDbmsLogout, dbmsRefreshToken } from "@/lib/api";
import type { DbmsLoginPayload } from "@/types/dbms";

const TOKEN_KEY = "dbms_token";
const USER_KEY = "dbms_user";

type DbmsUser = { username: string; role: string; plan_tier?: string };

type AuthContextValue = {
  token: string | null;
  user: DbmsUser | null;
  login: (username: string, password: string) => Promise<void>;
  logout: () => Promise<void>;
  isAuthenticated: boolean;
};

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

function readStoredUser(): DbmsUser | null {
  try {
    const raw = sessionStorage.getItem(USER_KEY);
    if (!raw) return null;
    const j = JSON.parse(raw) as unknown;
    if (!j || typeof j !== "object") return null;
    const o = j as Record<string, unknown>;
    if (typeof o.username !== "string" || typeof o.role !== "string") return null;
    const plan_tier = typeof o.plan_tier === "string" ? o.plan_tier : undefined;
    return { username: o.username, role: o.role, plan_tier };
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem(TOKEN_KEY));
  const [user, setUser] = useState<DbmsUser | null>(() => readStoredUser());

  useEffect(() => {
    if (token) sessionStorage.setItem(TOKEN_KEY, token);
    else sessionStorage.removeItem(TOKEN_KEY);
  }, [token]);

  useEffect(() => {
    if (user) sessionStorage.setItem(USER_KEY, JSON.stringify(user));
    else sessionStorage.removeItem(USER_KEY);
  }, [user]);

  useEffect(() => {
    if (!token) return;
    const id = window.setInterval(
      () => {
        void (async () => {
          try {
            const data: DbmsLoginPayload = await dbmsRefreshToken(token);
            setToken(data.token);
            setUser(data.user);
          } catch {
            /* keep token until explicit logout or 401 on API */
          }
        })();
      },
      10 * 60 * 1000,
    );
    return () => window.clearInterval(id);
  }, [token]);

  const login = useCallback(async (username: string, password: string) => {
    const data = await apiDbmsLogin(username, password);
    setToken(data.token);
    setUser(data.user);
  }, []);

  const logout = useCallback(async () => {
    if (token) {
      try {
        await apiDbmsLogout(token);
      } catch {
        /* ignore */
      }
    }
    setToken(null);
    setUser(null);
  }, [token]);

  const value = useMemo<AuthContextValue>(
    () => ({
      token,
      user,
      login,
      logout,
      isAuthenticated: Boolean(token),
    }),
    [token, user, login, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return ctx;
}
