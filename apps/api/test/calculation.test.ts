import { spawnSync } from "node:child_process";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { once } from "node:events";
import { get as httpGet } from "node:http";
import { setTimeout as delay } from "node:timers/promises";
import { afterAll, beforeAll, describe, expect, it } from "vitest";
import type { GeometryCalculationRequest, GeometryPlan } from "@case-studio/config-schema";
import { isActiveJob } from "@case-studio/shared/local-calculation";
import type { CalculationHealth, CalculationJob } from "@case-studio/shared/local-calculation";
import { loopback, projectRoot, readConfig } from "../src/config.js";
import { createEngineProbe } from "../src/engine.js";
import { createHttpApp } from "../src/http.js";
import { createFusionBuilds } from "../src/fusion-builds.js";
import { validateContract } from "@case-studio/config-schema";
import { createJobQueue } from "../src/jobs.js";
import { createPythonRunner } from "../src/python-runner.js";
import {
  checkPlan,
  checkRequest,
  parseEngineJson,
  readDraftPolicy,
  sha256,
} from "../src/validation.js";

const signal = () => new AbortController().signal;
let policy: Awaited<ReturnType<typeof readDraftPolicy>>;
let sample: GeometryCalculationRequest;
const config = readConfig();

beforeAll(async () => {
  policy = await readDraftPolicy();
  sample = { ...policy.request, exportIntent: [{ format: "json", targetRole: "assembly" }] };
});

function trial(
  trialInputs: NonNullable<GeometryCalculationRequest["calculationPolicy"]["trialInputs"]>,
) {
  return { ...sample, calculationPolicy: { mode: "engineering", trialInputs } } as const;
}
async function setup(overrides: Partial<typeof config> = {}) {
  const settings = { ...config, ...overrides, allowedHosts: new Set<string>() };
  const runner = createPythonRunner(settings);
  const engine = createEngineProbe(runner, policy);
  const jobs = createJobQueue(settings, runner, engine);
  const builds = createFusionBuilds(settings.python, jobs);
  const server = createHttpApp(settings, policy, engine, jobs, builds).listen(0, loopback);
  await once(server, "listening");
  const address = server.address();
  if (!address || typeof address === "string") throw new Error("Loopback test server unavailable.");
  const host = `${loopback}:${address.port}`;
  settings.allowedHosts.add(host);
  const path = `http://${host}`;
  return {
    engine,
    get: (suffix: string, headers?: HeadersInit) =>
      fetch(path + suffix, { ...(headers ? { headers } : {}) }),
    async getStatusWithHost(authority: string) {
      return new Promise<number | undefined>((resolve, reject) => {
        const stream = httpGet(path + "/api/health", { headers: { Host: authority } }, (res) => {
          res.resume();
          resolve(res.statusCode);
        });
        stream.on("error", reject);
      });
    },
    post: (suffix: string, body: unknown, headers: HeadersInit = {}) =>
      fetch(path + suffix, {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Case-Studio": "1", ...headers },
        body: JSON.stringify(body),
      }),
    async close() {
      const closed = new Promise<void>((resolve) => server.close(() => resolve()));
      server.closeAllConnections();
      await Promise.all([closed, jobs.close(), runner.close(), builds.close()]);
    },
  };
}

async function completed(api: Awaited<ReturnType<typeof setup>>, id: string) {
  const deadline = Date.now() + config.pythonTimeoutMs + 10000;
  while (Date.now() < deadline) {
    const status = await api.get(`/api/calculations/${id}`);
    expect(status.ok).toBe(true);
    const job: CalculationJob = await status.json();
    if (!isActiveJob(job.status)) return job;
    await delay(100);
  }
  throw new Error("The test job did not finish.");
}

