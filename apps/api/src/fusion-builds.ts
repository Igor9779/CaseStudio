import { execFile } from "node:child_process";
import { createHash, randomUUID } from "node:crypto";
import { join } from "node:path";
import { validateContract } from "@case-studio/config-schema";
import type {
  BuildRequest,
  FusionBridgeReport,
  FusionBuildPackage,
  FusionPhysicalTarget,
} from "@case-studio/config-schema";
import { geometryPlanReference } from "@case-studio/shared";
import {
  availableFusionTargets,
  buildIdPattern,
  calculationIdPattern,
  experimentalAcknowledgement,
  fusionBridgeVersion,
  fusionPlanEngineVersion,
  fusionPackageMaxBytes,
  fusionPlanIssue,
  physicalTargets,
  preflightOf,
  sha256Pattern,
} from "@case-studio/shared/fusion-build";
import type { FusionBuildSummary, PrepareFusionBuild } from "@case-studio/shared/fusion-build";
import { projectRoot } from "./config.js";
import { apiError } from "./errors.js";
import type { createJobQueue } from "./jobs.js";
import { checkPlan, sha256 } from "./validation.js";
import { checkNativePrototype } from "./native-body-report.js";
import type { NativeReportMetadata } from "./native-body-report.js";

type Source = ReturnType<ReturnType<typeof createJobQueue>["buildSource"]>;
const keys = [
  "calculationJobId",
  "calculationRequestSha256",
  "resultSha256",
  "draftRevision",
  "targetComponents",
  "acknowledgement",
];
const isObject = (value: unknown): value is Record<string, unknown> =>
  typeof value === "object" && value !== null && !Array.isArray(value);
const isTarget = (value: unknown): value is FusionPhysicalTarget =>
  typeof value === "string" && physicalTargets.some((target) => target === value);

export function validatePrepare(value: unknown): PrepareFusionBuild {
  if (
    !isObject(value) ||
    Object.keys(value).length !== keys.length ||
    !keys.every((key) => Object.hasOwn(value, key)) ||
    typeof value.calculationJobId !== "string" ||
    !calculationIdPattern.test(value.calculationJobId) ||
    typeof value.calculationRequestSha256 !== "string" ||
    !sha256Pattern.test(value.calculationRequestSha256) ||
    typeof value.resultSha256 !== "string" ||
    !sha256Pattern.test(value.resultSha256) ||
    typeof value.draftRevision !== "number" ||
    !Number.isSafeInteger(value.draftRevision) ||
    value.draftRevision < 0 ||
    !Array.isArray(value.targetComponents) ||
    !value.targetComponents.length ||
    value.targetComponents.length > physicalTargets.length ||
    !value.targetComponents.every(isTarget) ||
    new Set(value.targetComponents).size !== value.targetComponents.length ||
    value.acknowledgement !== experimentalAcknowledgement
  ) {
    throw apiError(
      422,
      "build.prepare",
      "Select valid physical components and confirm experimental preflight for this calculation.",
    );
  }
  return {
    calculationJobId: value.calculationJobId,
    calculationRequestSha256: value.calculationRequestSha256,
    resultSha256: value.resultSha256,
    draftRevision: value.draftRevision,
    targetComponents:
      value.targetComponents.length === 2
        ? [value.targetComponents[0]!, value.targetComponents[1]!]
        : [value.targetComponents[0]!],
    acknowledgement: value.acknowledgement,
  };
}

function filePin(text: string) {
  const bytes = Buffer.byteLength(text);
  if (!bytes || bytes > 4 * 1024 * 1024)
    throw apiError(413, "build.fileSize", "A Build Package member exceeds 4 MiB.");
  return { bytes, sha256: createHash("sha256").update(text, "utf-8").digest("hex") };
}

