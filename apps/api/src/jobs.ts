import { randomUUID } from "node:crypto";
import { performance } from "node:perf_hooks";
import type { GeometryCalculationRequest } from "@case-studio/config-schema";
import { isActiveJob } from "@case-studio/shared/local-calculation";
import type { CalculationJob, JobStatus } from "@case-studio/shared/local-calculation";
import type { ApiConfig } from "./config.js";
import type { EngineProbe } from "./engine.js";
import { ApiError, apiError, reportEvent } from "./errors.js";
import type { PythonRunner } from "./python-runner.js";
import { checkPlan, sha256 } from "./validation.js";

interface Record {
  info: CalculationJob;
  request: GeometryCalculationRequest | null;
  result: Buffer | null;
  controller: AbortController;
}

type Limits = Pick<ApiConfig, "queueCapacity" | "recordCapacity" | "retainedBytes" | "retentionMs">;
type Runner = Pick<PythonRunner, "calculate">;

export function createJobQueue(config: Limits, runner: Runner, engine: EngineProbe) {
  const records = new Map<string, Record>();
  const queue: Record[] = [];
  let worker: Promise<void> | null = null;
  let stopping = false;
  let retained = 0;

  function evict(now: number, reserve = 0) {
    for (const [id, record] of records) {
      if (record.info.finishedAt === null) continue;
      if (
        now - Date.parse(record.info.finishedAt) >= config.retentionMs ||
        records.size > config.recordCapacity - reserve ||
        retained > config.retainedBytes
      ) {
        retained -= record.result?.length ?? 0;
        records.delete(id);
      }
    }
  }
  const sweep = setInterval(() => evict(Date.now()), Math.min(60000, config.retentionMs));
  sweep.unref();

  function finish(record: Record, status: JobStatus) {
    record.info.status = status;
    record.info.finishedAt = new Date().toISOString();
    if (!record.result) record.request = null;
    reportEvent("calculation.finished", { id: record.info.id, status });
  }

  async function run(record: Record) {
    const request = record.request;
    if (!request) return;
    record.info.status = "running";
    record.info.startedAt = new Date().toISOString();
    try {
      const state = engine.status();
      if (state.status !== "ready")
        throw apiError(503, "engine.unavailable", "The Python engine is unavailable.");
      const output = await runner.calculate(request, record.controller.signal);
      if (record.controller.signal.aborted) {
        finish(record, "cancelled");
        return;
      }
      const started = performance.now();
      const plan = checkPlan(output.stdout, request, state.engineVersion);
      if (output.stdout.length > config.retainedBytes)
        throw apiError(
          502,
          "engine.resultLimit",
          "The plan exceeds the temporary result capacity.",
        );
      record.info.timings = {
        ...output.timings,
        validationMs: performance.now() - started,
        resultBytes: output.stdout.length,
      };
      record.info.hasResult = true;
      record.info.resultSha256 = plan.identity.resultSha256;
      record.result = output.stdout;
      retained += output.stdout.length;
      const readiness = plan.readiness.calculation;
      finish(
        record,
        readiness === "complete" ? "completed" : readiness === "partial" ? "partial" : "failed",
      );
    } catch (error) {
      if (record.controller.signal.aborted) {
        finish(record, "cancelled");
      } else {
        const failure =
          error instanceof ApiError
            ? error.problem
            : { code: "engine.failure", detail: "The calculation failed." };
        record.info.error = failure;
        if (failure.code === "engine.unavailable") engine.markUnavailable(failure);
        finish(record, "failed");
        reportEvent("calculation.error", { id: record.info.id, code: failure.code });
      }
    }
    evict(Date.now());
  }

  function processNext() {
    if (stopping || worker) return;
    const record = queue.shift();
    if (!record) return;
    worker = run(record).finally(() => {
      worker = null;
      processNext();
    });
  }

  function lookup(id: string) {
    evict(Date.now());
    const record = records.get(id);
    if (!record)
      throw apiError(
        404,
        "job.notFound",
        "The calculation is unavailable or its retention period expired.",
      );
    return record;
  }

  return {
    submit(request: GeometryCalculationRequest) {
      if (stopping) throw apiError(503, "service.stopping", "The calculation service is stopping.");
      if (queue.length >= config.queueCapacity)
        throw apiError(
          429,
          "job.queueFull",
          "The calculation queue is full. Try again after a job finishes.",
        );
      evict(Date.now(), 1);
      if (records.size >= config.recordCapacity)
        throw apiError(429, "job.capacity", "The calculation store is full.");
      const info: CalculationJob = {
        id: randomUUID(),
        status: "queued",
        requestSha256: sha256(request),
        createdAt: new Date().toISOString(),
        startedAt: null,
        finishedAt: null,
        hasResult: false,
        resultSha256: null,
        error: null,
        timings: null,
      };
      const record: Record = { info, request, result: null, controller: new AbortController() };
      records.set(info.id, record);
      queue.push(record);
      processNext();
      return { ...info };
    },
    status: (id: string) => ({ ...lookup(id).info }),
    result(id: string) {
      const record = lookup(id);
      if (!record.result)
        throw apiError(
          409,
          "job.resultUnavailable",
          "There is no validated GeometryPlan for this job.",
        );
      return record.result;
    },
    buildSource(id: string) {
      const record = lookup(id);
      if (!record.request || !record.result || record.info.status !== "completed")
        throw apiError(
          409,
          "build.calculation",
          "A complete retained calculation is required for Fusion preflight.",
        );
      return { request: record.request, result: record.result, job: { ...record.info } };
    },
    cancel(id: string) {
      const record = lookup(id);
      if (isActiveJob(record.info.status)) {
        record.controller.abort();
        if (record.info.status === "queued") {
          queue.splice(queue.indexOf(record), 1);
          finish(record, "cancelled");
        }
      }
      return { ...record.info };
    },
    async close() {
      stopping = true;
      clearInterval(sweep);
      for (const record of records.values())
        if (isActiveJob(record.info.status)) this.cancel(record.info.id);
      await worker;
      records.clear();
    },
  };
}
