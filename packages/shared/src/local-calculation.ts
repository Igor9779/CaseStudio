import type { GeometryLibraryManifest } from "@case-studio/config-schema";

export interface CalculationProblem {
  code: string;
  detail: string;
  path?: string;
}

export interface CalculationTimings {
  launchMs: number;
  pythonMs: number;
  pipelineMs: number | null;
  serializationMs: number | null;
  validationMs: number;
  resultBytes: number;
}

export type EngineHealth =
  | { status: "checking" }
  | { status: "unavailable"; error: CalculationProblem }
  | { status: "ready"; engineVersion: string; schemaVersion: string; probeMs: number };

export interface CalculationHealth {
  api: "ready";
  protocolVersion: 1;
  engine: EngineHealth;
}

export interface CalculationCapabilities {
  protocolVersion: 1;
  library: GeometryLibraryManifest;
}

export type JobStatus = "queued" | "running" | "completed" | "partial" | "failed" | "cancelled";

export interface CalculationJob {
  id: string;
  status: JobStatus;
  requestSha256: string;
  createdAt: string;
  startedAt: string | null;
  finishedAt: string | null;
  hasResult: boolean;
  resultSha256: string | null;
  error: CalculationProblem | null;
  timings: CalculationTimings | null;
}

export function isActiveJob(status: JobStatus) {
  return status === "queued" || status === "running";
}
