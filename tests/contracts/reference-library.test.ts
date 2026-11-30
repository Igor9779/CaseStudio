import { createHash } from "node:crypto";
import { readdirSync, readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import { validateContract } from "@case-studio/config-schema";
import type { ContractName, PinnedFile, VersionedRef } from "@case-studio/config-schema";
import { validateConfiguration, validateDependencies } from "@case-studio/shared";

const repo = new URL("../../", import.meta.url);
const data = "packages/config-schema/src/data";
const paths = {
  profile: "phone-profiles/apple.iphone16/1.0.0.json",
  template: "case-templates/universal-leather-case/1.0.0.json",
  configuration: "case-configurations/iphone16-v64-experimental/1.0.0.json",
  policy: "case-templates/universal-leather-case/validation-policy/1.0.0.json",
  registry: `${data}/camera-strategies.json`,
  controls: `${data}/camera-parameter-catalog.json`,
  catalog: `${data}/current-parameter-catalog.json`,
};

function read<Name extends ContractName>(name: Name, path: string) {
  const value: unknown = JSON.parse(readFileSync(new URL(path, repo), "utf8"));
  const result = validateContract(name, value);
  if (!result.ok) throw new Error(JSON.stringify(result.issues));
  return result.value;
}

function hash(path: string): string {
  return createHash("sha256")
    .update(readFileSync(new URL(path, repo)))
    .digest("hex");
}

function verifyRef(ref: VersionedRef | undefined, path: string, id: string, revision: string) {
  expect(ref).toEqual({ id, revision, sha256: hash(path) });
}

function verifyFile(pin: PinnedFile) {
  expect(pin.sha256).toBe(hash(pin.path));
}

describe("Phase 2B reference library", () => {
  it("publishes one versioned profile, one template and one experimental configuration", () => {
    expect(readdirSync(new URL("phone-profiles/", repo))).toEqual(["apple.iphone16"]);
    expect(readdirSync(new URL("case-templates/", repo))).toEqual(["universal-leather-case"]);
    expect(readdirSync(new URL("case-configurations/", repo))).toEqual([
      "iphone16-v64-experimental",
    ]);
    const config = read("CaseConfiguration", paths.configuration);
    const phone = read("PhoneProfile", paths.profile);
    const template = read("CaseTemplate", paths.template);
    const catalog = read("ParameterCatalog", paths.catalog);
    const policy = read("CaseValidationPolicy", paths.policy);
    const registry = read("CameraStrategyRegistry", paths.registry);
    const controls = read("ParameterCatalog", paths.controls);

    verifyRef(config.profileRef, paths.profile, phone.identity.id, phone.profileRevision);
    verifyRef(config.templateRef, paths.template, template.id, template.revision);
    verifyRef(config.catalogRef, paths.catalog, catalog.id, catalog.revision);
    verifyRef(template.validationPolicyRef, paths.policy, policy.id, policy.revision);
    verifyRef(template.cameraStrategyRegistryRef, paths.registry, registry.id, registry.revision);
    verifyRef(template.cameraParameterCatalogRef, paths.controls, controls.id, controls.revision);
    expect(template.catalogRef).toEqual(config.catalogRef);
    expect(validateConfiguration(config, catalog, { catalogSha256: hash(paths.catalog) }).ok).toBe(
      true,
    );
    expect(config.overrides).toEqual({});
    expect(template.supportedModes).toEqual(["experimental"]);
    expect(template.partRoles).toEqual(["TPU_Case", "Camera_Frame"]);
    expect(new Set(template.exportTargets.map((target) => target.format))).toEqual(
      new Set(["f3d", "step", "stl", "3mf"]),
    );
    expect(config.reference).toMatchObject({
      requestedCameraStrategy: "auto",
      resolvedCameraStrategy: "asymmetric",
      geometryProfileFormat: "v64PeriodicCubicSweep3D",
      verification: {
        schema: "pass",
        mathematics: "pass",
        nativeBRep: "notRun",
        physicalFit: "notRun",
      },
    });
    if (!config.reference) throw new Error("Missing reference metadata");
    verifyFile(config.reference.geometryProfile);
    verifyFile(config.reference.engineeringAudit);
  });

  it("keeps the V6.4 Keepout 2 exception out of non-experimental references", () => {
    const config = read("CaseConfiguration", paths.configuration);
    const policy = read("CaseValidationPolicy", paths.policy);
    if (!config.reference) throw new Error("Missing reference metadata");
    const result = config.reference.checks.find(
      (item) => item.checkId === "keepout.dielectricThickness",
    );
    expect(result).toMatchObject({
      status: "fail",
      policyOutcome: "allowedExperimental",
      severity: "warning",
    });
    expect(
      config.reference.checks.find((item) => item.checkId === "keepout.materialCompliance"),
    ).toMatchObject({
      status: "notRun",
      policyOutcome: "notEvaluated",
    });
    expect(policy.experimentalExceptions).toEqual([
      {
        id: result?.exception?.id,
        checkId: result?.checkId,
        referenceConfigurationId: config.reference.id,
        mode: "experimental",
        evidence: config.reference.engineeringAudit,
      },
    ]);
    expect(
      validateContract("CaseConfiguration", {
        ...config,
        reference: { ...config.reference, mode: "production" },
      }).ok,
    ).toBe(false);
  });

  it("separates planned strategies, preferences and derived mating dimensions", () => {
    const { strategies } = read("CameraStrategyRegistry", paths.registry);
    const { definitions } = read("ParameterCatalog", paths.controls);
    const byId = new Map(definitions.map((definition) => [definition.id, definition]));
    expect(strategies.map(({ id, implementation }) => [id, implementation])).toEqual([
      ["auto", "partial"],
      ["asymmetric", "implemented"],
      ["roundedRectangle", "planned"],
      ["capsule", "planned"],
      ["customContour", "planned"],
    ]);
    expect(
      strategies.filter(({ references }) => references.length > 0).map(({ id }) => id),
    ).toEqual(["asymmetric"]);
    expect(strategies.flatMap(({ controls }) => controls).every((id) => byId.has(id))).toBe(true);
    expect(validateDependencies(definitions)).toEqual([]);
    expect(definitions).toHaveLength(30);
    expect(
      definitions.every(
        ({ implementation, editPolicy, range }) =>
          implementation === "planned" && editPolicy === "readOnly" && range === undefined,
      ),
    ).toBe(true);
    expect(byId.get("camera-system.grooveWidth")).toMatchObject({
      classification: "derived",
      dependsOn: ["camera-system.retainedStack", "camera-system.axialFitClearance"],
    });
  });
});
