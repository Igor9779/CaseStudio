import { pointerToken, validateContract } from "@case-studio/config-schema";
import type {
  CaseConfiguration,
  Category,
  Condition,
  EditLevel,
  Issue,
  JsonValue,
  ParameterDefinition,
} from "@case-studio/config-schema";

export type ParameterValues = Readonly<Record<string, JsonValue | undefined>>;

const levels: Record<EditLevel, number> = { basic: 0, advanced: 1, expert: 2 };
const safeMagnitude = Number.MAX_SAFE_INTEGER;

function issue(code: string, path: string, message: string, relatedIds?: string[]): Issue {
  return { code, path, message, ...(relatedIds ? { relatedIds } : {}) };
}

export function parametersByCategory(
  definitions: readonly ParameterDefinition[],
  category: Category,
): ParameterDefinition[] {
  return definitions.filter((parameter) => parameter.category === category);
}

export function filterByLevel(
  definitions: readonly ParameterDefinition[],
  level: EditLevel,
): ParameterDefinition[] {
  return definitions.filter((parameter) => levels[parameter.level] <= levels[level]);
}

export function evaluateCondition(condition: Condition, values: ParameterValues): boolean {
  if (condition.op === "all")
    return condition.conditions.every((item) => evaluateCondition(item, values));
  if (condition.op === "any")
    return condition.conditions.some((item) => evaluateCondition(item, values));
  if (condition.op === "not") return !evaluateCondition(condition.condition, values);
  // The combined all/any branch has a union-valued discriminator in the
  // generated type. Check structural ownership before reading a parameter ID.
  if (!("parameterId" in condition) || !Object.hasOwn(values, condition.parameterId)) return false;
  const current = values[condition.parameterId];
  if (current === undefined) return false;
  switch (condition.op) {
    case "exists":
      return true;
    case "eq":
      return current === condition.value;
    case "ne":
      return (current === null || typeof current !== "object") && current !== condition.value;
    case "in":
      return condition.values.some((choice) => choice === current);
    case "gt":
      return typeof current === "number" && current > condition.value;
    case "gte":
      return typeof current === "number" && current >= condition.value;
    case "lt":
      return typeof current === "number" && current < condition.value;
    case "lte":
      return typeof current === "number" && current <= condition.value;
  }
}

export function isParameterVisible(
  parameter: ParameterDefinition,
  values: ParameterValues,
): boolean {
  return parameter.visibleWhen === undefined || evaluateCondition(parameter.visibleWhen, values);
}

export function isParameterAvailable(
  parameter: ParameterDefinition,
  values: ParameterValues,
): boolean {
  return (
    (parameter.implementation === "implemented" || parameter.implementation === "partial") &&
    (parameter.availableWhen === undefined || evaluateCondition(parameter.availableWhen, values))
  );
}

export function getParameterDefaults(
  definitions: readonly ParameterDefinition[],
): Record<string, JsonValue> {
  return Object.fromEntries(
    definitions.flatMap(({ id, defaultValue }) =>
      defaultValue === undefined ? [] : [[id, structuredClone(defaultValue)]],
    ),
  );
}

function conditionIds(condition: Condition | undefined): string[] {
  if (!condition) return [];
  if ("conditions" in condition) return condition.conditions.flatMap(conditionIds);
  if ("condition" in condition) return conditionIds(condition.condition);
  return [condition.parameterId];
}

function dependenciesOf(parameter: ParameterDefinition): Set<string> {
  return new Set([
    ...parameter.dependsOn,
    ...conditionIds(parameter.visibleWhen),
    ...conditionIds(parameter.availableWhen),
    ...conditionIds(parameter.requires),
  ]);
}

function equalJson(left: JsonValue, right: JsonValue): boolean {
  if (left === right) return true;
  if (Array.isArray(left) || Array.isArray(right)) {
    return (
      Array.isArray(left) &&
      Array.isArray(right) &&
      left.length === right.length &&
      left.every((value, i) => right[i] !== undefined && equalJson(value, right[i]))
    );
  }
  if (left === null || right === null || typeof left !== "object" || typeof right !== "object") {
    return false;
  }
  const keys = Object.keys(left);
  return (
    keys.length === Object.keys(right).length &&
    keys.every(
      (key) =>
        Object.hasOwn(right, key) &&
        left[key] !== undefined &&
        right[key] !== undefined &&
        equalJson(left[key], right[key]),
    )
  );
}

