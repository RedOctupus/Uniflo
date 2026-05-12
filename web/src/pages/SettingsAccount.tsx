import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";
import {
  dbmsChangePassword,
  dbmsCreateUser,
  dbmsFetchLoginLogs,
  dbmsListUsers,
  dbmsPublicRegister,
  dbmsSetUserStatus,
  fetchRuntimeStatus,
} from "@/lib/api";
import { useSettingsOutlet } from "@/hooks/useSettingsOutlet";
import type { DbmsLoginLogEntry, DbmsUserRecord } from "@/types/dbms";

export function SettingsAccount() {
  const { toast } = useSettingsOutlet();
  const { token, user, login, logout, isAuthenticated } = useAuth();
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [loginErr, setLoginErr] = useState("");
  const [busy, setBusy] = useState(false);

  const [oldPw, setOldPw] = useState("");
  const [newPw, setNewPw] = useState("");
  const [confirmPw, setConfirmPw] = useState("");
  const [pwErr, setPwErr] = useState("");
  const [pwOk, setPwOk] = useState("");

  const [logs, setLogs] = useState<DbmsLoginLogEntry[]>([]);
  const [showLogs, setShowLogs] = useState(false);

  const [dbmsOn, setDbmsOn] = useState<boolean | null>(null);
  const [allowPublicReg, setAllowPublicReg] = useState(false);

  const [regUser, setRegUser] = useState("");
  const [regPass, setRegPass] = useState("");
  const [regErr, setRegErr] = useState("");

  const [users, setUsers] = useState<DbmsUserRecord[]>([]);
  const [usersTotal, setUsersTotal] = useState(0);
  const [newName, setNewName] = useState("");
  const [newPass, setNewPass] = useState("");
  const [newRole, setNewRole] = useState<"user" | "admin">("user");
  const [newStatus, setNewStatus] = useState<"active" | "disabled">("active");

  const loadUsers = useCallback(async () => {
    if (!token || user?.role !== "admin") return;
    setBusy(true);
    try {
      const data = await dbmsListUsers(token, 1, 100);
      setUsers(data.items);
      setUsersTotal(data.total);
    } catch (err) {
      toast(err instanceof Error ? err.message : "加载用户列表失败", "err");
    } finally {
      setBusy(false);
    }
  }, [token, user?.role, toast]);

  useEffect(() => {
    let alive = true;
    void (async () => {
      const st = await fetchRuntimeStatus();
      if (!alive) return;
      setDbmsOn(Boolean(st?.dbms?.enabled));
      setAllowPublicReg(Boolean(st?.dbms?.allow_public_registration));
    })();
    return () => {
      alive = false;
    };
  }, []);

  useEffect(() => {
    if (isAuthenticated && user?.role === "admin" && token) {
      void loadUsers();
    }
  }, [isAuthenticated, user?.role, token, loadUsers]);

  const handleLocalLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginErr("");
    setBusy(true);
    try {
      await login(username, password);
      setPassword("");
      toast("已登录 DBMS", "ok");
    } catch (err) {
      setLoginErr(err instanceof Error ? err.message : "登录失败");
    } finally {
      setBusy(false);
    }
  };

  const handlePublicRegister = async (e: React.FormEvent) => {
    e.preventDefault();
    setRegErr("");
    setBusy(true);
    try {
      await dbmsPublicRegister({ username: regUser.trim(), password: regPass });
      setRegPass("");
      setRegUser("");
      toast("注册成功，请登录", "ok");
    } catch (err) {
      setRegErr(err instanceof Error ? err.message : "注册失败");
    } finally {
      setBusy(false);
    }
  };

  const handleChangePw = async (e: React.FormEvent) => {
    e.preventDefault();
    setPwErr("");
    setPwOk("");
    if (!token) return;
    if (newPw !== confirmPw) {
      setPwErr("两次输入的新密码不一致");
      return;
    }
    if (newPw.length < 6) {
      setPwErr("新密码至少 6 位");
      return;
    }
    setBusy(true);
    try {
      await dbmsChangePassword(oldPw, newPw, token);
      setPwOk("密码已更新");
      setOldPw("");
      setNewPw("");
      setConfirmPw("");
      toast("密码已更新", "ok");
    } catch (err) {
      setPwErr(err instanceof Error ? err.message : "修改失败");
    } finally {
      setBusy(false);
    }
  };

  const loadLogs = async () => {
    if (!token) return;
    setBusy(true);
    try {
      const data = await dbmsFetchLoginLogs(1, 30, token);
      setLogs(data.items);
      setShowLogs(true);
    } catch (err) {
      toast(err instanceof Error ? err.message : "加载审计失败", "err");
    } finally {
      setBusy(false);
    }
  };

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setBusy(true);
    try {
      await dbmsCreateUser(token, {
        username: newName.trim(),
        password: newPass,
        role: newRole,
        status: newStatus,
      });
      setNewName("");
      setNewPass("");
      setNewRole("user");
      setNewStatus("active");
      toast("用户已创建", "ok");
      await loadUsers();
    } catch (err) {
      toast(err instanceof Error ? err.message : "创建失败", "err");
    } finally {
      setBusy(false);
    }
  };

  const toggleUserStatus = async (u: DbmsUserRecord) => {
    if (!token) return;
    const next = u.status === "active" ? "disabled" : "active";
    setBusy(true);
    try {
      await dbmsSetUserStatus(token, u.username, next);
      toast(next === "disabled" ? "已禁用" : "已启用", "ok");
      await loadUsers();
    } catch (err) {
      toast(err instanceof Error ? err.message : "操作失败", "err");
    } finally {
      setBusy(false);
    }
  };

  if (dbmsOn === false) {
    return (
      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-lg font-semibold text-ink dark:text-white">账号与安全（DBMS）</h2>
        <p className="mt-2 text-sm text-ink-muted">
          当前服务端未启用 DBMS（<code className="text-xs">UNIFLO_DBMS__ENABLED</code>
          ）。无需登录；启用并迁移数据库后此处可用。
        </p>
      </section>
    );
  }

  if (dbmsOn === null) {
    return (
      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <p className="text-sm text-ink-muted">正在检测 DBMS 状态…</p>
      </section>
    );
  }

  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
        <h2 className="text-lg font-semibold text-ink dark:text-white">账号与安全（DBMS）</h2>
        <p className="mt-1 text-sm text-ink-muted">
          登录、改密；管理员可管理用户。开放自助注册需在服务端设置{" "}
          <code className="text-xs">allowPublicRegistration</code>（环境变量{" "}
          <code className="text-xs">UNIFLO_DBMS__ALLOW_PUBLIC_REGISTRATION</code>）。
        </p>

        {!isAuthenticated ? (
          <div className="mt-6 space-y-8">
            <form className="max-w-md space-y-4" onSubmit={handleLocalLogin}>
              <h3 className="text-sm font-semibold text-ink dark:text-white">登录</h3>
              <div>
                <label className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">用户名</label>
                <input
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
                  autoComplete="username"
                />
              </div>
              <div>
                <label className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">密码</label>
                <input
                  type="password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
                  autoComplete="current-password"
                />
              </div>
              {loginErr ? <p className="text-sm text-warn">{loginErr}</p> : null}
              <button
                type="submit"
                disabled={busy}
                className="rounded-xl bg-brand px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
              >
                登录
              </button>
              <Link
                to="/register"
                className="mt-3 block w-full max-w-md rounded-xl border-2 border-brand bg-brand/5 py-2.5 text-center text-sm font-semibold text-brand hover:bg-brand/10 dark:bg-brand/10 dark:hover:bg-brand/20"
              >
                注册新账号（独立页面，可填邮箱）
              </Link>
            </form>

            {allowPublicReg ? (
              <form className="max-w-md space-y-4 border-t border-surface-border pt-8" onSubmit={handlePublicRegister}>
                <h3 className="text-sm font-semibold text-ink dark:text-white">自助注册（普通用户）</h3>
                <p className="text-xs text-ink-muted">用户名仅字母、数字、下划线，1～64 位；密码至少 6 位。</p>
                <div>
                  <label className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">用户名</label>
                  <input
                    value={regUser}
                    onChange={(e) => setRegUser(e.target.value)}
                    className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
                    autoComplete="username"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">密码</label>
                  <input
                    type="password"
                    value={regPass}
                    onChange={(e) => setRegPass(e.target.value)}
                    className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
                    autoComplete="new-password"
                  />
                </div>
                {regErr ? <p className="text-sm text-warn">{regErr}</p> : null}
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-xl border border-brand bg-brand/10 px-4 py-2 text-sm font-medium text-brand disabled:opacity-50"
                >
                  注册
                </button>
              </form>
            ) : null}
          </div>
        ) : (
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <p className="text-sm text-ink-muted">
              已登录：<span className="font-medium text-ink dark:text-white">{user?.username}</span>（
              {user?.role}）
            </p>
            <button
              type="button"
              onClick={() => {
                void (async () => {
                  await logout();
                  toast("已退出 DBMS", "info");
                })();
              }}
              className="rounded-xl border border-surface-border px-3 py-1.5 text-sm hover:bg-surface-card"
            >
              退出登录
            </button>
          </div>
        )}
      </section>

      {isAuthenticated ? (
        <section className="rounded-2xl border border-surface-border bg-white p-5 dark:bg-ink">
          <h3 className="text-base font-semibold text-ink dark:text-white">修改密码</h3>
          <form className="mt-4 max-w-md space-y-3" onSubmit={handleChangePw}>
            <input
              type="password"
              placeholder="当前密码"
              value={oldPw}
              onChange={(e) => setOldPw(e.target.value)}
              className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
            />
            <input
              type="password"
              placeholder="新密码（至少 6 位）"
              value={newPw}
              onChange={(e) => setNewPw(e.target.value)}
              className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
            />
            <input
              type="password"
              placeholder="确认新密码"
              value={confirmPw}
              onChange={(e) => setConfirmPw(e.target.value)}
              className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
            />
            {pwErr ? <p className="text-sm text-warn">{pwErr}</p> : null}
            {pwOk ? <p className="text-sm text-success">{pwOk}</p> : null}
            <button
              type="submit"
              disabled={busy}
              className="rounded-xl bg-brand px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
            >
              更新密码
            </button>
          </form>

          {user?.role === "admin" ? (
            <div className="mt-10 space-y-8 border-t border-surface-border pt-8">
              <div>
                <h3 className="text-base font-semibold text-ink dark:text-white">用户管理</h3>
                <p className="mt-1 text-xs text-ink-muted">
                  共 {usersTotal} 个账号。禁用后该用户无法登录；不能禁用自己，也不能禁用最后一个活跃管理员。
                </p>
                <div className="mt-3 overflow-x-auto rounded-xl border border-surface-border">
                  <table className="min-w-full text-left text-xs text-ink dark:text-slate-200">
                    <thead className="bg-surface-card text-ink-muted">
                      <tr>
                        <th className="px-2 py-2">用户名</th>
                        <th className="px-2 py-2">角色</th>
                        <th className="px-2 py-2">状态</th>
                        <th className="px-2 py-2">创建时间</th>
                        <th className="px-2 py-2">操作</th>
                      </tr>
                    </thead>
                    <tbody>
                      {users.map((u) => {
                        const self = u.username === user?.username;
                        return (
                          <tr key={u.user_id} className="border-t border-surface-border">
                            <td className="px-2 py-1.5 font-medium">{u.username}</td>
                            <td className="px-2 py-1.5">{u.role}</td>
                            <td className="px-2 py-1.5">{u.status}</td>
                            <td className="px-2 py-1.5 whitespace-nowrap">{u.created_at}</td>
                            <td className="px-2 py-1.5">
                              {u.status === "active" ? (
                                <button
                                  type="button"
                                  disabled={busy || self}
                                  title={self ? "不能禁用当前登录账号" : undefined}
                                  onClick={() => void toggleUserStatus(u)}
                                  className="text-warn hover:underline disabled:cursor-not-allowed disabled:opacity-40"
                                >
                                  禁用
                                </button>
                              ) : (
                                <button
                                  type="button"
                                  disabled={busy}
                                  onClick={() => void toggleUserStatus(u)}
                                  className="text-success hover:underline disabled:opacity-50"
                                >
                                  启用
                                </button>
                              )}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => void loadUsers()}
                  className="mt-2 text-xs text-brand hover:underline"
                >
                  刷新列表
                </button>
              </div>

              <div>
                <h3 className="text-base font-semibold text-ink dark:text-white">新建用户</h3>
                <form className="mt-3 max-w-md space-y-3" onSubmit={handleCreateUser}>
                  <input
                    placeholder="用户名（字母数字下划线）"
                    value={newName}
                    onChange={(e) => setNewName(e.target.value)}
                    className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
                  />
                  <input
                    type="password"
                    placeholder="初始密码（至少 6 位）"
                    value={newPass}
                    onChange={(e) => setNewPass(e.target.value)}
                    className="w-full rounded-xl border border-surface-border px-3 py-2 dark:bg-slate-900 dark:text-white"
                  />
                  <div className="flex flex-wrap gap-3 text-sm">
                    <label className="flex items-center gap-2 text-ink dark:text-slate-200">
                      角色
                      <select
                        value={newRole}
                        onChange={(e) => setNewRole(e.target.value as "user" | "admin")}
                        className="rounded-lg border border-surface-border bg-white px-2 py-1 dark:bg-slate-900 dark:text-white"
                      >
                        <option value="user">user</option>
                        <option value="admin">admin</option>
                      </select>
                    </label>
                    <label className="flex items-center gap-2 text-ink dark:text-slate-200">
                      初始状态
                      <select
                        value={newStatus}
                        onChange={(e) => setNewStatus(e.target.value as "active" | "disabled")}
                        className="rounded-lg border border-surface-border bg-white px-2 py-1 dark:bg-slate-900 dark:text-white"
                      >
                        <option value="active">active</option>
                        <option value="disabled">disabled</option>
                      </select>
                    </label>
                  </div>
                  <button
                    type="submit"
                    disabled={busy}
                    className="rounded-xl bg-brand px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
                  >
                    创建
                  </button>
                </form>
              </div>

              <div>
                <button
                  type="button"
                  onClick={() => void loadLogs()}
                  disabled={busy}
                  className="text-sm font-medium text-brand hover:underline disabled:opacity-50"
                >
                  查看最近登录审计
                </button>
                {showLogs && logs.length > 0 ? (
                  <div className="mt-3 overflow-x-auto rounded-xl border border-surface-border">
                    <table className="min-w-full text-left text-xs text-ink dark:text-slate-200">
                      <thead className="bg-surface-card text-ink-muted">
                        <tr>
                          <th className="px-2 py-2">用户</th>
                          <th className="px-2 py-2">状态</th>
                          <th className="px-2 py-2">IP</th>
                          <th className="px-2 py-2">时间</th>
                        </tr>
                      </thead>
                      <tbody>
                        {logs.map((log) => (
                          <tr key={log.log_id} className="border-t border-surface-border">
                            <td className="px-2 py-1.5">{log.username}</td>
                            <td className="px-2 py-1.5">{log.login_status}</td>
                            <td className="px-2 py-1.5">{log.ip_address ?? "—"}</td>
                            <td className="px-2 py-1.5 whitespace-nowrap">{log.login_time}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : null}
              </div>
            </div>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
