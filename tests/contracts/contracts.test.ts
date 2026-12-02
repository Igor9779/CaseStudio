import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { Ajv2020 } from "ajv/dist/2020.js";
import { describe, expect, expectTypeOf, it } from "vitest";
import {
  loadCurrentParameterCatalog,
  loadPlannedFeatureCatalog,
  schemaDocuments,
  validateContract,
} from "@case-studio/config-schema";
import type {
  ContractName,
  Issue,
  JsonValue,
  ParameterCatalog,
  PhoneProfile,
} from "@case-studio/config-schema";
import {
  evaluateCondition,
  filterByLevel,
  getParameterDefaults,
  isParameterAvailable,
  isParameterVisible,
  parametersByCategory,
  parametersRequiringRebuild,
  validateConfiguration,
  validateDependencies,
} from "@case-studio/shared";

type Phase2AContract = Exclude<ContractName, "CameraStrategyRegistry" | "CaseValidationPolicy">;

interface Fixtures {
  synthetic: boolean;
  valid: Record<Phase2AContract, Record<string, unknown>>;
  invalid: {
    id: string;
    contract: Phase2AContract;
    patch?: Record<string, unknown>;
    omit?: string[];
    issue: Pick<Issue, "code" | "path">;
  }[];
  policy: {
    id: string;
    overrides: Record<string, Record<string, JsonValue>>;
    issue?: Pick<Issue, "code" | "path">;
    trustedValues?: Record<string, JsonValue>;
    catalogSha256?: string;
  }[];
}

const fixtures = JSON.parse(
  readFileSync(new URL("./fixtures/cases.json", import.meta.url), "utf8"),
) as Fixtures;
const accepted = (name: "ParameterCatalog"): ParameterCatalog => {
  const result = validateContract(name, fixtures.valid[name]);
  if (!result.ok) throw new Error(JSON.stringify(result.issues));
  return result.value;
};

describe("canonical schemas and shared Python fixtures", () => {
  it("registers every Draft 2020-12 schema, including the shared definitions", () => {
    expect(fixtures.synthetic).toBe(true);
    const ajv = new Ajv2020({ strict: true });
    expect(Object.keys(schemaDocuments)).toHaveLength(21);
    expect(Object.keys(schemaDocuments)).toEqual(
      expect.arrayContaining([
        "FusionBuildPackage",
        "FusionBridgeReport",
        "FusionNativeBodyReport",
      ]),
    );
    for (const schema of Object.values(schemaDocuments)) {
      expect(schema.$schema).toBe("https://json-schema.org/draft/2020-12/schema");
      expect(ajv.validateSchema(schema), JSON.stringify(ajv.errors)).toBe(true);
      ajv.addSchema(schema);
    }
    for (const schema of Object.values(schemaDocuments))
      expect(ajv.getSchema(schema.$id)).toBeDefined();
  });

  it.each(Object.keys(fixtures.valid) as Phase2AContract[])("accepts %s", (name) => {
    const value = fixtures.valid[name];
    expect(validateContract(name, value)).toEqual({ ok: true, value });
  });

  it.each(fixtures.invalid)("rejects $id", ({ contract, patch, omit, issue }) => {
    const value = { ...fixtures.valid[contract], ...patch };
    for (const key of omit ?? []) delete value[key];
    const result = validateContract(contract, value);
    if (result.ok) throw new Error("Expected schema failure");
    expect(result.issues).toContainEqual(expect.objectContaining(issue));
  });

  it("uses a generated type and preserves fractional precision", () => {
    const result = validateContract("PhoneProfile", fixtures.valid.PhoneProfile);
    if (!result.ok) throw new Error("Expected a profile");
    expectTypeOf(result.value).toEqualTypeOf<PhoneProfile>();
    expect(result.value.body.dimensions.width).toBe(12.34567890123);
  });

  it("rejects non-JSON runtime values and escapes JSON Pointer keys", () => {
    for (const value of [NaN, Infinity, -Infinity]) {
      expect(validateContract("PhoneProfile", { "x~/y": value })).toMatchObject({
        ok: false,
        issues: [{ code: "json.nonFinite", path: "/x~0~1y" }],
      });
    }
    for (const value of [undefined, new Date(), () => 2]) {
      expect(validateContract("PhoneProfile", { input: value })).toMatchObject({
        ok: false,
        issues: [{ code: "json.invalidValue", path: "/input" }],
      });
    }
    const circular: unknown[] = [];
    circular.push(circular);
    expect(validateContract("PhoneProfile", circular)).toMatchObject({
      ok: false,
      issues: [{ code: "json.circular", path: "/0" }],
    });
  });
});

