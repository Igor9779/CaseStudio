import type { GeometryPlan, GeometryPlanRef } from "@case-studio/config-schema";

/** Use the actual calculated configuration and its catalogue-derived dependency edges. */
export function geometryPlanParameterImpact(
  plan: Pick<GeometryPlan, "resolvedConfiguration">,
  changedIds: readonly string[],
) {
  const values = plan.resolvedConfiguration?.values ?? {};
  const impacted = new Set(changedIds.filter((id) => Object.hasOwn(values, id)));
  let previousSize = 0;
  while (previousSize !== impacted.size) {
    previousSize = impacted.size;
    for (const [id, row] of Object.entries(values)) {
      if (row.dependencies.some((dependency) => impacted.has(dependency))) impacted.add(id);
    }
  }
  const components = new Set<string>();
  const stages = new Set<string>();
  for (const id of impacted) {
    const row = values[id]!;
    for (const component of row.affectedComponents) components.add(component);
    for (const stage of row.affectedStages) stages.add(stage);
  }
  return {
    parameterIds: [...impacted].sort(),
    componentIds: [...components].sort(),
    stages: [...stages].sort(),
  };
}

/** The digest still needs verification at the trust boundary before executing any operations. */
export function geometryPlanReference(
  plan: Pick<GeometryPlan, "schemaVersion" | "engineVersion" | "identity">,
): GeometryPlanRef {
  return {
    schemaVersion: plan.schemaVersion,
    engineVersion: plan.engineVersion,
    inputSha256: plan.identity.inputSha256,
    resultSha256: plan.identity.resultSha256,
  };
}
