import { validateContract } from "@case-studio/config-schema";
import type { GeometryCalculationRequest, JsonValue } from "@case-studio/config-schema";
import {
  evaluateCondition,
  geometryPlanParameterImpact,
  isParameterVisible,
  validateParameterValue,
} from "@case-studio/shared";
import type { EngineeringIndex, Selection } from "./engineering";
import { contractIdentity } from "../services/reference-fixture";
import type { ReferenceLibrary } from "../services/calculation";
import { draftFields, getDraftParts, manualOpeningSeed } from "./draft-fields";
import type { DraftField, DraftPart, DraftValues, InputRule } from "./draft-fields";

export interface DraftPolicy {
  fields: ReadonlyMap<string, DraftField>;
  referenceSha: string;
  referenceValues: DraftValues;
  request: GeometryCalculationRequest;
}

export type DraftIssue = {
  layer: "format" | "type" | "permission" | "constraint" | "applicability";
  message: string;
  id: string;
};
type Checked<T> = { ok: true; value: T } | { ok: false; issue: DraftIssue };

const failure = (layer: DraftIssue["layer"], message: string, id = "") => ({
  ok: false as const,
  issue: { layer, message, id },
});
const success = <T>(value: T) => ({ ok: true as const, value });
const asObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);

const equal = (a: JsonValue | undefined, b: JsonValue | undefined) =>
  a === b ||
  (typeof a === "object" &&
    typeof b === "object" &&
    contractIdentity({ value: a }) === contractIdentity({ value: b }));

export function createDraftPolicy(library: ReferenceLibrary, index: EngineeringIndex): DraftPolicy {
  const { profileRef, templateRef, catalogRef, type, schemaVersion } = library.configuration;
  return {
    fields: draftFields(index),
    referenceSha: index.plan.input.configurationSha256,
    referenceValues: Object.fromEntries(
      [...index.parameters].flatMap(([id, entry]) =>
        entry.resolved?.value === undefined ? [] : [[id, entry.resolved.value]],
      ),
    ),
    request: {
      type: "GeometryCalculationRequest",
      schemaVersion: library.request.schemaVersion,
      configuration: structuredClone({
        profileRef,
        templateRef,
        catalogRef,
        type,
        schemaVersion,
        overrides: {},
      }),
      calculationPolicy: { mode: "engineering", trialInputs: {} },
      validationPolicy: structuredClone(library.request.validationPolicy),
      exportIntent: [],
    },
  };
}

export function canEdit(field: DraftField, policy: DraftPolicy, draft: DraftValues): string | null {
  const combined = { ...policy.referenceValues, ...draft };
  if (
    field.definition &&
    (!isParameterVisible(field.definition, combined) ||
      (field.definition.availableWhen &&
        !evaluateCondition(field.definition.availableWhen, combined)) ||
      (field.definition.requires && !evaluateCondition(field.definition.requires, combined)))
  )
    return "The parameter’s catalog conditions are unmet.";

  if (field.requires) {
    const { id, values, message } = field.requires;
    const prerequisite = policy.fields.get(id);
    if (prerequisite) {
      const parent = canEdit(prerequisite, policy, draft);
      if (parent) return parent;
    }
    if (!values.some((value) => equal(value, combined[id]))) return message;
  }
  return null;
}

export function parseDraftText(text: string, rule: InputRule, id: string): Checked<JsonValue> {
  if (rule.dataType === "string") return checkScalar(text, rule, id);
  const trimmed = text.trim();
  if (!/^[+-]?(?:\d+(?:[.,]\d*)?|[.,]\d+)(?:e[+-]?\d+)?$/i.test(trimmed))
    return failure("format", "Enter a number with a decimal point or comma.", id);
  return checkScalar(Number(trimmed.replace(",", ".")), rule, id);
}

function checkScalar(value: unknown, rule: InputRule, id: string): Checked<JsonValue> {
  if (typeof value !== "number" && typeof value !== "boolean" && typeof value !== "string")
    return failure("type", "Expected a scalar input.", id);
  const issue = validateParameterValue(rule, value, id);
  if (issue)
    return failure(issue.code === "parameter.type" ? "type" : "constraint", issue.message, id);
  if (typeof value === "number") {
    // The Python resolver's numeric wire format. Engineering constraints run in Python.
    if (Math.abs(value) > 10000)
      return failure("constraint", "The resolver accepts numbers from −10000 to 10000.", id);
    if (rule.constraint === "positive" && value <= 0)
      return failure("constraint", "Enter a positive value.", id);
    if (rule.constraint === "nonnegative" && value < 0)
      return failure("constraint", "Enter zero or a positive value.", id);
    return success(Object.is(value, -0) ? 0 : value);
  }
  return success(value);
}

export function partValue(parent: JsonValue, part: DraftPart): JsonValue {
  let value = parent;
  for (const key of part.path) {
    if (!asObject(value) || !Object.hasOwn(value, key)) return part.original;
    value = (value as Record<string, JsonValue>)[key] ?? part.original;
  }
  return value;
}