describe("configuration policy and declarative UI", () => {
  it.each(fixtures.policy)("$id", ({ overrides, issue, trustedValues, catalogSha256 }) => {
    const result = validateConfiguration(
      { ...fixtures.valid.CaseConfiguration, overrides },
      fixtures.valid.ParameterCatalog,
      { ...(trustedValues && { trustedValues }), ...(catalogSha256 && { catalogSha256 }) },
    );
    if (!issue) {
      expect(result.ok).toBe(true);
    } else {
      if (result.ok) throw new Error("Expected policy failure");
      expect(result.issues).toContainEqual(expect.objectContaining(issue));
    }
  });

  it("filters by category and cumulative level and returns independent defaults", () => {
    const { definitions } = accepted("ParameterCatalog");
    expect(parametersByCategory(definitions, "phoneProfile").map(({ id }) => id)).toEqual([
      "synthetic.width",
    ]);
    expect(filterByLevel(definitions, "basic")).toHaveLength(6);
    expect(filterByLevel(definitions, "advanced")).toHaveLength(7);
    expect(filterByLevel(definitions, "expert")).toHaveLength(8);
    const defaults = getParameterDefaults(definitions);
    const settings = defaults["synthetic.settings"] as { array: number[] };
    settings.array.push(2);
    expect(getParameterDefaults(definitions)["synthetic.settings"]).toEqual({ array: [1] });
  });

  it("evaluates conditions and separates visibility from availability", () => {
    const { definitions } = accepted("ParameterCatalog");
    const count = definitions.find(({ id }) => id === "synthetic.count");
    if (!count) throw new Error("Missing test parameter");
    expect(isParameterVisible(count, {})).toBe(false);
    expect(isParameterVisible(count, { "synthetic.toggle": true, "synthetic.width": 0.5 })).toBe(
      false,
    );
    expect(isParameterAvailable(count, { "synthetic.toggle": true })).toBe(true);
    expect(
      isParameterAvailable(
        { ...count, implementation: "unsupported" },
        { "synthetic.toggle": true },
      ),
    ).toBe(false);
    expect(
      evaluateCondition({ op: "in", parameterId: count.id, values: [true, 2] }, { [count.id]: 2 }),
    ).toBe(true);
    expect(evaluateCondition({ op: "exists", parameterId: "toString" }, {})).toBe(false);
    expect(evaluateCondition({ op: "ne", parameterId: count.id, value: 2 }, {})).toBe(false);
  });

  it("finds cycles, unknown dependencies, duplicate IDs and invalid recorded limits", () => {
    const { definitions } = accepted("ParameterCatalog");
    const edited = structuredClone(definitions);
    const first = edited[0];
    const next = edited[1];
    if (!next) throw new Error("Missing test parameter");
    first.dependsOn = [next.id, "synthetic.unresolved"];
    next.range = { minimum: 5, maximum: 1, evidenceRef: "synthetic.evidence" };
    edited.push(first);
    expect(validateDependencies(edited)).toEqual(
      expect.arrayContaining([
        expect.objectContaining({ code: "dependency.cycle", relatedIds: [first.id, next.id] }),
        expect.objectContaining({
          code: "dependency.unknown",
          relatedIds: [first.id, "synthetic.unresolved"],
        }),
        expect.objectContaining({ code: "dependency.duplicate" }),
        expect.objectContaining({ code: "parameter.rangeOrder" }),
      ]),
    );
    expect(
      validateConfiguration(fixtures.valid.CaseConfiguration, {
        ...fixtures.valid.ParameterCatalog,
        definitions: edited,
      }).ok,
    ).toBe(false);
  });

  it("propagates rebuild effects transitively while skipping display-only changes", () => {
    const { definitions } = accepted("ParameterCatalog");
    const affected = parametersRequiringRebuild(definitions, [
      "synthetic.toggle",
      "synthetic.theme",
    ]);
    expect(affected.map(({ id }) => id)).toEqual([
      "synthetic.toggle",
      "synthetic.count",
      "synthetic.derived",
    ]);
  });
});

describe("Phase 1 catalog migration", () => {
  it("maps all 166 entries once with provenance and retains conservative edit rights", () => {
    const bytes = readFileSync(
      new URL("../../docs/architecture/current-parameter-registry.json", import.meta.url),
    );
    const source = JSON.parse(bytes.toString()) as {
      parameters: { id: string; source: unknown }[];
    };
    const catalog = loadCurrentParameterCatalog();
    expect(catalog.origin?.sha256).toBe(createHash("sha256").update(bytes).digest("hex"));
    expect(catalog.definitions).toHaveLength(166);
    expect(new Set(catalog.definitions.map(({ id }) => id)).size).toBe(166);
    expect(
      catalog.definitions.map(({ source: trace }) => ({
        id: trace.legacyId,
        source: trace.location,
      })),
    ).toEqual(source.parameters.map(({ id, source: location }) => ({ id, source: location })));
    const counts: Record<string, number> = {};
    for (const entry of catalog.definitions) {
      counts[entry.classification] = (counts[entry.classification] ?? 0) + 1;
      expect(entry.editPolicy).toBe("readOnly");
      expect(entry.range).toBeUndefined();
      expect(entry.verification.physical).toBe("unverified");
    }
    expect(counts).toEqual({
      userEditable: 26,
      phoneProfile: 41,
      derived: 45,
      manufacturing: 17,
      engineeringConstraint: 24,
      internal: 13,
    });
    expect(validateDependencies(catalog.definitions)).toEqual([]);
    expect(
      catalog.definitions.filter(({ verification }) => verification.native === "verified"),
    ).toHaveLength(100);
    for (const id of ["fusion.phoneWidth", "fusion.wallThickness", "fusion.plateauEnvelopeR"]) {
      expect(catalog.definitions.find((definition) => definition.id === id)).toMatchObject({
        implementation: "partial",
        editPolicy: "readOnly",
        verification: { scope: "nominalValue" },
      });
    }
  });

  it("keeps planned features out of the current parameters", () => {
    const ids = new Set(loadCurrentParameterCatalog().definitions.map(({ id }) => id));
    const planned = loadPlannedFeatureCatalog();
    expect(planned.features).toHaveLength(3);
    expect(
      planned.features.every(
        ({ id, implementation }) => !ids.has(id) && implementation === "planned",
      ),
    ).toBe(true);
  });
});
