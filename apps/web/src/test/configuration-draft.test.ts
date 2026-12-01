import { execFileSync } from "node:child_process";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import type { GeometryPlan } from "@case-studio/config-schema";
import {
  canEdit,
  createDraftPolicy,
  draftImpact,
  draftIssues,
  draftRequestIdentity,
  exportDraft,
  importDraft,
  parseDraftText,
} from "../domain/configuration-draft";
import { buildEngineeringIndex } from "../domain/engineering";
import { getDraftParts } from "@case-studio/shared/draft-fields";
import { createFixtureService } from "../services/reference-fixture";
import {
  createEngineeringDraftStore,
  draftHistoryLimit,
  draftStorageKey,
  selectDraftStatus,
} from "../stores/engineering-draft";
import { useConfiguration } from "../stores/configuration";
import fixture from "../services/fixtures/iphone16-v64.json";
import metadata from "@case-studio/shared/draft-metadata";

const service = createFixtureService(async () => fixture);
async function setup() {
  const library = await service.loadReferenceLibrary();
  const response = await service.requestGeometryPlan(library.request);
  if (!response.ok) throw new Error(response.issue.detail);
  const { plan } = response;
  const index = buildEngineeringIndex(library, plan);
  const policy = createDraftPolicy(library, index.plan);
  const store = createEngineeringDraftStore(() => undefined);
  store.getState().mount(policy);
  return { library, index, plan, policy, store };
}

const back = "fusion.backThickness";
const leather = "v64.LEATHER";
const enableLeather = "camera-system.leatherEnabled";
function cli(args: string[], input?: object) {
  return execFileSync(
    process.execPath,
    [resolve("../../scripts/python-tests.mjs"), "geometryPlan", ...args],
    {
      encoding: "utf8",
      ...(input ? { input: JSON.stringify(input) } : {}),
      maxBuffer: 8 * 1024 * 1024,
      timeout: 60000,
    },
  );
}

