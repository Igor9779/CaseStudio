import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const targets = {
  contracts: ["-m", "unittest", "discover", "-s", "tests/contracts_python", "-v"],
  legacy: ["-m", "unittest", "discover", "-s", "tests", "-v"],
  reference: ["cad-engine/reference_library.py"],
};
const selected = process.argv[2];
if (!Object.hasOwn(targets, selected)) throw new Error("Select contracts, legacy or reference.");
const windows = process.platform === "win32";
const local = join(root, windows ? ".venv/Scripts/python.exe" : ".venv/bin/python");
const python = process.env.PYTHON ?? (existsSync(local) ? local : windows ? "python" : "python3");
const run = spawnSync(python, targets[selected], {
  cwd: root,
  encoding: "utf8",
  stdio: "inherit",
});
if (run.error) throw run.error;
process.exitCode = run.status ?? 1;