function checkedShape(
  raw: unknown,
  parts: DraftPart[],
  required: boolean,
  id: string,
): Checked<JsonValue> {
  if (!asObject(raw)) return failure("type", "Expected a structured engineering input.", id);
  const result: Record<string, JsonValue> = {};
  for (const key of Object.keys(raw)) {
    const fields = parts.filter((part) => part.path[0] === key);
    const first = fields[0];
    if (!first)
      return failure("permission", `The field ${key} is not available in this editor.`, id);
    const checked =
      first.path.length === 1
        ? checkScalar(raw[key], first.rule, id)
        : checkedShape(
            raw[key],
            fields.map((field) => ({ ...field, path: field.path.slice(1) })),
            true,
            id,
          );
    if (!checked.ok) return checked;
    result[key] = checked.value;
  }
  if (required && parts.some((part) => !Object.hasOwn(raw, part.path[0]!)))
    return failure("type", "Provide all dimensions and coordinates in this input.", id);
  return success(result);
}

export function validateDraftValue(field: DraftField, value: unknown): Checked<JsonValue> {
  return field.shape
    ? checkedShape(value, getDraftParts(field.shape), field.shape === "manualOpening", field.id)
    : checkScalar(value, field.rule, field.id);
}

export function applyDraftValue(
  draft: DraftValues,
  field: DraftField,
  value: JsonValue,
): DraftValues {
  const next = { ...draft };
  if (
    !field.mode &&
    (equal(value, field.original) ||
      (field.shape === "asymmetric" && asObject(value) && Object.keys(value).length === 0))
  ) {
    delete next[field.id];
  } else {
    next[field.id] = value;
  }
  return next;
}

export function updateDraftPart(
  draft: DraftValues,
  field: DraftField,
  part: DraftPart,
  value: JsonValue,
) {
  const current = draft[field.id] ?? (field.shape === "manualOpening" ? manualOpeningSeed() : {});
  if (!asObject(current)) return current;
  const next = { ...current };
  const [outer, inner] = part.path;
  if (!outer) return current;
  const matching = field.shape === "asymmetric" && equal(value, part.original);
  if (inner) {
    const siblings = getDraftParts(field.shape!).filter((item) => item.path[0] === outer);
    const group = Object.fromEntries(
      siblings.map((item) => [item.path[1], partValue(current, item)]),
    );
    group[inner] = value;
    if (matching && siblings.every((item) => equal(group[item.path[1]!], item.original)))
      delete next[outer];
    else next[outer] = group;
  } else if (matching) delete next[outer];
  else next[outer] = value;
  return next;
}

export function draftIssues(policy: DraftPolicy, draft: DraftValues): DraftIssue[] {
  const issues: DraftIssue[] = [];
  for (const [id, value] of Object.entries(draft)) {
    const field = policy.fields.get(id);
    if (!field) {
      issues.push(failure("permission", `No permitted engineering input for ${id}.`, id).issue);
      continue;
    }
    const check = validateDraftValue(field, value);
    if (!check.ok) {
      issues.push(check.issue);
      continue;
    }
    const inactive = canEdit(field, policy, draft);
    if (inactive) issues.push(failure("applicability", inactive, id).issue);
    const conflict = field.conflicts?.find((other) => Object.hasOwn(draft, other));
    if (conflict)
      issues.push(
        failure("applicability", `Reset ${conflict} to resolve this combination.`, id).issue,
      );
  }
  return issues;
}

export function exportDraft(
  policy: DraftPolicy,
  draft: DraftValues,
  calculate: boolean,
): Checked<GeometryCalculationRequest> {
  const first = draftIssues(policy, draft)[0];
  if (first) return { ok: false, issue: first };
  const request: GeometryCalculationRequest = {
    ...policy.request,
    calculationPolicy: { mode: "engineering", trialInputs: structuredClone(draft) },
    exportIntent: calculate ? [{ format: "json", targetRole: "assembly" }] : [],
  };
  const parsed = validateContract("GeometryCalculationRequest", request);
  if (!parsed.ok) return failure("constraint", parsed.issues[0]?.message ?? "Invalid request.");
  return success(parsed.value);
}

export function importDraft(
  policy: DraftPolicy,
  raw: unknown,
  restore = false,
): Checked<DraftValues> {
  const result = validateContract("GeometryCalculationRequest", raw);
  if (!result.ok) {
    const first = result.issues[0];
    return failure(
      "format",
      `${first?.path || "/"} ${first?.message ?? "Invalid configuration JSON."}`,
    );
  }
  const { configuration, validationPolicy, calculationPolicy, exportIntent } = result.value;
  if (
    calculationPolicy.mode !== "engineering" ||
    contractIdentity(configuration) !== contractIdentity(policy.request.configuration) ||
    contractIdentity(validationPolicy) !== contractIdentity(policy.request.validationPolicy)
  ) {
    return failure(
      "permission",
      "The document must match the pinned profile, template and catalog, with no public overrides or archive exception.",
    );
  }
  if (
    exportIntent.length > 1 ||
    exportIntent.some((target) => target.format !== "json" || target.targetRole !== "assembly")
  )
    return failure(
      "permission",
      "This editor accepts the configuration or JSON assembly request exported by Case Studio.",
    );
  let draft: DraftValues = {};
  for (const [id, value] of Object.entries(calculationPolicy.trialInputs ?? {})) {
    const field = policy.fields.get(id);
    if (!field) return failure("permission", `No permitted engineering input for ${id}.`, id);
    const checked = validateDraftValue(field, value);
    if (!checked.ok) return checked;
    draft = applyDraftValue(draft, field, checked.value);
  }
  const first = draftIssues(policy, draft)[0];
  if (first && (!restore || first.layer !== "applicability")) return { ok: false, issue: first };
  return success(draft);
}

export async function draftRequestIdentity(request: GeometryCalculationRequest) {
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
