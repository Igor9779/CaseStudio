import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { act, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { validateContract } from "@case-studio/config-schema";
import type {
  BuildResult,
  FusionBridgeReport,
  FusionNativeBodyReport,
  FusionNativeCheck,
  GeometryPlan,
  JsonValue,
} from "@case-studio/config-schema";
import { afterEach, beforeAll, expect, it } from "vitest";
import { App } from "../app/App";
import { FusionBuildPanel } from "../components/engineering/FusionBuildPanel";
import { createFixtureService } from "../services/reference-fixture";
import { useConfiguration } from "../stores/configuration";
import { useEngineeringDraft } from "../stores/engineering-draft";
import { useFusionBuilds } from "../stores/fusion-builds";
import { useLiveCalculation } from "../stores/live-calculation";
import { contractIdentity } from "@case-studio/shared/request-identity";
import request from "../../../../docs/architecture/examples/geometry-request.json";
import fixture from "../services/fixtures/iphone16-v64.json";

let real: GeometryPlan;
let partial: GeometryPlan;
let archived: GeometryPlan;

const now = "2026-12-01T00:00:00.000Z";
const jobId = "45f6eb81-0798-4626-b57d-d6b97294af90";

function parse(raw: unknown) {
  const checked = validateContract("GeometryPlan", raw);
  if (!checked.ok) throw new Error("Expected an actual GeometryPlan fixture.");
  return checked.value;
}

function calculate(trialInputs: Record<string, JsonValue>) {
  const checked = JSON.parse(
    execFileSync(
      process.execPath,
      [resolve("../../scripts/python-tests.mjs"), "geometryPlan", "-"],
      {
        input: JSON.stringify({
          ...request,
          calculationPolicy: { mode: "engineering", trialInputs },
          exportIntent: [{ format: "json", targetRole: "assembly" }],
        }),
        encoding: "utf8",
        maxBuffer: 4 * 1024 * 1024,
        timeout: 65000,
      },
    ),
  );
  return parse(checked);
}

beforeAll(() => {
  // The complete TPU-only calculation keeps the DOM suite independent of frame-sweep duration.
  real = calculate({ "camera-system.frameEnabled": false });
  partial = calculate({ "v64.LEATHER": 0.7 });
  archived = parse(fixture);
}, 80000);

afterEach(() => {
  useLiveCalculation.setState(useLiveCalculation.getInitialState(), true);
  useConfiguration.setState(useConfiguration.getInitialState(), true);
  useEngineeringDraft.setState(useEngineeringDraft.getInitialState(), true);
  useFusionBuilds.setState(useFusionBuilds.getInitialState(), true);
});

function install(plan: GeometryPlan) {
  useConfiguration.setState({ last: { plan: archived, revision: 0 } });
  useEngineeringDraft.setState({
    created: true,
    revision: 3,
    values: plan.input.calculationPolicy.trialInputs ?? {},
  });
  useLiveCalculation.setState({
    last: {
      plan,
      json: JSON.stringify(plan),
      transferMs: 0,
      clientValidationMs: 0,
      receivedAt: 0,
      frontendMs: null,
      revision: 3,
      modified: true,
      job: {
        id: jobId,
        status: plan.readiness.calculation === "partial" ? "partial" : "completed",
        requestSha256: createHash("sha256")
          .update(
            contractIdentity({
              ...request,
              calculationPolicy: plan.input.calculationPolicy,
              exportIntent: [{ format: "json", targetRole: "assembly" }],
            }),
          )
          .digest("hex"),
        resultSha256: plan.identity.resultSha256,
        createdAt: now,
        startedAt: now,
        finishedAt: now,
        error: null,
        timings: null,
        hasResult: true,
      },
    },
  });
}

it("requires explicit acknowledgement and a physical target for the real current plan", async () => {
  install(real);
  const user = userEvent.setup();
  render(<FusionBuildPanel />);
  const prepare = screen.getByRole<HTMLButtonElement>("button", { name: "Prepare Fusion Build" });
  expect(prepare.disabled).toBe(true);
  expect((screen.getByRole("checkbox", { name: "TPU_Case" }) as HTMLInputElement).checked).toBe(
    true,
  );
  const confirmed = screen.getByRole("checkbox", { name: /I acknowledge/ });
  await user.click(confirmed);
  expect(prepare.disabled).toBe(false);
  expect(screen.queryByRole("checkbox", { name: "Camera_Frame" })).toBeNull();
  await user.click(screen.getByRole("checkbox", { name: "TPU_Case" }));
  expect(prepare.disabled).toBe(true);
});

it("blocks an old revision and a real partial result", () => {
  install(real);
  render(<FusionBuildPanel />);
  act(() => useEngineeringDraft.setState({ revision: 4 }));
  expect(
    screen.getByText("Calculate the current draft before preparing a Fusion package."),
  ).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Prepare Fusion Build" })).toBeNull();
  act(() => install(partial));
  expect(
    screen.getByText("A complete geometry-pass calculation is required for Fusion preflight."),
  ).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Prepare Fusion Build" })).toBeNull();
});

function installReport() {
  const id = "build." + jobId;
  const pin = {
    schemaVersion: real.schemaVersion,
    engineVersion: real.engineVersion,
    inputSha256: real.identity.inputSha256,
    resultSha256: real.identity.resultSha256,
  };
  const result: BuildResult = {
    type: "BuildResult",
    schemaVersion: "1.0.0",
    requestId: id,
    projectVersionId: "draft." + jobId,
    engineVersion: real.engineVersion,
    inputSha256: pin.inputSha256,
    mode: "experimental",
    status: "partial",
    startedAt: now,
    finishedAt: now,
    stages: [{ stage: "schema", status: "pass" }],
    verification: {
      schema: "pass",
      nativeBRep: "notRun",
      mathematics: "notRun",
      physicalFit: "notRun",
    },
    resolvedParameters: [],
    components: [],
    checks: [],
    exports: [],
    errors: [],
    warnings: [],
  };
  const manifestHash = "b".repeat(64);
  const preflight: FusionBridgeReport = {
    type: "FusionBridgeReport",
    schemaVersion: "1.0.0",
    bridgeVersion: "1.0.0",
    manifestSha256: manifestHash,
    geometryPlanRef: pin,
    preflight: "pass",
    nativeBuild: "notRun",
    operations: [
      {
        id: "op.case.component",
        kind: "createComponent",
        componentRef: "TPU_Case",
        plannedStatus: "planned",
        implementation: "notImplemented",
        status: "unsupported",
        blockedBy: [],
      },
    ],
    result,
  };
  // A presentation fixture with no claimed CAD bodies or native measurements.
  const pendingCheck = (name: string): FusionNativeCheck => ({
    id: "native." + name,
    status: "notRun",
    detail: "No observation.",
  });
  const native: FusionNativeBodyReport = {
    type: "FusionNativeBodyReport",
    schemaVersion: "1.0.0",
    bridgeVersion: "1.1.0",
    executorVersion: "1.0.0",
    mode: "nativeBodyPrototype",
    preflight,
    nativeBuild: "failed",
    nativeBRep: "notRun",
    production: "blocked",
    component: "TPU_Case",
    stage: "preparation",
    runtime: { fusionVersion: "offline-test", pythonVersion: "3.14" },
    operations: [{ id: "op.case.component", status: "blocked", blockedBy: [] }],
    measurements: [
      {
        id: "body.width",
        unit: "mm",
        expected: 74.23,
        actual: null,
        deviation: null,
        tolerance: 0.03,
        toleranceSource: "native-body-prototype.dimension.v1",
        status: "notRun",
      },
    ],
    checks: [
      pendingCheck("topology"),
      pendingCheck("overlap"),
      pendingCheck("cavity"),
      pendingCheck("dimensions"),
      pendingCheck("transitions"),
    ],
    result: {
      ...result,
      status: "failed",
      errors: [
        {
          code: "native.document",
          stage: "nativeBRep",
          retryable: true,
          message: "Document could not be created.",
        },
      ],
    },
  };
  const job = useLiveCalculation.getState().last!.job;
  const filePin = { sha256: "a".repeat(64), bytes: 1000 };
  useFusionBuilds.setState({
    last: {
      id,
      manifestSha256: manifestHash,
      createdAt: now,
      expiresAt: now,
      packageBytes: 2000,
      report: native,
      manifest: {
        bridgeProtocol: "1.0.0",
        requestId: id,
        calculationJobId: job.id,
        calculationRequestSha256: job.requestSha256,
        draftRevision: 3,
        geometryPlanRef: pin,
        policy: "experimentalPreflight",
        acknowledgement: "experimental-preflight-v1",
        targetComponents: ["TPU_Case"],
        files: { "build-request.json": filePin, "geometry-plan.json": filePin },
      },
    },
  });
  return native;
}

it("shows imported prototype errors, operation states and unavailable measurements separately", async () => {
  install(real);
  installReport();
  render(<FusionBuildPanel />);
  expect(screen.getByText("failed")).toBeTruthy();
  expect(screen.getByRole("alert").textContent).toContain("Document could not be created.");
  expect(screen.getByText(/0 completed · 1 remaining/)).toBeTruthy();
  const user = userEvent.setup();
  await user.click(screen.getByText("Measurements and deviations"));
  expect(screen.getByRole("row", { name: /body.width 74.23 — — 0.03 mm notRun/ })).toBeTruthy();
  await user.click(screen.getByText("CAD operations"));
  expect(screen.getByText("op.case.component · createComponent · blocked")).toBeTruthy();
});

it("keeps the full-case BRep result separate from a matching imported prototype in Inspector", async () => {
  const service = createFixtureService(async () => fixture);
  render(
    <MemoryRouter initialEntries={["/workspace/export"]}>
      <App service={service} />
    </MemoryRouter>,
  );
  await waitFor(() => expect(useEngineeringDraft.getState().policy).toBeTruthy());
  const inspector = within(screen.getByRole("complementary", { name: "Workspace inspector" }));
  const base = () => inspector.getByText("TPU base body BRep").nextElementSibling?.textContent;
  const full = () => inspector.getByText("Full case BRep").nextElementSibling?.textContent;
  expect(base()).toBe("Not run");
  expect(full()).toBe("Not run");

  act(() => {
    install(real);
    const report = installReport();
    const entry = useFusionBuilds.getState().last!;
    // Model an imported pass at the presentation boundary.
    useFusionBuilds.setState({
      last: {
        ...entry,
        report: { ...report, nativeBuild: "bodyBuilt", nativeBRep: "pass" },
      },
    });
  });
  expect(base()).toBe("Pass");
  expect(full()).toBe("Not run");
  expect(inspector.getByText("Production").nextElementSibling?.textContent).toBe("Blocked");

  const current = useLiveCalculation.getState().last!;
  act(() =>
    useLiveCalculation.setState({
      last: { ...current, job: { ...current.job, id: "00000000-0000-4000-8000-000000000001" } },
    }),
  );
  expect(base()).toBe("Not run");
  act(() => useLiveCalculation.setState({ last: current }));
  expect(base()).toBe("Pass");
  act(() => useEngineeringDraft.setState({ revision: 4 }));
  expect(base()).toBe("Not run");
  expect(full()).toBe("Not run");
});