describe("real loopback and Python", () => {
  let api: Awaited<ReturnType<typeof setup>>;
  let nominalJob: Promise<CalculationJob> | undefined;
  function getNominalJob() {
    return (nominalJob ??= (async () => {
      const request = trial({});
      const response = await api.post("/api/calculations", request);
      expect(response.status).toBe(202);
      const queued: CalculationJob = await response.json();
      expect(queued.requestSha256).toBe(sha256(request));
      expect(response.headers.get("location")).toBe(`/api/calculations/${queued.id}`);
      return completed(api, queued.id);
    })());
  }
  beforeAll(async () => {
    api = await setup();
    await api.engine.refresh();
  }, 20000);
  afterAll(async () => {
    await api?.close();
  });

  it("reports the HTTP server and the available Python contracts independently", async () => {
    const health: CalculationHealth = await (await api.get("/api/health")).json();
    expect(health).toMatchObject({
      api: "ready",
      protocolVersion: 1,
      engine: { status: "ready", schemaVersion: "1.0.0" },
    });
    const capabilities = await (await api.get("/api/capabilities")).json();
    expect(capabilities.library.template.id).toBe("universal-leather-case");
    expect(capabilities.library.engineeringTrialInputs).toContain("engineering.manualOpening");
  });

  it("enforces Host, Origin, Fetch Metadata, JSON type, request size and methods", async () => {
    expect(await api.getStatusWithHost("example.invalid")).toBe(403);
    expect((await api.get("/api/health", { Origin: "https://example.invalid" })).status).toBe(403);
    expect((await api.get("/api/health", { "Sec-Fetch-Site": "cross-site" })).status).toBe(403);
    expect((await api.post("/api/calculations", sample, { "X-Case-Studio": "0" })).status).toBe(
      415,
    );
    expect(
      (await api.post("/api/calculations", sample, { "Content-Type": "text/plain" })).status,
    ).toBe(415);
    expect((await api.post("/api/calculations", " ".repeat(config.requestBytes))).status).toBe(413);
    expect((await api.get("/api/unknown")).status).toBe(404);
    expect((await api.get("/api/calculations/missing/result")).status).toBe(404);
  });

  it("rejects bad types, unknown IDs, foreign pins, planned values, inactive conflicts and archive exceptions", async () => {
    const cases = [
      [trial({ "fusion.wallThickness": "1.8" }), 422],
      [trial({ "unknown.id": 1.8 }), 403],
      [trial({ "fusion.phoneWidth": 80 }), 403],
      [trial({ "camera-system.strategy": "capsule" }), 422],
      [trial({ "camera-system.frameEnabled": false, "engineering.grooveDepth": 0.25 }), 422],
      [{ ...sample, geometry: {} }, 422],
      [
        {
          ...sample,
          configuration: {
            ...sample.configuration,
            profileRef: { ...sample.configuration.profileRef, id: "synthetic.other" },
          },
        },
        403,
      ],
      [{ ...sample, calculationPolicy: { mode: "reference" } }, 403],
    ] as const;
    for (const [value, status] of cases)
      expect((await api.post("/api/calculations", value)).status).toBe(status);
  });

  it(
    "runs the actual unchanged dynamic pipeline with the nominal groove regression",
    async () => {
      const request = trial({});
      const job = await getNominalJob();
      expect(job.status).toBe("completed");
      expect(job.timings?.pipelineMs).toBeGreaterThan(0);
      const result = await api.get(`/api/calculations/${job.id}/result`);
      const bytes = Buffer.from(await result.arrayBuffer());
      const plan = checkPlan(bytes, request, "1.0.0");
      expect(plan.identity.resultSha256).toBe(job.resultSha256);
      expect(plan.provenance.archivedBinding).toBeNull();
      expect(
        plan.validation.records.find(
          ({ result: row }) => row.checkId === "optics.flash.rear-flash.outer-screen",
        )?.result.measured,
      ).toBeCloseTo(0.08614897694729073, 9);
      expect(plan.readiness.production).toBe("blocked");
      expect(() => checkPlan(bytes, trial({ "fusion.wallThickness": 1.8 }), "1.0.0")).toThrow(
        /binding/,
      );
      plan.readiness.production = "eligible";
      expect(() => checkPlan(Buffer.from(JSON.stringify(plan)), request, "1.0.0")).toThrow(
        /SHA-256/,
      );
    },
    config.pythonTimeoutMs + 15000,
  );

  it("keeps a failed job for inspection and expires it without retaining corrupt output", async () => {
    const queue = createJobQueue(
      { ...config, retentionMs: 30 },
      {
        calculate: async () => ({
          stdout: Buffer.from("{corrupt"),
          timings: { launchMs: 0, pythonMs: 1, pipelineMs: null, serializationMs: null },
        }),
      },
      api.engine,
    );
    try {
      const job = queue.submit(sample);
      await Promise.resolve();
      expect(queue.status(job.id)).toMatchObject({
        status: "failed",
        hasResult: false,
        error: { code: "engine.invalidJson" },
      });
      expect(() => queue.result(job.id)).toThrow(/no validated GeometryPlan/);
      await delay(60);
      expect(() => queue.status(job.id)).toThrow(/retention period expired/);
    } finally {
      await queue.close();
    }
  });

  it("serves an authentic partial plan for 0.70 mm leather and retains the computed body", async () => {
    const request = trial({ "v64.LEATHER": 0.7 });
    const job: CalculationJob = await (await api.post("/api/calculations", request)).json();
    const done = await completed(api, job.id);
    expect(done.status).toBe("partial");
    const plan: GeometryPlan = await (await api.get(`/api/calculations/${job.id}/result`)).json();
    expect(plan.geometry.body).not.toBeNull();
    expect(plan.geometry.camera).toBeNull();
    expect(plan.diagnostics.map(({ code }) => code)).toContain("stack.envelope");
  }, 20000);
  it(
    "prepares and downloads a real package and imports an independently generated bound BuildResult",
    async () => {
      const done = await getNominalJob();
      const intent = {
        calculationJobId: done.id,
        calculationRequestSha256: done.requestSha256,
        resultSha256: done.resultSha256,
        draftRevision: 3,
        targetComponents: ["TPU_Case", "Camera_Frame"],
        acknowledgement: "experimental-preflight-v1",
      };
      expect(
        (await api.post("/api/builds/prepare", { ...intent, acknowledgement: "" })).status,
      ).toBe(422);
      expect(
        (await api.post("/api/builds/prepare", { ...intent, resultSha256: "a".repeat(64) })).status,
      ).toBe(409);
      const response = await api.post("/api/builds/prepare", intent);
      expect(response.status).toBe(201);
      const summary = await response.json();
      expect(summary.report).toBeNull();
      expect((await api.get(`/api/builds/${summary.id}`)).status).toBe(200);
      const download = await api.get(`/api/builds/${summary.id}/package`);
      expect(download.headers.get("content-disposition")).toContain(".build.json");
      const raw = await download.text();
      const packageResult = validateContract("FusionBuildPackage", JSON.parse(raw));
      if (!packageResult.ok) throw new Error("Expected an issued Build Package.");
      expect(packageResult.value.files["geometry-plan.json"]).toBe(
        await (await api.get(`/api/calculations/${done.id}/result`)).text(),
      );
      const verify = spawnSync(
        config.python,
        [
          "-I",
          "-B",
          join(projectRoot, "fusion-bridge/CaseStudioFusionBridge/preflight_cli.py"),
          "-",
        ],
        { input: raw, encoding: "utf8", timeout: 20000, maxBuffer: 65536 },
      );
      expect(verify.status, verify.stderr).toBe(0);
      const imported = await (
        await api.post(`/api/builds/${summary.id}/result`, JSON.parse(verify.stdout))
      ).json();
      expect(imported.report).toMatchObject({
        preflight: "pass",
        nativeBuild: "notRun",
        result: { status: "partial", exports: [] },
      });
      expect(imported.report.operations).toHaveLength(41);
      const second = await (
        await api.post("/api/builds/prepare", { ...intent, targetComponents: ["TPU_Case"] })
      ).json();
      expect((await api.post(`/api/builds/${second.id}/result`, imported.report)).status).toBe(409);
      expect(
        (
          await api.post(`/api/builds/${summary.id}/result`, {
            ...imported.report,
            nativeBuild: "success",
          })
        ).status,
      ).toBe(422);
    },
    config.pythonTimeoutMs + 45000,
  );

  it("rejects experimental package preparation for an authentic partial plan", async () => {
    const job: CalculationJob = await (
      await api.post("/api/calculations", trial({ "v64.LEATHER": 0.7 }))
    ).json();
    const done = await completed(api, job.id);
    expect(done.status).toBe("partial");
    const response = await api.post("/api/builds/prepare", {
      calculationJobId: done.id,
      calculationRequestSha256: done.requestSha256,
      resultSha256: done.resultSha256,
      draftRevision: 2,
      targetComponents: ["TPU_Case"],
      acknowledgement: "experimental-preflight-v1",
    });
    expect(response.status).toBe(409);
    expect(await response.json()).toMatchObject({ error: { code: "build.calculation" } });
  }, 20000);

  it(
    "imports a bound native failure report and rejects foreign, stale or altered evidence",
    async () => {
      const job = await getNominalJob();
      const intent = {
        calculationJobId: job.id,
        calculationRequestSha256: job.requestSha256,
        resultSha256: job.resultSha256,
        draftRevision: 5,
        targetComponents: ["TPU_Case"],
        acknowledgement: "experimental-preflight-v1",
      };
      const prepared = await api.post("/api/builds/prepare", intent);
      expect(prepared.status).toBe(201);
      const summary = await prepared.json();
      expect(Date.parse(summary.expiresAt) - Date.parse(summary.createdAt)).toBeGreaterThanOrEqual(
        60 * 60 * 1000,
      );
      const raw = await (await api.get(`/api/builds/${summary.id}/package`)).text();
      // The real Python preflight and orchestrator produce diagnostics before any CAD entity exists.
      const run = spawnSync(
        config.python,
        [
          "-I",
          "-B",
          "-c",
          `
import json
import sys
sys.path[:0] = ["fusion-bridge/CaseStudioFusionBridge", "cad-engine"]
from bridge.native_executor import execute_native
from bridge.native_plan import describe
from bridge.protocol import preflight_and_plan

class Offline:
    def new_document(self, request_id):
        raise RuntimeError("Offline test did not create a CAD document.")
    def runtime_info(self):
        return {"fusionVersion": "offline-test", "pythonVersion": "offline-test"}

report, manifest, plan = preflight_and_plan(sys.stdin.buffer.read())
print(json.dumps(execute_native(report, describe(plan, manifest["targetComponents"]), Offline())))
`,
        ],
        { cwd: projectRoot, input: raw, encoding: "utf8", timeout: 20000, maxBuffer: 65536 },
      );
      expect(run.status, run.stderr).toBe(0);
      const checked = validateContract("FusionNativeBodyReport", JSON.parse(run.stdout));
      if (!checked.ok) throw new Error(JSON.stringify(checked.issues));
      const report = checked.value;
      const route = `/api/builds/${summary.id}/result`;
      const accepted = await api.post(route, report);
      expect(accepted.status, await accepted.clone().text()).toBe(200);
      expect(await accepted.json()).toMatchObject({
        report: {
          type: "FusionNativeBodyReport",
          nativeBuild: "failed",
          nativeBRep: "notRun",
          production: "blocked",
          stage: "preparation",
          result: { status: "failed", components: [], exports: [] },
        },
      });
      const second = await (await api.post("/api/builds/prepare", intent)).json();
      expect((await api.post(`/api/builds/${second.id}/result`, report)).status).toBe(409);
      const altered = structuredClone(report);
      altered.measurements[0]!.expected = 1;
      expect(await (await api.post(route, altered)).json()).toMatchObject({
        error: { code: "build.nativeEvidence" },
      });
      const stale = structuredClone(report);
      const older = new Date(Date.parse(report.result.startedAt) - 1000).toISOString();
      for (const result of [stale.preflight.result, stale.result])
        result.startedAt = result.finishedAt = older;
      expect(await (await api.post(route, stale)).json()).toMatchObject({
        error: { code: "build.reportStale" },
      });
      expect(await (await api.post(route, report.preflight)).json()).toMatchObject({
        report: { type: "FusionNativeBodyReport", nativeBuild: "failed" },
      });
    },
    config.pythonTimeoutMs + 45000,
  );
});

