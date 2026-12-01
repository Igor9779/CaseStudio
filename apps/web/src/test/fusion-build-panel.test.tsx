import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { resolve } from "node:path";
import { act, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { validateContract } from "@case-studio/config-schema";
import type { GeometryPlan, JsonValue } from "@case-studio/config-schema";
import { afterEach, beforeAll, expect, it } from "vitest";
import { FusionBuildPanel } from "../components/engineering/FusionBuildPanel";
import { useConfiguration } from "../stores/configuration";
import { useEngineeringDraft } from "../stores/engineering-draft";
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
