import { renderHook, act } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { validateContract } from "@case-studio/config-schema";
import type { GeometryCalculationRequest } from "@case-studio/config-schema";
import type { CalculationJob, JobStatus } from "@case-studio/shared/local-calculation";
import { draftRequestIdentity } from "../domain/configuration-draft";
import { createHttpCalculationService } from "../services/http-calculation";
import type { LiveService } from "../services/http-calculation";
import { createFixtureService } from "../services/reference-fixture";
import {
  createLiveCalculationStore,
  useLiveCalculation,
  useWorkspacePlan,
} from "../stores/live-calculation";
import { useConfiguration } from "../stores/configuration";
import { useEngineeringDraft } from "../stores/engineering-draft";
import fixture from "../services/fixtures/iphone16-v64.json";

const reference = createFixtureService(async () => fixture);
function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}
function parsedPlan() {
  const plan = validateContract("GeometryPlan", fixture);
  if (!plan.ok) throw new Error("Test fixture schema mismatch.");
  return plan.value;
}

async function example(): Promise<GeometryCalculationRequest> {
  const { profileRef, schemaVersion, catalogRef, templateRef, type } = (
    await reference.loadReferenceLibrary()
  ).configuration;
  return {
    type: "GeometryCalculationRequest",
    schemaVersion,
    configuration: { profileRef, schemaVersion, catalogRef, templateRef, type, overrides: {} },
    calculationPolicy: { mode: "engineering", trialInputs: { "fusion.wallThickness": 1.8 } },
    validationPolicy: (await reference.loadReferenceLibrary()).request.validationPolicy,
    exportIntent: [{ format: "json", targetRole: "assembly" }],
  };
}

const firstId = "2c1de4d1-b976-47cb-bf0f-41bbf486af01";
const secondId = "2c1de4d1-b976-47cb-bf0f-41bbf486af02";
function job(identity: string, id = firstId, status: JobStatus = "completed"): CalculationJob {
  return {
    id,
    status,
    requestSha256: identity,
    createdAt: "2026-12-01T18:00:00Z",
    startedAt: "2026-12-01T18:00:00Z",
    finishedAt: status === "running" ? null : "2026-12-01T18:00:01Z",
    error: null,
    timings: null,
    hasResult: status === "completed" || status === "partial",
    resultSha256:
      status === "completed" || status === "partial" ? fixture.identity.resultSha256 : null,
  };
}

describe("HTTP calculation client", () => {
  it("distinguishes a network outage, missing Python and incompatible versions", async () => {
    const payload = {
      api: "ready",
      protocolVersion: 1,
      engine: {
        status: "unavailable",
        error: { code: "engine.unavailable", detail: "Python missing" },
      },
    };
    const service = createHttpCalculationService(
      vi
        .fn()
        .mockResolvedValueOnce(Response.json(payload))
        .mockResolvedValueOnce(Response.json({ ...payload, protocolVersion: 4 }))
        .mockRejectedValueOnce(new TypeError("Network")),
    );
    expect(await service.health()).toEqual(payload);
    await expect(service.health()).rejects.toMatchObject({ problem: { code: "service.version" } });
    await expect(service.health()).rejects.toMatchObject({
      problem: { code: "service.unavailable" },
    });
  });

  it("submits the immutable request with JSON and rejects incompatible or corrupt outputs", async () => {
    const request = await example();
    const identity = await draftRequestIdentity(request);
    const requestSpy = vi
      .fn()
      .mockResolvedValueOnce(Response.json(job(identity)))
      .mockResolvedValueOnce(Response.json({ wrong: true }))
      .mockResolvedValueOnce(Response.json(fixture))
      .mockResolvedValueOnce(
        new Response("{bad", { headers: { "Content-Type": "application/json" } }),
      );
    const service = createHttpCalculationService(requestSpy);
    expect((await service.submit(request)).requestSha256).toBe(identity);
    expect(requestSpy).toHaveBeenCalledWith(
      "/api/calculations",
      expect.objectContaining({
        method: "POST",
        credentials: "omit",
        headers: { "Content-Type": "application/json", "X-Case-Studio": "1" },
        body: JSON.stringify(request),
      }),
    );
    await expect(service.status(firstId)).rejects.toMatchObject({
      problem: { code: "service.jobContract" },
    });
    await expect(service.result(job(identity), request)).rejects.toMatchObject({
      problem: { code: "plan.binding" },
    });
    await expect(service.result(job(identity), request)).rejects.toMatchObject({
      problem: { code: "service.json" },
    });
  });
});

describe("live result state", () => {
  it("cancels and ignores a late status from a previous job after a new result", async () => {
    const request = await example();
    const identity = await draftRequestIdentity(request);
    const polling = deferred<CalculationJob>();
    const entered = deferred<void>();
    const first = job(identity, firstId, "running");
    const last = job(identity, secondId);
    const plan = parsedPlan();
    const service: LiveService = {
      kind: "local-service",
      loadReferenceLibrary: reference.loadReferenceLibrary,
      requestGeometryPlan: reference.requestGeometryPlan,
      health: async () => ({ api: "ready", protocolVersion: 1, engine: { status: "checking" } }),
      submit: vi.fn().mockResolvedValueOnce(first).mockResolvedValueOnce(last),
      async status() {
        entered.resolve();
        return polling.promise;
      },
      cancel: async () => job(identity, firstId, "cancelled"),
      result: async () => ({
        plan,
        json: JSON.stringify(plan),
        transferMs: 10,
        clientValidationMs: 2,
      }),
    };
    const store = createLiveCalculationStore(async () => {});
    const pending = store.getState().calculate(service, request, 1);
    await entered.promise;
    await store.getState().cancel(service);
    expect(store.getState().lastStatus).toBe("cancelled");
    await store.getState().calculate(service, request, 2);
    polling.resolve(job(identity));
    await pending;
    expect(store.getState().last).toMatchObject({ job: { id: secondId }, revision: 2 });
  });

  it("binds displayed plans to draft revisions and labels results from older inputs", () => {
    const archive = parsedPlan();
    const dynamic = { ...archive, identity: { ...archive.identity, resultSha256: "c".repeat(64) } };
    const configuration = useConfiguration.getInitialState();
    const draft = useEngineeringDraft.getInitialState();
    const calculation = useLiveCalculation.getInitialState();
    useConfiguration.setState({ ...configuration, last: { plan: archive, revision: 0 } }, true);
    useEngineeringDraft.setState(
      { ...draft, created: true, revision: 1, values: { "fusion.wallThickness": 1.8 } },
      true,
    );
    useLiveCalculation.setState(
      {
        ...calculation,
        last: {
          plan: dynamic,
          job: job("0".repeat(64)),
          revision: 1,
          modified: true,
          json: "data",
          receivedAt: performance.now(),
          transferMs: 2,
          clientValidationMs: 1,
          frontendMs: null,
        },
      },
      true,
    );
    const { result, unmount } = renderHook(() => useWorkspacePlan());
    expect(result.current.source).toBe("current");
    act(() =>
      useEngineeringDraft.setState({ revision: 2, values: { "fusion.wallThickness": 1.9 } }),
    );
    expect(result.current).toMatchObject({
      source: "previous",
      plan: { identity: { resultSha256: "c".repeat(64) } },
    });
    act(() => useEngineeringDraft.setState({ revision: 3, values: {} }));
    expect(result.current).toMatchObject({
      source: "reference",
      plan: { identity: archive.identity },
    });
    unmount();
    useConfiguration.setState(configuration, true);
    useEngineeringDraft.setState(draft, true);
    useLiveCalculation.setState(calculation, true);
  });
});
