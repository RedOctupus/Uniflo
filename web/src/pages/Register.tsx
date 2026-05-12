import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import { dbmsPublicRegister, fetchRuntimeStatus } from "@/lib/api";

export function Register() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [nickname, setNickname] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [allowed, setAllowed] = useState<boolean | null>(null);
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    void (async () => {
      const st = await fetchRuntimeStatus();
      if (!alive) return;
      setAllowed(Boolean(st?.dbms?.allow_public_registration));
    })();
    return () => {
      alive = false;
    };
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await dbmsPublicRegister({
        username: username.trim(),
        password,
        email: email.trim() || undefined,
        nickname: nickname.trim() || undefined,
      });
      navigate("/login", { replace: true });
    } catch (err) {
      setError(err instanceof Error ? err.message : "注册失败");
    } finally {
      setLoading(false);
    }
  };

  if (allowed === false) {
    return (
      <div className="flex min-h-full flex-col items-center justify-center bg-surface-page px-4 py-12">
        <div className="w-full max-w-md space-y-4 rounded-2xl border border-surface-border bg-white p-8 dark:bg-ink">
          <h1 className="text-center text-xl font-semibold text-ink dark:text-white">未开放注册</h1>
          <p className="text-sm text-ink-muted">
            服务端未开启自助注册。请在运行 <code className="text-ink">uniflo serve</code> 的环境里设置：
          </p>
          <pre className="overflow-x-auto rounded-xl bg-surface-card p-3 text-xs text-ink dark:text-slate-200">
            UNIFLO_DBMS__ALLOW_PUBLIC_REGISTRATION=true
          </pre>
          <p className="text-sm text-ink-muted">
            若使用项目根目录 <code className="text-ink">.env</code>，修改后需<strong>重启</strong>{" "}
            <code className="text-ink">uniflo serve</code>；或使用 <code className="text-ink">config.json</code> 中{" "}
            <code className="text-ink">dbms.allowPublicRegistration: true</code>。
          </p>
          <p className="text-center text-sm">
            <Link to="/login" className="text-brand hover:underline">
              返回登录
            </Link>
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="flex min-h-full flex-col items-center justify-center bg-surface-page px-4 py-12">
      <div className="w-full max-w-md space-y-6 rounded-2xl border border-surface-border bg-white p-8 dark:bg-ink">
        <h1 className="text-center text-xl font-semibold text-ink dark:text-white">注册账号</h1>
        {error ? (
          <div className="rounded-xl border border-warn/40 bg-warn/10 px-3 py-2 text-sm text-ink">{error}</div>
        ) : null}
        <form className="space-y-4" onSubmit={handleSubmit}>
          <div>
            <label htmlFor="reg-user" className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">
              用户名
            </label>
            <input
              id="reg-user"
              required
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              className="w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink outline-none ring-brand/30 focus:ring-2 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <div>
            <label htmlFor="reg-email" className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">
              邮箱（可选）
            </label>
            <input
              id="reg-email"
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink outline-none ring-brand/30 focus:ring-2 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <div>
            <label htmlFor="reg-nick" className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">
              昵称（可选）
            </label>
            <input
              id="reg-nick"
              value={nickname}
              onChange={(e) => setNickname(e.target.value)}
              className="w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink outline-none ring-brand/30 focus:ring-2 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <div>
            <label htmlFor="reg-pass" className="mb-1 block text-sm font-medium text-ink dark:text-slate-200">
              密码（至少 6 位）
            </label>
            <input
              id="reg-pass"
              type="password"
              required
              minLength={6}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="w-full rounded-xl border border-surface-border bg-white px-3 py-2 text-ink outline-none ring-brand/30 focus:ring-2 dark:bg-slate-900 dark:text-white"
            />
          </div>
          <button
            type="submit"
            disabled={loading || allowed === null}
            className="w-full rounded-xl bg-brand px-4 py-2.5 text-sm font-medium text-white hover:opacity-95 disabled:opacity-50"
          >
            {loading ? "提交中…" : "注册"}
          </button>
        </form>
        <p className="text-center text-sm">
          <Link to="/login" className="text-brand hover:underline">
            已有账号？去登录
          </Link>
        </p>
      </div>
    </div>
  );
}
