import { validateContract } from "@case-studio/config-schema";
import type { GeometryCalculationRequest, GeometryPlan } from "@case-studio/config-schema";
import { isActiveJob } from "@case-studio/shared/local-calculation";
import type {
  CalculationHealth,
  CalculationJob,
  CalculationProblem,
  JobStatus,
} from "@case-studio/shared/local-calculation";
import {
  matchesCalculationRequest,
  normalizedCalculationRequest,
  planIdentityPayloads,
} from "@case-studio/shared/request-identity";
import { draftRequestIdentity } from "../domain/configuration-draft";
import type { CalculationResponse, CalculationService } from "./calculation";
import { referenceService } from "./reference-fixture";

export class CalculationHttpError extends Error {
  constructor(readonly problem: CalculationProblem) {
    super(problem.detail);
  }
}

export interface LiveService extends CalculationService {
  readonly kind: "local-service";
  health(signal?: AbortSignal): Promise<CalculationHealth>;
  submit(request: GeometryCalculationRequest): Promise<CalculationJob>;
  status(id: string, signal?: AbortSignal): Promise<CalculationJob>;
  cancel(id: string): Promise<CalculationJob>;
  result(
    job: CalculationJob,
    request: GeometryCalculationRequest,
    signal?: AbortSignal,
  ): Promise<LiveResult>;
}

export interface LiveResult {
  plan: GeometryPlan;
  json: string;
  transferMs: number;
  clientValidationMs: number;
}

export function isLiveService(service: CalculationService): service is LiveService {
  return service.kind === "local-service" && "health" in service;
}

const knownStatus = new Set<JobStatus>([
  "queued",
  "running",
  "completed",
  "partial",
  "failed",
  "cancelled",
]);
const sha = /^[0-9a-f]{64}$/;
const uuid = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
const problem = (code: string, detail: string) => new CalculationHttpError({ code, detail });
const record = (raw: unknown): raw is Record<string, unknown> =>
  typeof raw === "object" && raw !== null && !Array.isArray(raw);
const timestamp = (value: unknown) =>
  typeof value === "string" && Number.isFinite(Date.parse(value));
const isError = (raw: unknown): raw is CalculationProblem =>
  record(raw) &&
  typeof raw.code === "string" &&
  typeof raw.detail === "string" &&
  (raw.path === undefined || typeof raw.path === "string");
const duration = (value: unknown) =>
  typeof value === "number" && Number.isFinite(value) && value >= 0;

function jobPayload(value: unknown): CalculationJob {
  if (
    !record(value) ||
    typeof value.id !== "string" ||
    !uuid.test(value.id) ||
    !knownStatus.has(value.status as JobStatus) ||
    typeof value.requestSha256 !== "string" ||
    !sha.test(value.requestSha256) ||
    !timestamp(value.createdAt) ||
    !(timestamp(value.startedAt) || value.startedAt === null) ||
    !(timestamp(value.finishedAt) || value.finishedAt === null) ||
    typeof value.hasResult !== "boolean" ||
    !(
      value.resultSha256 === null ||
      (typeof value.resultSha256 === "string" && sha.test(value.resultSha256))
    ) ||
    value.hasResult !== Boolean(value.resultSha256) ||
    !(value.error === null || isError(value.error)) ||
    !(
      value.timings === null ||
      (record(value.timings) &&
        ["launchMs", "pythonMs", "validationMs", "resultBytes"].every((key) =>
          duration((value.timings as Record<string, unknown>)[key]),
        ) &&
        [value.timings.pipelineMs, value.timings.serializationMs].every(
          (item) => item === null || duration(item),
        ))
    )
  )
    throw problem(
      "service.jobContract",
      "The local API returned an incompatible calculation status.",
    );
  return value as unknown as CalculationJob;
}

function healthPayload(value: unknown): CalculationHealth {
  if (
    !record(value) ||
    value.api !== "ready" ||
    value.protocolVersion !== 1 ||
    !record(value.engine)
  )
    throw problem("service.version", "The calculation API protocol is incompatible.");
  const engine = value.engine;
  if (engine.status === "checking")
    return { api: "ready", protocolVersion: 1, engine: { status: "checking" } };
  if (engine.status === "unavailable" && isError(engine.error))
    return {
      api: "ready",
      protocolVersion: 1,
      engine: { status: "unavailable", error: engine.error },
    };
  if (
    engine.status === "ready" &&
    engine.schemaVersion === "1.0.0" &&
    typeof engine.engineVersion === "string" &&
    duration(engine.probeMs)
  )
    return {
      api: "ready",
      protocolVersion: 1,
      engine: {
        status: "ready",
        engineVersion: engine.engineVersion,
        schemaVersion: engine.schemaVersion,
        probeMs: Number(engine.probeMs),
      },
    };
  throw problem(
    "service.version",
    "The Python engine does not support this GeometryPlan schema version.",
  );
}

