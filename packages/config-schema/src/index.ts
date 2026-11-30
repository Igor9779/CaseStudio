import { Ajv2020 } from "ajv/dist/2020.js";
import type { ValidateFunction } from "ajv";
import type { ContractDocument, Issue } from "./generated/contracts.js";
import { schemaDocuments } from "./generated/documents.js";
import auditCatalog from "./data/current-parameter-catalog.json" with { type: "json" };
import plannedCatalog from "./data/planned-features.json" with { type: "json" };

export type * from "./generated/contracts.js";
export { schemaDocuments };

export type ContractName = ContractDocument["type"];
export type ContractByName<Name extends ContractName> = Extract<ContractDocument, { type: Name }>;
export type ContractValidation<Value> = { ok: true; value: Value } | { ok: false; issues: Issue[] };

const ajv = new Ajv2020({ strict: true, allErrors: true, ownProperties: true });
const validators = new Map<ContractName, ValidateFunction>();
for (const schema of Object.values(schemaDocuments)) ajv.addSchema(schema);
for (const [name, schema] of Object.entries(schemaDocuments)) {
  if (name === "Common") continue;
  const validate = ajv.getSchema(schema.$id);
  if (!validate) throw new Error(`Missing local schema ${schema.$id}`);
  validators.set(name as ContractName, validate);
}

export function pointerToken(value: string | number): string {
  return String(value).replaceAll("~", "~0").replaceAll("/", "~1");
}

function jsonIssue(value: unknown, path = "", ancestors = new Set<object>()): Issue | undefined {
  if (typeof value === "number" && !Number.isFinite(value)) {
    return { code: "json.nonFinite", path, message: "Expected a finite JSON number." };
  }
  if (
    value === null ||
    typeof value === "string" ||
    typeof value === "boolean" ||
    typeof value === "number"
  ) {
    return;
  }
  if (
    typeof value !== "object" ||
    (!Array.isArray(value) &&
      Object.getPrototypeOf(value) !== Object.prototype &&
      Object.getPrototypeOf(value) !== null)
  ) {
    return { code: "json.invalidValue", path, message: "Expected a JSON value." };
  }
  if (ancestors.has(value)) {
    return { code: "json.circular", path, message: "JSON cannot contain circular references." };
  }
  ancestors.add(value);
  const entries: [string | number, unknown][] = Array.isArray(value)
    ? Array.from(value.entries())
    : Object.entries(value);
  const issue = entries
    .map(([key, child]) => jsonIssue(child, `${path}/${pointerToken(key)}`, ancestors))
    .find((result) => result !== undefined);
  ancestors.delete(value);
  return issue;
}

export function validateContract<Name extends ContractName>(
  name: Name,
  value: unknown,
): ContractValidation<ContractByName<Name>> {
  const unrepresentable = jsonIssue(value);
  if (unrepresentable) return { ok: false, issues: [unrepresentable] };
  const validate = validators.get(name);
  if (!validate) {
    return {
      ok: false,
      issues: [{ code: "schema.unknown", path: "", message: "Unknown contract." }],
    };
  }
  if (!validate(value)) {
    return {
      ok: false,
      issues: (validate.errors ?? []).map((error) => ({
        code: `schema.${error.keyword}`,
        path: error.instancePath,
        message: error.message ?? "Schema constraint failed.",
      })),
    };
  }
  return { ok: true, value: value as ContractByName<Name> };
}

function loadCatalog<Name extends "ParameterCatalog" | "PlannedFeatureCatalog">(
  name: Name,
  data: unknown,
): ContractByName<Name> {
  const result = validateContract(name, data);
  if (!result.ok) throw new Error(`Invalid bundled ${name}: ${JSON.stringify(result.issues)}`);
  return result.value;
}

export function loadCurrentParameterCatalog(): ContractByName<"ParameterCatalog"> {
  return loadCatalog("ParameterCatalog", structuredClone(auditCatalog));
}

export function loadPlannedFeatureCatalog(): ContractByName<"PlannedFeatureCatalog"> {
  return loadCatalog("PlannedFeatureCatalog", structuredClone(plannedCatalog));
}
