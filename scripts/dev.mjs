import { spawn } from "node:child_process";
import { fileURLToPath } from "node:url";

const root = new URL("../", import.meta.url);
const definitions = [
  ["API", "apps/api/dist/server.js"],
  ["Vite", "node_modules/vite/bin/vite.js", "apps/web"],
];
const processes = new Set();
let stopping = false;
const env = {
  ...process.env,
  CASE_STUDIO_WEB_PORT: process.env.CASE_STUDIO_WEB_PORT ?? "5174",
  VITE_CASE_STUDIO_MODE: "local",
};

function stop(code, signal = "SIGTERM") {
  if (stopping) return;
  stopping = true;
  process.exitCode = code;
  for (const child of processes) child.kill(signal);
  const cleanup = setTimeout(() => {
    for (const child of processes) child.kill("SIGKILL");
  }, 4000);
  cleanup.unref();
}

process.on("SIGINT", () => stop(0, "SIGINT"));
process.on("SIGTERM", () => stop(0));
for (const [name, entry, ...args] of definitions) {
  const child = spawn(
    process.execPath,
    ["--enable-source-maps", fileURLToPath(new URL(entry, root)), ...args],
    { cwd: root, env, stdio: "inherit", shell: false },
  );
  processes.add(child);
  child.on("error", (error) => {
    process.stderr.write(`${name} failed to start: ${error.message}\n`);
    stop(1);
  });
  child.on("close", (code) => {
    processes.delete(child);
    if (!stopping) {
      process.stderr.write(`${name} exited. Stopping the local workspace.\n`);
      stop(code || 1);
    }
  });
}