describe("runner and bounded job lifecycle", () => {
  it("distinguishes missing Python from an available HTTP API", async () => {
    const api = await setup({ python: join(projectRoot, "no-interpreter-for-test") });
    try {
      await api.engine.refresh();
      expect(await (await api.get("/api/health")).json()).toMatchObject({
        api: "ready",
        engine: { status: "unavailable", error: { code: "engine.unavailable" } },
      });
      expect((await api.post("/api/calculations", sample)).status).toBe(503);
    } finally {
      await api.close();
    }
  });

  it("enforces stdout limits, timeouts and cancellation against actual child processes", async () => {
    const small = createPythonRunner({ ...config, resultBytes: 128 });
    const timed = createPythonRunner({ ...config, pythonTimeoutMs: 1 });
    try {
      await expect(
        small.calculate(trial({ "fusion.backThickness": 0.2 }), signal()),
      ).rejects.toMatchObject({ problem: { code: "engine.outputLimit" } });
      await expect(timed.calculate(sample, signal())).rejects.toMatchObject({
        problem: { code: "engine.timeout" },
      });
      const controller = new AbortController();
      const pending = small.calculate(sample, controller.signal);
      controller.abort();
      await expect(pending).rejects.toMatchObject({ problem: { code: "job.cancelled" } });
    } finally {
      await Promise.all([small.close(), timed.close()]);
    }
  }, 20000);

  it("rejects corrupt JSON and archive substitution even after a successful process exit", async () => {
    expect(() => parseEngineJson(Buffer.from("{wrong"))).toThrow(/malformed/);
    const archive = await readFile(
      join(projectRoot, "apps/web/src/services/fixtures/iphone16-v64.json"),
    );
    expect(() => checkPlan(archive, sample, "1.0.0")).toThrow(/binding/);
    expect(() =>
      checkRequest(
        policy,
        trial({
          "engineering.manualOpening": { width: 35, height: 36, center: { x: 10, y: 10, z: 0 } },
        }),
      ),
    ).toThrow();
  });

  it("constrains the FIFO queue, throttles submit and cancels both queued and running jobs", async () => {
    const api = await setup({ queueCapacity: 1, actionsPerMinute: 3 });
    try {
      await api.engine.refresh();
      const first: CalculationJob = await (await api.post("/api/calculations", sample)).json();
      const second: CalculationJob = await (await api.post("/api/calculations", sample)).json();
      expect(first.status).toBe("running");
      expect(second.status).toBe("queued");
      expect(await (await api.post("/api/calculations", sample)).json()).toMatchObject({
        error: { code: "job.queueFull" },
      });
      expect(await (await api.post("/api/calculations", sample)).json()).toMatchObject({
        error: { code: "http.rateLimit" },
      });
      expect(
        await (await api.post(`/api/calculations/${second.id}/cancel`, {})).json(),
      ).toMatchObject({ status: "cancelled" });
      expect((await api.post(`/api/calculations/${first.id}/cancel`, {})).status).toBe(202);
      expect((await completed(api, first.id)).status).toBe("cancelled");
      expect((await api.get(`/api/calculations/${first.id}/result`)).status).toBe(409);
    } finally {
      await api.close();
    }
  }, 20000);
});
