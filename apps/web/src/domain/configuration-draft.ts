import { geometryPlanParameterImpact } from "@case-studio/shared";
import { contractIdentity } from "@case-studio/shared/request-identity";
import type { EngineeringIndex, Selection } from "./engineering";
import type { DraftField } from "@case-studio/shared/draft-fields";
export * from "@case-studio/shared/draft-policy";

export async function draftRequestIdentity(request: object) {
  const bytes = new TextEncoder().encode(contractIdentity(request));
  const digest = await crypto.subtle.digest("SHA-256", bytes);
  return Array.from(new Uint8Array(digest), (byte) => byte.toString(16).padStart(2, "0")).join("");
}

export function draftImpact(index: EngineeringIndex, field: DraftField) {
  const ids = [field.id, ...field.referenceIds];
  const impact = geometryPlanParameterImpact(index.plan, ids);
  const related = (
    selections: Selection[],
    direction: "incoming" | "outgoing",
    kind: "valueSource" | "checkParameter" | "checkComponent" | "checkMeasurement",
  ) =>
    selections.flatMap((selection) =>
      index.related(selection, direction, kind).map(({ id }) => id),
    );
  const parameters = impact.parameterIds.map((id) => ({ kind: "parameter" as const, id }));
  const components = impact.componentIds.map((id) => ({ kind: "component" as const, id }));
  const directFindings = [
    ...new Set([
      ...related(parameters, "incoming", "checkParameter"),
      ...related(components, "incoming", "checkComponent"),
    ]),
  ];
  return {
    parameters: impact.parameterIds.filter((id) => !ids.includes(id)),
    components: impact.componentIds,
    findings: directFindings,
    measurements: [
      ...new Set([
        ...related(parameters, "outgoing", "valueSource"),
        ...related(
          directFindings.map((id) => ({ kind: "finding", id })),
          "outgoing",
          "checkMeasurement",
        ),
      ]),
    ],
  };
}
