import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { dirname, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const frontendRoot = dirname(fileURLToPath(import.meta.url));
const moduleRoot = resolve(frontendRoot, "../modules/frontend_client/web");

export default defineConfig({
  root: moduleRoot,
  plugins: [react()],
  resolve: {
    alias: {
      react: resolve(frontendRoot, "node_modules/react"),
      "react-dom": resolve(frontendRoot, "node_modules/react-dom"),
      "react/jsx-runtime": resolve(frontendRoot, "node_modules/react/jsx-runtime.js")
    }
  },
  server: {
    port: 3000,
    strictPort: true
  },
  build: {
    outDir: resolve(moduleRoot, "dist")
  }
});
