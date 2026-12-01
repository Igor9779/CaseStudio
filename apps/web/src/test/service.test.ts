import { validateContract } from "@case-studio/config-schema";
import { describe, expect, it, vi } from "vitest";
import fixture from "../services/fixtures/iphone16-v64.json";
import { createFixtureService } from "../services/reference-fixture";

describe("archive calculation provider", () => {
  it("validates the existing profile, template, configuration and both read-only catalogs", async () => {
    const service = createFixtureService(async () => fixture);
    const library = await service.loadReferenceLibrary();
    expect(library.profile.identity.id).toBe("apple.iphone16");
    expect(library.template.id).toBe("universal-leather-case");
    expect(library.configuration.reference?.id).toBe("iphone16-v64-experimental");
    expect(
      [...library.catalog.definitions, ...library.cameraCatalog.definitions].every(
        (item) => item.editPolicy === "readOnly",
      ),
    ).toBe(true);
  });

  it("serves the checked complete snapshot only for the exact reference", async () => {
    const service = createFixtureService(async () => fixture);
    const library = await service.loadReferenceLibrary();
    const response = await service.requestGeometryPlan(library.request);
    expect(response.ok).toBe(true);
    if (!response.ok) throw new Error(response.issue.detail);
    expect(response.plan.identity.resultSha256).toBe(fixture.identity.resultSha256);
    expect(validateContract("GeometryPlan", response.plan).ok).toBe(true);
    expect(
      response.plan.validation.records.find(
        (row) => row.result.checkId === "keepout.dielectricThickness",
      )?.result,
    ).toMatchObject({ status: "fail", policyOutcome: "allowedExperimental" });
    expect(response.plan.readiness).toMatchObject({
      calculation: "complete",
      production: "blocked",
    });
  });

  it("accepts the CLI's normalized empty trial map", async () => {
    const service = createFixtureService(async () => fixture);
    const { request } = await service.loadReferenceLibrary();
    expect(
      (
        await service.requestGeometryPlan({
          ...request,
          calculationPolicy: { mode: "reference", trialInputs: {} },
        })
      ).ok,
    ).toBe(true);
  });

  it("rejects overrides, changed policies, and other export targets before loading the asset", async () => {
    const load = vi.fn(async () => fixture);
    const service = createFixtureService(load);
    const { request } = await service.loadReferenceLibrary();
    for (const edited of [
      {
        ...request,
        configuration: {
          ...request.configuration,
          overrides: { caseBody: { "fusion.backThickness": 1.1 } },
        },
      },
      { ...request, calculationPolicy: { mode: "engineering" as const } },
      { ...request, exportIntent: [] },
    ]) {
      expect(await service.requestGeometryPlan(edited)).toMatchObject({
        ok: false,
        issue: { code: "unsupported" },
      });
    }
    expect(load).not.toHaveBeenCalled();
  });

  it("rejects a structurally invalid request through the canonical validator", async () => {
    const service = createFixtureService(async () => fixture);
    const { request } = await service.loadReferenceLibrary();
    request.configuration.profileRef.sha256 = "invalid";
    expect(await service.requestGeometryPlan(request)).toMatchObject({
      ok: false,
      issue: { code: "invalidRequest" },
    });
  });

  it("returns distinct errors for invalid and mismatched fixture bytes", async () => {
    for (const raw of [
      {},
      {
        ...fixture,
        provenance: { ...fixture.provenance, archivedBinding: "another-configuration" },
      },
    ]) {
      const service = createFixtureService(async () => raw);
      const { request } = await service.loadReferenceLibrary();
      expect(await service.requestGeometryPlan(request)).toMatchObject({
        ok: false,
        issue: { code: "fixtureUnavailable" },
      });
    }
  });
});
