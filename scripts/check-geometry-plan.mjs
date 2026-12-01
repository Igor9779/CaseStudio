import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { validateContract } from "@case-studio/config-schema";
import { canonicalGeometryText, geometryPlanReference } from "@case-studio/shared";

if (process.argv.length < 3) throw new Error("Provide at least one GeometryPlan JSON file.");
for (const filename of process.argv.slice(2)) {
  const value = JSON.parse(await readFile(filename, "utf8"));
  const checked = validateContract("GeometryPlan", value);
  if (!checked.ok) throw new Error(JSON.stringify(checked.issues[0]));
  const plan = checked.value;
  const { resultSha256, ...identity } = plan.identity;
  const hash = createHash("sha256")
    .update(canonicalGeometryText({ ...plan, identity }))
    .digest("hex");
  if (hash !== resultSha256) throw new Error(`Result SHA-256 mismatch in ${filename}.`);
  process.stdout.write(JSON.stringify(geometryPlanReference(plan)) + "\n");
}
