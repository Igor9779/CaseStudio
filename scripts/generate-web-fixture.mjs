import { spawnSync } from "node:child_process";
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../", import.meta.url));
const runner = fileURLToPath(new URL("./python-tests.mjs", import.meta.url));
function cli(args, input) {
  const run = spawnSync(process.execPath, [runner, "geometryPlan", ...args], {
    cwd: root,
    encoding: "utf8",
    input,
    maxBuffer: 8 * 1024 * 1024,
  });
  if (run.error) throw run.error;
  if (run.status !== 0) throw new Error(run.stderr);
  return JSON.parse(run.stdout);
}
const { referenceRequest } = cli(["--describe"]);
const plan = cli(["-"], JSON.stringify(referenceRequest));
const keepout = plan.validation.records.find(
  ({ result }) => result.checkId === "keepout.dielectricThickness",
);
if (
  plan.readiness.calculation !== "complete" ||
  plan.provenance.drawing.status !== "verified" ||
  keepout?.result.status !== "fail" ||
  keepout?.result.policyOutcome !== "allowedExperimental"
) {
  throw new Error(
    "The reference fixture must contain the verified drawing and exact archived Keepout 2 finding.",
  );
}
const destination = new URL("../apps/web/src/services/fixtures/iphone16-v64.json", import.meta.url);
writeFileSync(destination, JSON.stringify(plan) + "\n");
process.stdout.write(JSON.stringify(plan.identity) + "\n");