export function validateParameterValue(
  parameter: {
    dataType: ParameterDefinition["dataType"];
    allowedValues?: readonly JsonValue[];
    range?: { minimum?: number; maximum?: number };
  },
  value: JsonValue,
  path: string,
): Issue | undefined {
  let correctType: boolean;
  switch (parameter.dataType) {
    case "number":
      correctType =
        typeof value === "number" && Number.isFinite(value) && Math.abs(value) <= safeMagnitude;
      break;
    case "integer":
      correctType = typeof value === "number" && Number.isSafeInteger(value);
      break;
    case "array":
      correctType = Array.isArray(value);
      break;
    case "object":
      correctType = typeof value === "object" && value !== null && !Array.isArray(value);
      break;
    case "boolean":
      correctType = typeof value === "boolean";
      break;
    default:
      correctType = typeof value === "string";
  }
  if (!correctType)
    return issue("parameter.type", path, "Value does not match the parameter type.");
  if (
    parameter.allowedValues &&
    !parameter.allowedValues.some((option) => equalJson(value, option))
  ) {
    return issue("parameter.allowedValues", path, "Value is not listed for this parameter.");
  }
  const { minimum, maximum } = parameter.range ?? {};
  if (
    typeof value === "number" &&
    ((minimum !== undefined && value < minimum) || (maximum !== undefined && value > maximum))
  ) {
    return issue("parameter.range", path, "Value falls outside the recorded range.");
  }
}

export function validateDependencies(
  definitions: readonly ParameterDefinition[],
  values: ParameterValues = {},
): Issue[] {
  const byId = new Map<string, ParameterDefinition>();
  const edges = new Map<string, Set<string>>();
  const issues: Issue[] = [];
  for (const [index, parameter] of definitions.entries()) {
    const path = `/definitions/${index}`;
    if (byId.has(parameter.id)) {
      issues.push(
        issue("dependency.duplicate", `${path}/id`, "Duplicate parameter ID.", [parameter.id]),
      );
      continue;
    }
    byId.set(parameter.id, parameter);
    edges.set(parameter.id, dependenciesOf(parameter));
    const { minimum, maximum } = parameter.range ?? {};
    if (minimum !== undefined && maximum !== undefined && minimum > maximum) {
      issues.push(issue("parameter.rangeOrder", `${path}/range`, "Minimum exceeds maximum."));
    }
    if (parameter.defaultValue !== undefined) {
      const badDefault = validateParameterValue(
        parameter,
        parameter.defaultValue,
        `${path}/defaultValue`,
      );
      if (badDefault) issues.push(badDefault);
    }
    if (
      Object.hasOwn(values, parameter.id) &&
      parameter.requires &&
      !evaluateCondition(parameter.requires, values)
    ) {
      issues.push(
        issue(
          "dependency.requirement",
          `/values/${pointerToken(parameter.id)}`,
          "A prerequisite is unmet.",
          [parameter.id],
        ),
      );
    }
  }
  const path: string[] = [];
  const state = new Map<string, "active" | "checked">();
  function visit(id: string) {
    state.set(id, "active");
    path.push(id);
    for (const dependency of edges.get(id) ?? []) {
      if (!byId.has(dependency)) {
        issues.push(
          issue("dependency.unknown", "/definitions", "Unknown prerequisite ID.", [id, dependency]),
        );
      } else if (state.get(dependency) === "active") {
        const cycle = [...path.slice(path.indexOf(dependency)), dependency];
        issues.push(
          issue("dependency.cycle", "/definitions", "Parameter dependency cycle.", [
            ...new Set(cycle),
          ]),
        );
      } else if (!state.has(dependency)) {
        visit(dependency);
      }
    }
    path.pop();
    state.set(id, "checked");
  }
  for (const id of byId.keys()) if (!state.has(id)) visit(id);
  return issues;
}