export function makeBuildPackage(
  source: Source,
  intent: PrepareFusionBuild,
  id: string,
  createdAt: string,
) {
  const { result, request, job } = source;
  if (
    job.id !== intent.calculationJobId ||
    job.requestSha256 !== intent.calculationRequestSha256 ||
    job.resultSha256 !== intent.resultSha256 ||
    sha256(request) !== job.requestSha256
  )
    throw apiError(
      409,
      "build.stale",
      "The selected draft identity does not match the retained calculation.",
    );
  const plan = checkPlan(result, request, fusionPlanEngineVersion);
  const issue = fusionPlanIssue(plan);
  if (issue) throw apiError(409, "build.eligibility", issue);
  if (request.configuration.reference || Object.keys(request.configuration.overrides).length)
    throw apiError(
      409,
      "build.archive",
      "Archive metadata is unavailable in experimental preflight.",
    );
  const targets = availableFusionTargets(plan);
  if (!intent.targetComponents.every((id) => targets.includes(id)))
    throw apiError(422, "build.targets", "A selected physical component is disabled.");
  const pin = geometryPlanReference(plan);
  const buildRequest: BuildRequest = {
    type: "BuildRequest",
    schemaVersion: "1.0.0",
    requestId: id,
    projectVersionId: "draft." + job.id,
    workspaceId: "local.case-studio",
    createdAt,
    engineVersion: plan.engineVersion,
    mode: "experimental",
    configuration: request.configuration,
    inputSha256: pin.inputSha256,
    configurationSha256: plan.input.configurationSha256,
    requestedStages: ["schema"],
    requestedChecks: [],
    exportTargets: [],
    experimentalExceptions: [],
    geometryPlanRef: pin,
  };
  if (!validateContract("BuildRequest", buildRequest).ok)
    throw apiError(500, "build.contract", "The prepared BuildRequest did not pass validation.");
  const files = {
    "build-request.json": JSON.stringify(buildRequest) + "\n",
    "geometry-plan.json": result.toString("utf8"),
  };
  const manifest: FusionBuildPackage["manifest"] = {
    bridgeProtocol: fusionBridgeVersion,
    requestId: id,
    calculationJobId: job.id,
    calculationRequestSha256: job.requestSha256,
    draftRevision: intent.draftRevision,
    geometryPlanRef: pin,
    policy: "experimentalPreflight",
    acknowledgement: intent.acknowledgement,
    targetComponents: intent.targetComponents,
    files: {
      "build-request.json": filePin(files["build-request.json"]),
      "geometry-plan.json": filePin(files["geometry-plan.json"]),
    },
  };
  const pkg: FusionBuildPackage = {
    type: "FusionBuildPackage",
    schemaVersion: "1.0.0",
    manifest,
    files,
  };
  if (!validateContract("FusionBuildPackage", pkg).ok)
    throw apiError(
      500,
      "build.packageContract",
      "The prepared Build Package did not pass validation.",
    );
  const data = Buffer.from(JSON.stringify(pkg) + "\n");
  if (data.byteLength > fusionPackageMaxBytes)
    throw apiError(413, "build.packageSize", "The prepared Build Package exceeds 8 MiB.");
  return { manifest, data };
}

function runPreflight(python: string, input: Buffer, signal: AbortSignal) {
  const path = join(projectRoot, "fusion-bridge", "CaseStudioFusionBridge", "preflight_cli.py");
  return new Promise<{ report: FusionBridgeReport; native: NativeReportMetadata | null }>(
    (resolve, reject) => {
      const child = execFile(
        python,
        ["-I", "-B", path, "-", "--native-metadata"],
        {
          cwd: projectRoot,
          signal,
          timeout: 15000,
          killSignal: "SIGKILL",
          maxBuffer: 128 * 1024,
          encoding: "utf8",
          windowsHide: true,
        },
        (error, stdout, stderr) => {
          if (error) {
            try {
              const data: unknown = JSON.parse(stderr);
              if (
                isObject(data) &&
                isObject(data.error) &&
                typeof data.error.code === "string" &&
                typeof data.error.detail === "string"
              ) {
                reject(apiError(422, data.error.code, data.error.detail));
                return;
              }
            } catch {
              /* Report a generic process failure below. */
            }
            reject(apiError(503, "build.verifier", "The offline bridge verifier could not run."));
            return;
          }
          try {
            const data: unknown = JSON.parse(stdout);
            if (!isObject(data) || !(data.native === null || isObject(data.native)))
              throw new Error("Invalid verifier metadata.");
            const checked = validateContract("FusionBridgeReport", data.preflight);
            if (!checked.ok) throw new Error("Invalid verifier output.");
            resolve({ report: checked.value, native: data.native as NativeReportMetadata | null });
          } catch {
            reject(
              apiError(
                503,
                "build.verifierResult",
                "The offline bridge verifier returned an invalid report.",
              ),
            );
          }
        },
      );
      child.stdin?.on("error", () => {
        /* The callback handles a closed verifier process. */
      });
      child.stdin?.end(input);
    },
  );
}

function reportSignature(report: FusionBridgeReport) {
  const { startedAt, finishedAt, ...result } = report.result;
  if (!Number.isFinite(Date.parse(startedAt)) || !(Date.parse(finishedAt) >= Date.parse(startedAt)))
    throw apiError(422, "build.reportTime", "The preflight report has invalid timestamps.");
  return sha256({ ...report, result });
}