describe("engineering configuration draft", () => {
  it("creates an empty draft independently of the archived configuration and gates edits", async () => {
    const { library, plan, store } = await setup();
    const unchanged = structuredClone({ library, plan });
    const state = store.getState();
    state.setEnabled(true);
    state.edit(back, 1.2);
    expect(store.getState().values).toEqual({});
    state.createDraft();
    state.edit(back, 1.2);
    expect(store.getState().enabled).toBe(false);
    expect(store.getState().values).toEqual({});
    state.setEnabled(true);
    state.edit(back, 1.2);
    state.edit("fusion.phoneWidth", 90);
    state.edit("camera-system.frameMaterial", "nylon");
    state.edit("camera-system.strategy", "capsule");
    expect(store.getState().values).toEqual({ [back]: 1.2 });
    expect({ library, plan }).toEqual(unchanged);
  });

  it("freezes the reference configuration when it enters the application store", async () => {
    useConfiguration.setState(useConfiguration.getInitialState(), true);
    await useConfiguration.getState().load(service);
    const configuration = useConfiguration.getState().library?.configuration;
    expect(configuration && Object.isFrozen(configuration)).toBe(true);
    expect(configuration && Object.isFrozen(configuration.profileRef)).toBe(true);
    expect(configuration?.reference?.checks.every(Object.isFrozen)).toBe(true);
  });

  it("uses the current Python manifest, truthful support and canonical catalog control types", async () => {
    const { policy, index } = await setup();
    const available = [...policy.fields.values()];
    expect(available).toHaveLength(60);
    expect(available.filter((field) => field.support === "supportedWithLimits")).toHaveLength(8);
    expect(index.parameters.size - available.length).toBe(162);
    expect(available.every(({ id }) => metadata.trialInputIds.includes(id))).toBe(true);
    const catalog = [...index.parameters.values()].flatMap((entry) =>
      entry.definition ? [entry.definition] : [],
    );
    expect(catalog.every((definition) => definition.editPolicy === "readOnly")).toBe(true);
    expect(policy.fields.get(back)?.rule.dataType).toBe("number");
    expect(policy.fields.get(enableLeather)?.rule.dataType).toBe("boolean");
    expect(policy.fields.get("camera-system.strategy")?.rule.allowedValues).toEqual([
      "auto",
      "asymmetric",
      "roundedRectangle",
    ]);
    expect(
      getDraftParts("asymmetric").find((part) => part.title === "Contour stations")?.rule.dataType,
    ).toBe("integer");
    expect(policy.fields.has("camera-system.openingWidth")).toBe(false);
    expect(policy.fields.has("camera-system.frameMaterial")).toBe(false);
    const windows = process.platform === "win32";
    const virtualenv = resolve(
      windows ? "../../.venv/Scripts/python.exe" : "../../.venv/bin/python",
    );
    const python =
      process.env.PYTHON ?? (existsSync(virtualenv) ? virtualenv : windows ? "python" : "python3");
    const generated: unknown = JSON.parse(
      execFileSync(python, ["scripts/generate-draft-metadata.py"], {
        cwd: resolve("../.."),
        encoding: "utf8",
      }),
    );
    expect(generated).toEqual(metadata);
  }, 70000);

  it("retains precise decimal values and separates format, type and input constraints", () => {
    const number = { dataType: "number" } as const;
    expect(parseDraftText(" 1,123456789123 ", number, back)).toMatchObject({
      ok: true,
      value: 1.123456789123,
    });
    for (const value of ["", " ", "Infinity", "NaN", "0x22", "1.2,5"])
      expect(parseDraftText(value, number, back)).toMatchObject({ issue: { layer: "format" } });
    expect(parseDraftText("1e999", number, back)).toMatchObject({ issue: { layer: "type" } });
    expect(parseDraftText("10001", number, back)).toMatchObject({ issue: { layer: "constraint" } });
    const stations = { dataType: "integer", range: { minimum: 16, maximum: 256 } } as const;
    expect(parseDraftText("18.5", stations, "stations")).toMatchObject({
      issue: { layer: "type" },
    });
    expect(parseDraftText("15", stations, "stations")).toMatchObject({
      issue: { layer: "constraint" },
    });
  });

  it("records completed edits only, restores reference correspondence and bounds undo history", async () => {
    const { store } = await setup();
    const controller = store.getState();
    controller.createDraft();
    controller.setEnabled(true);
    controller.setInput(back, undefined, "");
    controller.setInput(back, undefined, "1,234");
    expect(selectDraftStatus(store.getState())).toBe("Editing draft");
    expect(store.getState().past).toHaveLength(0);
    controller.finishInput(back, undefined, "");
    expect(selectDraftStatus(store.getState())).toBe("Invalid draft");
    controller.finishInput(back, undefined, "1,234");
    expect(store.getState().past).toHaveLength(1);
    expect(selectDraftStatus(store.getState())).toBe("Draft modified");
    controller.undo();
    expect(selectDraftStatus(store.getState())).toBe("Reference");
    controller.redo();
    expect(store.getState().values[back]).toBe(1.234);
    controller.edit(back, 1);
    expect(store.getState().values).toEqual({});
    expect(selectDraftStatus(store.getState())).toBe("Reference");
    controller.reset([back]);
    for (let i = 0; i < 45; i++) controller.edit(back, 1.3 + i / 100);
    expect(store.getState().past).toHaveLength(draftHistoryLimit);
    controller.reset([back]);
    expect(store.getState().values).toEqual({});
    controller.undo();
    expect(store.getState().values[back]).toBeDefined();
  });

  it("keeps disabled overrides visible as conflicts and traces only archived impact links", async () => {
    const { policy, index, store } = await setup();
    const controller = store.getState();
    controller.createDraft();
    controller.setEnabled(true);
    controller.edit(leather, 0.51);
    controller.edit(enableLeather, false);
    expect(store.getState().values[leather]).toBe(0.51);
    expect(canEdit(policy.fields.get(leather)!, policy, store.getState().values)).toContain(
      "Enable leather",
    );
    expect(draftIssues(policy, store.getState().values)).toMatchObject([
      { id: leather, layer: "applicability" },
    ]);
    expect(exportDraft(policy, store.getState().values, true).ok).toBe(false);
    controller.reset([leather]);
    expect(exportDraft(policy, store.getState().values, true).ok).toBe(true);
    expect(
      draftIssues(policy, { [back]: 1.1, "fusion.fitClearance": 0.33, "preview.fitY": 0.4 }),
    ).toHaveLength(2);
    const field = policy.fields.get("engineering.grooveDepth")!;
    const impact = draftImpact(index, field);
    expect(impact.components).toContain("Camera_Frame");
    expect(impact.measurements).toContain("groove.depth");
    expect(impact.findings.length).toBeGreaterThan(0);
    expect(impact.findings.every((id) => index.findings.has(id))).toBe(true);
  });

  it("round-trips exact overrides and rejects archive credentials, foreign pins and unknown fields", async () => {
    const { policy, store, library } = await setup();
    const controller = store.getState();
    controller.createDraft();
    controller.setEnabled(true);
    controller.edit(back, 1.01234567890123);
    controller.setManual("engineering.manualOpening", true);
    controller.setManual("engineering.grooveWidth", true);
    const result = exportDraft(policy, store.getState().values, false);
    if (!result.ok) throw new Error(result.issue.message);
    const { value } = result;
    expect(value.exportIntent).toEqual([]);
    expect(value.configuration.reference).toBeUndefined();
    expect(value.configuration.overrides).toEqual({});
    expect(importDraft(policy, JSON.parse(JSON.stringify(value)))).toEqual({
      ok: true,
      value: store.getState().values,
    });
    expect(await draftRequestIdentity(value)).toBe(
      await draftRequestIdentity(structuredClone(value)),
    );
    expect(importDraft(policy, library.request)).toMatchObject({ issue: { layer: "permission" } });
    expect(importDraft(policy, { ...value, schemaVersion: "1.0.1" }).ok).toBe(false);
    expect(importDraft(policy, { ...value, requestSha: "unknown" }).ok).toBe(false);
    for (const configuration of [
      { ...value.configuration, reference: library.configuration.reference },
      {
        ...value.configuration,
        profileRef: { ...value.configuration.profileRef, id: "synthetic.phone" },
      },
      {
        ...value.configuration,
        templateRef: { ...value.configuration.templateRef, revision: "2.0.0" },
      },
      { ...value.configuration, overrides: { phoneProfile: { "fusion.phoneWidth": 95 } } },
    ])
      expect(importDraft(policy, { ...value, configuration }).ok).toBe(false);
    for (const [id, input] of [
      ["fusion.phoneWidth", 100],
      ["engine.unknown", 1],
      [back, "0.9"],
      [enableLeather, 0],
      ["engineering.manualOpening", { width: 33, height: 40, center: { x: 20, y: 22, z: 3 } }],
      ["camera-system.strategy", "customContour"],
    ])
      expect(
        importDraft(policy, {
          ...value,
          calculationPolicy: { mode: "engineering", trialInputs: { [String(id)]: input } },
        }).ok,
      ).toBe(false);
    expect((await service.requestGeometryPlan(value)).ok).toBe(false);
  });

  it("restores validated local overrides without history and handles damaged or different revisions", async () => {
    const { policy } = await setup();
    localStorage.removeItem(draftStorageKey);
    const create = () => createEngineeringDraftStore(() => localStorage);
    const a = create();
    a.getState().mount(policy);
    a.getState().createDraft();
    a.getState().setEnabled(true);
    a.getState().edit(back, 1.2);
    const b = create();
    b.getState().mount(policy);
    expect(b.getState()).toMatchObject({
      created: true,
      enabled: true,
      values: { [back]: 1.2 },
      past: [],
    });
    expect(localStorage.getItem(draftStorageKey)).not.toContain('"GeometryPlan"');
    const wrong = create();
    wrong.getState().mount({ ...policy, referenceSha: "different" });
    expect(wrong.getState().recovery).toContain("incompatible");
    b.getState().discard();
    expect(localStorage.getItem(draftStorageKey)).toBeNull();
    localStorage.setItem(draftStorageKey, "{bad");
    const broken = create();
    broken.getState().mount(policy);
    expect(broken.getState().created).toBe(false);
    expect(broken.getState().recovery).toContain("could not be read");
    localStorage.removeItem(draftStorageKey);
  });

  it("sends the browser-generated contract through the real Python CLI without archive approval", async () => {
    const { policy, store } = await setup();
    const state = store.getState();
    state.createDraft();
    state.setEnabled(true);
    state.edit(back, 0.1);
    state.edit(leather, 0.51);
    state.edit("engineering.grooveDepth", 0.35);
    state.setManual("engineering.manualOpening", true);
    const width = getDraftParts("manualOpening")[0]!;
    state.finishInput("engineering.manualOpening", width, "35,52");
    const result = exportDraft(policy, store.getState().values, true);
    if (!result.ok) throw new Error(result.issue.message);
    const response: GeometryPlan = JSON.parse(cli(["-"], result.value));
    expect(response.type).toBe("GeometryPlan");
    expect(response.readiness.calculation).toBe("failed");
    expect(response.input.calculationPolicy.trialInputs).toEqual(store.getState().values);
    expect(response.provenance.archivedBinding).toBeNull();
    expect(
      response.validation.records.every(
        ({ result }) => result.policyOutcome !== "allowedExperimental",
      ),
    ).toBe(true);
    expect(response.readiness.production).toBe("blocked");
  }, 70000);
});
