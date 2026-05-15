import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "@/context/AuthContext";

export function Login() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const from = (location.state as { from?: string } | null)?.from;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(username, password);
      navigate(from && from !== "/login" ? from : "/", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "登录失败");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex min-h-full flex-col items-center justify-center bg-surface-page px-4 py-12">
      <div className="w-full max-w-md space-y-6 rounded-2xl border border-surface-border bg-white p-8 dark:bg-ink">
        <h1 className="text-center text-xl font-semibold text-ink dark:text-white">DBMS 登录</h1>
        <p className="text-center text-sm text-ink-muted">
          使用 PostgreSQL 中配置的管理员账号登录（开发默认见文档）。
        </p>
        {error ? (
          <div className="rounded-xl border border-warn/40 bg-warn/10 px-3 py-2 text-sm text-ink">{error}</div>
        ) : null}
        <form className="space-y-4" onSubmit={handleSubmit}>
          <div>
            <label htmlFor="dbms-user" className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">
              用户名
            </label>
            <input
              id="dbms-user"
              name="username"
              type="text"
              autoComplete="username"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink outline-none ring-brand/30 focus:ring-2 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <div>
            <label htmlFor="dbms-pass" className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">
              密码
            </label>
            <input
              id="dbms-pass"
              name="password"
              type="password"
              autoComplete="current-password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink outline-none ring-brand/30 focus:ring-2 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-xl bg-brand px-4 py-2.5 text-sm font-medium text-white hover:opacity-95 disabled:opacity-50"
          >
            {loading ? "登录中…" : "登录"}
          </button>
        </form>

        <div className="space-y-3">
          <Link
            to="/register"
            className="block w-full rounded-xl border-2 border-brand bg-brand/5 py-3 text-center text-sm font-semibold text-brand shadow-sm transition hover:bg-brand/10 dark:bg-brand/10 dark:hover:bg-brand/20"
          >
            注册新账号
          </Link>
          <p className="text-center text-sm text-ink dark:text-slate-300">
            <Link to="/register" className="font-medium text-brand underline-offset-2 hover:underline">
              没有账号？去注册页填写邮箱等
            </Link>
          </p>
          <p className="text-center text-sm text-ink-muted">
            <Link to="/chat" className="text-brand hover:underline">
              返回对话
            </Link>
          </p>
        </div>
      </div>
    </div>
  );
}
