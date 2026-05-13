/// <reference types="vitest" />
import path from "node:path";
import { defineConfig, loadEnv } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig(({ mode }) => {
  /** 与仓库根目录 `.env` 共用（在 web/ 下执行 npm 时也能读到 `VITE_API_PROXY_TARGET`） */
  const envDir = path.resolve(__dirname, "..");
  const env = loadEnv(mode, envDir, "");
  /** 默认直连 uniflo serve；加速层见 .env.development 中 VITE_API_PROXY_TARGET=http://127.0.0.1:8001 */
  const target = env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8900";

  return {
    envDir,
    plugins: [react()],
    test: {
      environment: "jsdom",
      globals: true,
    },
    resolve: {
      alias: { "@": path.resolve(__dirname, "src") },
    },
    server: {
      host: "127.0.0.1",
      port: 5173,
      proxy: {
        // /v1 含 SSE 流式 chat/completions：代理默认 180s 会中途掐断，浏览器报 AbortError / Fetch is aborted
        // 与 accel-proxy ACCEL_SOCK_READ_STREAM_S（默认 300s）及长对话对齐，设为一小时量级
        "/v1": {
          target,
          changeOrigin: true,
          timeout: 3_600_000,
          proxyTimeout: 3_600_000,
          // Vite 走 node-http-proxy 时可能缓冲 SSE，导致浏览器长时间收不到首包、界面卡在「等待」
          configure: (proxy) => {
            proxy.on("proxyRes", (proxyRes, req, res) => {
              const ct = String(proxyRes.headers["content-type"] || "");
              const accept = String(req.headers.accept || "");
              if (ct.includes("text/event-stream") || accept.includes("text/event-stream")) {
                res.setHeader("X-Accel-Buffering", "no");
                res.setHeader("Cache-Control", "no-cache, no-transform");
              }
            });
            proxy.on("error", (err, _req, res) => {
              if ((err as NodeJS.ErrnoException).code === "ECONNREFUSED") return;
              if ("writeHead" in res) (res as import("http").ServerResponse).writeHead(502);
              res.end();
            });
          },
        },
        "/api": {
          target,
          changeOrigin: true,
          ws: true,
          timeout: 600_000,
          proxyTimeout: 600_000,
          configure: (proxy) => {
            proxy.on("proxyRes", (proxyRes, req, res) => {
              const ct = String(proxyRes.headers["content-type"] || "");
              if (ct.includes("text/event-stream")) {
                res.setHeader("X-Accel-Buffering", "no");
                res.setHeader("Cache-Control", "no-cache, no-transform");
              }
            });
            // Backend may not be ready yet when Vite starts; suppress noisy
            // ECONNREFUSED logs during the brief startup window.
            proxy.on("error", (err, _req, res) => {
              if ((err as NodeJS.ErrnoException).code === "ECONNREFUSED") return;
              if ("writeHead" in res) (res as import("http").ServerResponse).writeHead(502);
              res.end();
            });
          },
        },
        "/health": {
          target,
          changeOrigin: true,
          timeout: 30_000,
          proxyTimeout: 30_000,
          configure: (proxy) => {
            proxy.on("error", (err) => {
              if ((err as NodeJS.ErrnoException).code === "ECONNREFUSED") return;
            });
          },
        },
      },
    },
  };
});
