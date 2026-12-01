import { existsSync } from "node:fs";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

export const projectRoot = fileURLToPath(new URL("../../../", import.meta.url));
export const loopback = "127.0.0.1";

function integer(name: string, fallback: number, min: number, max: number) {
  const raw = process.env[name];
  if (raw === undefined) return fallback;
  const value = Number(raw);
  if (!/^\d+$/.test(raw) || !Number.isSafeInteger(value) || value < min || value > max)
    throw new Error(`${name} must be an integer from ${min} to ${max}.`);
  return value;
}

export function readConfig() {
  const port = integer("CASE_STUDIO_API_PORT", 4317, 1024, 65535);
  const webPort = integer("CASE_STUDIO_WEB_PORT", 5173, 1024, 65535);
  const windows = process.platform === "win32";
  const local = join(projectRoot, windows ? ".venv/Scripts/python.exe" : ".venv/bin/python");
  return {
    port,
    // Ports and Python live in the operator environment. Browser payloads supply neither.
    python:
      process.env.CASE_STUDIO_PYTHON ??
      process.env.PYTHON ??
      (existsSync(local) ? local : windows ? "python" : "python3"),
    pythonTimeoutMs: integer("CASE_STUDIO_PYTHON_TIMEOUT_MS", 90000, 100, 600000),
    requestBytes: 64 * 1024,
    resultBytes: 4 * 1024 * 1024,
    queueCapacity: 4,
    recordCapacity: 24,
    retainedBytes: 12 * 1024 * 1024,
    retentionMs: 15 * 60 * 1000,
    actionsPerMinute: 20,
    allowedOrigins: new Set([
      `http://${loopback}:${webPort}`,
      `http://localhost:${webPort}`,
      `http://${loopback}:${port}`,
      `http://localhost:${port}`,
    ]),
    allowedHosts: new Set([`${loopback}:${port}`, `localhost:${port}`]),
  };
}

export type ApiConfig = ReturnType<typeof readConfig>;