export function parametersRequiringRebuild(
  definitions: readonly ParameterDefinition[],
  changedIds: readonly string[],
): ParameterDefinition[] {
  const dependents = new Map<string, Set<string>>();
  for (const definition of definitions) {
    for (const id of dependenciesOf(definition)) {
      const existing = dependents.get(id) ?? new Set<string>();
      existing.add(definition.id);
      dependents.set(id, existing);
    }
  }
  const queue = [...new Set(changedIds)];
  const affected = new Set(queue);
  for (const id of queue) {
    for (const dependent of dependents.get(id) ?? []) {
      if (affected.has(dependent)) continue;
      affected.add(dependent);
      queue.push(dependent);
    }
  }
  return definitions.filter(
    ({ id, changeImpact }) => affected.has(id) && changeImpact !== "displayOnly",
  );
}

export function validateConfiguration(
  configuration: unknown,
  trustedCatalog: unknown,
  inputs: { trustedValues?: ParameterValues; catalogSha256?: string } = {},
): { ok: true; value: CaseConfiguration } | { ok: false; issues: Issue[] } {
  const config = validateContract("CaseConfiguration", configuration);
  if (!config.ok) return config;
  const catalog = validateContract("ParameterCatalog", trustedCatalog);
  if (!catalog.ok) {
    return {
      ok: false,
      issues: catalog.issues.map((entry) => ({ ...entry, path: `/catalog${entry.path}` })),
    };
  }
  const { catalogRef, overrides } = config.value;
  if (
    catalogRef.id !== catalog.value.id ||
    catalogRef.revision !== catalog.value.revision ||
    (inputs.catalogSha256 !== undefined && catalogRef.sha256 !== inputs.catalogSha256)
  ) {
    return {
      ok: false,
      issues: [issue("configuration.catalogRef", "/catalogRef", "Catalog identity differs.")],
    };
  }
  const definitions = catalog.value.definitions;
  const graphIssues = validateDependencies(definitions);
  if (graphIssues.length) return { ok: false, issues: graphIssues };

  const issues: Issue[] = [];
  const byId = new Map(definitions.map((definition) => [definition.id, definition]));
  const edits: { definition: ParameterDefinition; path: string; value: JsonValue }[] = [];
  for (const [group, groupValues] of Object.entries(overrides)) {
    for (const [id, value] of Object.entries(groupValues)) {
      const path = `/overrides/${pointerToken(group)}/${pointerToken(id)}`;
      const definition = byId.get(id);
      if (!definition) {
        issues.push(issue("parameter.unknown", path, "Unknown parameter ID."));
      } else if (
        definition.classification !== "userEditable" ||
        definition.editPolicy === "readOnly"
      ) {
        issues.push(issue("parameter.readOnly", path, "Parameter cannot be overridden."));
      } else if (definition.category !== group) {
        issues.push(issue("parameter.category", path, "Override belongs to a different category."));
      } else {
        const invalid = validateParameterValue(definition, value, path);
        if (invalid) issues.push(invalid);
        else edits.push({ definition, path, value });
      }
    }
  }
  const values: ParameterValues = {
    ...getParameterDefaults(definitions),
    ...inputs.trustedValues,
    ...Object.fromEntries(edits.map(({ definition, value }) => [definition.id, value])),
  };
  for (const { definition, path } of edits) {
    if (!isParameterAvailable(definition, values)) {
      issues.push(
        issue("parameter.unavailable", path, "Parameter is unavailable for the current inputs."),
      );
    } else if (definition.requires && !evaluateCondition(definition.requires, values)) {
      issues.push(
        issue("dependency.requirement", path, "A prerequisite is unmet.", [definition.id]),
      );
    }
  }
  return issues.length ? { ok: false, issues } : config;
}

export { canonicalGeometryText } from "./canonical.js";
export { geometryPlanParameterImpact, geometryPlanReference } from "./geometry-plan.js";