interface Entry {
  summary: FusionBuildSummary;
  data: Buffer;
  expectedReport: string;
  native: NativeReportMetadata | null;
}

export function createFusionBuilds(
  python: string,
  jobs: Pick<ReturnType<typeof createJobQueue>, "buildSource">,
) {
  const entries = new Map<string, Entry>();
  const stop = new AbortController();
  let inFlight: Promise<FusionBuildSummary> | null = null;
  let bytes = 0;
  const attempts: number[] = [];
  const retention = 60 * 60 * 1000;

  function evict(reserve = 0) {
    for (const [id, { summary, data }] of entries) {
      if (
        Date.now() >= Date.parse(summary.expiresAt) ||
        entries.size > 8 - (reserve ? 1 : 0) ||
        bytes + reserve > 16 * 1024 * 1024
      ) {
        entries.delete(id);
        bytes -= data.length;
      }
    }
  }

  const sweep = setInterval(evict, 60000);
  sweep.unref();
  function lookup(id: string) {
    evict();
    const entry = buildIdPattern.test(id) ? entries.get(id) : undefined;
    if (!entry)
      throw apiError(404, "build.notFound", "This Build Package is unavailable or has expired.");
    return entry;
  }

  async function prepare(intent: PrepareFusionBuild) {
    const source = jobs.buildSource(intent.calculationJobId);
    const id = "build." + randomUUID();
    const createdAt = new Date().toISOString();
    const { manifest, data } = makeBuildPackage(source, intent, id, createdAt);
    const { report: expected, native } = await runPreflight(python, data, stop.signal);
    const manifestSha = sha256(manifest);
    if (expected.manifestSha256 !== manifestSha || expected.result.requestId !== id)
      throw apiError(
        503,
        "build.verifierBinding",
        "The offline bridge verifier returned a report for another package.",
      );
    const summary: FusionBuildSummary = {
      id,
      manifest,
      manifestSha256: manifestSha,
      createdAt,
      expiresAt: new Date(Date.now() + retention).toISOString(),
      packageBytes: data.length,
      report: null,
    };
    evict(data.length);
    entries.set(id, { summary, data, expectedReport: reportSignature(expected), native });
    bytes += data.length;
    return summary;
  }

  return {
    async prepare(raw: unknown) {
      if (stop.signal.aborted)
        throw apiError(503, "build.stopping", "Build preparation is stopping.");
      if (inFlight) throw apiError(429, "build.busy", "Another Build Package is being checked.");
      const now = Date.now();
      while (attempts[0] !== undefined && now - attempts[0] >= 60000) attempts.shift();
      if (attempts.length >= 8)
        throw apiError(429, "build.rateLimit", "The preparation rate limit was reached.");
      attempts.push(now);
      const intent = validatePrepare(raw);
      inFlight = prepare(intent);
      try {
        return await inFlight;
      } finally {
        inFlight = null;
      }
    },
    status: (id: string) => lookup(id).summary,
    package: (id: string) => lookup(id).data,
    importReport(id: string, raw: unknown) {
      const entry = lookup(id);
      const checked =
        isObject(raw) && raw.type === "FusionNativeBodyReport"
          ? validateContract("FusionNativeBodyReport", raw)
          : validateContract("FusionBridgeReport", raw);
      if (!checked.ok)
        throw apiError(
          422,
          "build.reportContract",
          "Expected a valid Fusion Bridge preflight or Native Body Prototype report.",
          checked.issues[0]?.path,
        );
      const report = checked.value;
      if (reportSignature(preflightOf(report)) !== entry.expectedReport)
        throw apiError(
          409,
          "build.reportBinding",
          "The report belongs to another package or conflicts with the verified preflight.",
        );
      if (report.type === "FusionNativeBodyReport") {
        checkNativePrototype(report, entry.native);
        const previous = entry.summary.report;
        if (
          previous?.type === "FusionNativeBodyReport" &&
          Date.parse(previous.result.finishedAt) > Date.parse(report.result.finishedAt)
        )
          throw apiError(
            409,
            "build.reportStale",
            "A newer native report is already attached to this job.",
          );
        entry.summary = { ...entry.summary, report };
      } else if (!entry.summary.report) {
        entry.summary = { ...entry.summary, report };
      }
      return entry.summary;
    },
    async close() {
      clearInterval(sweep);
      stop.abort();
      await inFlight?.catch(() => {});
      entries.clear();
    },
  };
}
