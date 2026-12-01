import { existsSync } from "node:fs";
import { spawnSync } from "node:child_process";
import { delimiter, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const targets = {
  contracts: ["-m", "unittest", "discover", "-s", "tests/contracts_python", "-v"],
  legacy: ["-m", "unittest", "discover", "-s", "tests", "-v"],
  reference: ["cad-engine/reference_library.py"],
  geometry: ["-S", "-m", "unittest", "discover", "-s", "tests/geometry_python", "-v"],
  parity: ["-S", "tests/geometry_python/parity_cases.py"],
  body: ["cad-engine/case_body_library.py"],
  caseGeometry: ["-S", "-m", "unittest", "discover", "-s", "tests/case_geometry_python", "-v"],
  bodyParity: ["-S", "tests/case_geometry_python/parity_cases.py"],
  camera: ["cad-engine/camera_library.py"],
  cameraGeometry: ["-S", "-m", "unittest", "discover", "-s", "tests/camera_geometry_python", "-v"],
  cameraParity: ["-S", "tests/camera_geometry_python/parity_report.py"],
  frame: ["cad-engine/camera_library.py", "--frame"],
  frameGeometry: ["-S", "-m", "unittest", "discover", "-s", "tests/frame_geometry_python", "-v"],
  frameParity: ["-S", "tests/frame_geometry_python/frame_parity.py"],
  frameScenarios: ["-S", "tests/frame_geometry_python/frame_scenarios.py"],
  engineering: ["cad-engine/engineering_library.py"],
  engineeringGeometry: ["-S", "-m", "unittest", "discover", "-s", "tests/engineering_python", "-v"],
  engineeringParity: ["-S", "tests/engineering_python/parity.py"],
  engineeringScenarios: ["tests/engineering_python/scenarios.py"],
  geometryPlan: ["-m", "geometry_plan"],
  fusionBridge: ["-B", "-m", "unittest", "discover", "-s", "tests/fusion_bridge_python", "-v"],
  geometryPlanTests: ["-m", "unittest", "discover", "-s", "tests/geometry_plan_python", "-v"],
  geometryPlanScenarios: ["tests/geometry_plan_python/scenarios.py"],
  engineeringRegression: ["-S", "tests/engineering_python/regression_d.py"],
};
const selected = process.argv[2];
if (!Object.hasOwn(targets, selected))
  throw new Error(`Select one of ${Object.keys(targets).join(", ")}.`);
const windows = process.platform === "win32";
const local = join(root, windows ? ".venv/Scripts/python.exe" : ".venv/bin/python");
const python = process.env.PYTHON ?? (existsSync(local) ? local : windows ? "python" : "python3");
const run = spawnSync(python, [...targets[selected], ...process.argv.slice(3)], {
  cwd: root,
  env:
    selected === "geometryPlan"
      ? {
          ...process.env,
          PYTHONPATH: [join(root, "cad-engine"), process.env.PYTHONPATH]
            .filter(Boolean)
            .join(delimiter),
        }
      : process.env,
  encoding: "utf8",
  stdio: "inherit",
});
if (run.error) throw run.error;
process.exitCode = run.status ?? 1;
