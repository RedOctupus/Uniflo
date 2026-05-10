import concurrently from "concurrently";
import { createServer } from "net";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const webRoot = path.join(__dirname, "..");
const repoRoot = path.join(webRoot, "..");
const accelRoot = path.join(repoRoot, "accel-proxy");

/** @param {string} host @param {number} port */
function tryBindPort(host, port) {
  return new Promise((resolve, reject) => {
    const srv = createServer();
    srv.once("error", (err) => {
      if (/** @type {NodeJS.ErrnoException} */ (err).code === "EADDRINUSE") {
        resolve(null);
      } else {
        reject(err);
      }
    });
    srv.listen({ host, port }, () => {
      srv.close(() => resolve(port));
    });
  });
}

/** @param {string} host @param {number} start @param {number} max */
async function findFreePort(host, start, max) {
  for (let p = start; p <= max; p++) {
    const ok = await tryBindPort(host, p);
    if (ok !== null) return ok;
  }
  throw new Error(`No free TCP port on ${host} in range ${start}-${max}`);
}

const withAccel = process.argv.includes("--accel");
const host = process.env.UNIFLO_HOST || "127.0.0.1";
const startPort = Number.parseInt(process.env.UNIFLO_PORT || "8900", 10);
const port = await findFreePort(host, startPort, startPort + 30);

if (port !== startPort) {
  console.warn(
    `[dev:all] Port ${startPort} is already in use; using ${port}. Vite proxy targets http://${host}:${port}.`
  );
}

const viteEnv = { VITE_API_PROXY_TARGET: `http://${host}:${port}` };

const apiCmd = `cd "${repoRoot}" && python3 -m uniflo serve --host ${host} --port ${port}`;

const cmds = withAccel
  ? [
      { command: apiCmd, name: "uniflo" },
      {
        command: `cd "${accelRoot}" && python3 -m uvicorn app:app --host 127.0.0.1 --port 8001`,
        name: "accel",
      },
      { command: "npx vite", name: "vite", env: viteEnv },
    ]
  : [
      { command: apiCmd, name: "api" },
      { command: "npx vite", name: "vite", env: viteEnv },
    ];

const prefixColors = withAccel ? ["blue", "green", "magenta"] : ["blue", "magenta"];

const { result } = concurrently(cmds, {
  cwd: webRoot,
  prefixColors,
  killOthersOn: ["success", "failure"],
});

try {
  await result;
} catch {
  process.exit(1);
}