export function createHttpCalculationService(
  fetcher: typeof fetch = (...args) => fetch(...args),
): LiveService {
  async function get(path: string, body?: object, signal?: AbortSignal, timeoutMs = 12000) {
    const deadline = AbortSignal.timeout(timeoutMs);
    const requestSignal = signal ? AbortSignal.any([signal, deadline]) : deadline;
    try {
      const response = await fetcher(`/api${path}`, {
        ...(body
          ? {
              method: "POST",
              headers: { "Content-Type": "application/json", "X-Case-Studio": "1" },
              body: JSON.stringify(body),
            }
          : {}),
        cache: "no-store",
        credentials: "omit",
        signal: requestSignal,
      });
      if (!response.ok) {
        const payload: unknown = await response.json().catch(() => null);
        if (record(payload) && isError(payload.error))
          throw new CalculationHttpError(payload.error);
        throw problem("service.http", `The calculation API returned HTTP ${response.status}.`);
      }
      if (!response.headers.get("content-type")?.includes("application/json"))
        throw problem("service.unavailable", "The local calculation API is unavailable.");
      const text = await response.text();
      const receivedAt = performance.now();
      let value: unknown;
      try {
        value = JSON.parse(text);
      } catch {
        throw problem("service.json", "The calculation API returned malformed JSON.");
      }
      return { value, text, receivedAt };
    } catch (error) {
      if (error instanceof CalculationHttpError) throw error;
      if (signal?.aborted) throw error;
      throw deadline.aborted
        ? problem(
            "service.timeout",
            "The calculation API did not respond within the network timeout.",
          )
        : problem("service.unavailable", "The local calculation API could not be reached.");
    }
  }

  const api: LiveService = {
    kind: "local-service",
    loadReferenceLibrary: () => referenceService.loadReferenceLibrary(),
    async requestGeometryPlan(request): Promise<CalculationResponse> {
      if (request.calculationPolicy.mode === "reference")
        return referenceService.requestGeometryPlan(request);
      try {
        let job = await api.submit(request);
        const identity = await draftRequestIdentity(normalizedCalculationRequest(request));
        const id = job.id;
        const deadline = AbortSignal.timeout(10 * 60 * 1000);
        while (isActiveJob(job.status)) {
          await pollDelay(deadline);
          job = await api.status(id, deadline);
          assertJob(job, identity, id);
        }
        assertJob(job, identity, id);
        if (!job.hasResult)
          throw new CalculationHttpError(
            job.error ?? { code: "job.cancelled", detail: "The calculation has no result." },
          );
        return { ok: true, plan: (await api.result(job, request, deadline)).plan };
      } catch (error) {
        const detail =
          error instanceof Error ? error.message : "The calculation could not be loaded.";
        return {
          ok: false,
          issue: {
            code: "serviceUnavailable",
            detail,
            messageKey: "calculation.serviceUnavailable",
          },
        };
      }
    },
    async health(signal) {
      return healthPayload((await get("/health", undefined, signal, 4000)).value);
    },
    async submit(request) {
      return jobPayload((await get("/calculations", request)).value);
    },
    async status(id, signal) {
      return jobPayload((await get(`/calculations/${id}`, undefined, signal)).value);
    },
    async cancel(id) {
      return jobPayload((await get(`/calculations/${id}/cancel`, {})).value);
    },
    async result(job, request, signal) {
      const started = performance.now();
      const { value, text, receivedAt } = await get(
        `/calculations/${job.id}/result`,
        undefined,
        signal,
      );
      const checked = validateContract("GeometryPlan", value);
      if (!checked.ok)
        throw problem("plan.contract", "The received GeometryPlan is incompatible or invalid.");
      const plan = checked.value;
      const expected = job.status === "completed" ? "complete" : job.status;
      if (
        plan.readiness.calculation !== expected ||
        job.resultSha256 !== plan.identity.resultSha256 ||
        !matchesCalculationRequest(plan, request)
      )
        throw problem(
          "plan.binding",
          "The received GeometryPlan belongs to a different request or status.",
        );
      const valid = await Promise.all(
        Object.values(planIdentityPayloads(plan, request)).map(
          async ({ value: payload, sha: expectedSha }) =>
            (await draftRequestIdentity(payload)) === expectedSha,
        ),
      );
      if (!valid.every(Boolean))
        throw problem("plan.hash", "The GeometryPlan SHA-256 verification failed.");
      return {
        plan,
        json: text,
        transferMs: receivedAt - started,
        clientValidationMs: performance.now() - receivedAt,
      };
    },
  };
  return api;
}

export function assertJob(job: CalculationJob, requestSha256: string, id?: string) {
  if (job.requestSha256 !== requestSha256 || (id && job.id !== id))
    throw problem("service.jobBinding", "The API returned a status for a different calculation.");
}

export function pollDelay(signal: AbortSignal, ms = 350) {
  return new Promise<void>((resolve, reject) => {
    if (signal.aborted) {
      reject(signal.reason);
      return;
    }
    const abort = () => {
      clearTimeout(timer);
      reject(signal.reason);
    };
    const timer = setTimeout(() => {
      signal.removeEventListener("abort", abort);
      resolve();
    }, ms);
    signal.addEventListener("abort", abort, { once: true });
  });
}

export const httpCalculationService = createHttpCalculationService();
