import path from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  /** 与仓库根目录 `.env` 共用（在 web/ 下执行 npm 时也能读到 `VITE_API_PROXY_TARGET`） */
  const envDir = path.resolve(__dirname, "..");
  const env = loadEnv(mode, envDir, "");
  const target = env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8900";

  return {
    envDir,
    plugins: [react()],
    resolve: {
      alias: { "@": path.resolve(__dirname, "src") },
    },
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: {
        // LLM 非流式请求可能接近 120s，避免开发时代理提前断连导致浏览器一直挂起
        "/v1": {
          target,
          changeOrigin: true,
          timeout: 180_000,
          proxyTimeout: 180_000,
        },
        "/api": { target, changeOrigin: true, timeout: 60_000, proxyTimeout: 60_000 },
        "/health": { target, changeOrigin: true },
      },
    },
  };
});
