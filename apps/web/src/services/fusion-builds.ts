import { validateContract } from "@case-studio/config-schema";
import {
  buildIdPattern,
  fusionPackageMaxBytes,
  fusionReportMaxBytes,
  preflightOf,
  sha256Pattern,
} from "@case-studio/shared/fusion-build";
import type {
  FusionBuildSummary,
  FusionImportedReport,
  PrepareFusionBuild,
} from "@case-studio/shared/fusion-build";

function record(raw: unknown): raw is Record<string, unknown> {
  return typeof raw === "object" && raw !== null && !Array.isArray(raw);
}

async function request(path: string, body?: object) {
  const response = await fetch("/api/builds" + path, {
    cache: "no-store",
    credentials: "omit",
    signal: AbortSignal.timeout(20000),
    ...(body
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-Case-Studio": "1" },
          body: JSON.stringify(body),
        }
      : {}),
  }).catch(() => {
    throw new Error("The local Fusion preparation API could not be reached.");
  });
  if (!response.ok) {
    const payload: unknown = await response.json().catch(() => null);
    if (record(payload) && record(payload.error) && typeof payload.error.detail === "string")
      throw new Error(payload.error.detail);
    throw new Error(`The local API returned HTTP ${response.status}.`);
  }
  if (!response.headers.get("content-type")?.includes("application/json"))
    throw new Error("The local Fusion preparation API is unavailable.");
  return response;
}

function validateReport(raw: unknown) {
  return record(raw) && raw.type === "FusionNativeBodyReport"
    ? validateContract("FusionNativeBodyReport", raw)
    : validateContract("FusionBridgeReport", raw);
}

function summary(raw: unknown): FusionBuildSummary {
  if (
    !record(raw) ||
    typeof raw.id !== "string" ||
    !buildIdPattern.test(raw.id) ||
    typeof raw.manifestSha256 !== "string" ||
    !sha256Pattern.test(raw.manifestSha256) ||
    typeof raw.createdAt !== "string" ||
    !Number.isFinite(Date.parse(raw.createdAt)) ||
    typeof raw.expiresAt !== "string" ||
    !Number.isFinite(Date.parse(raw.expiresAt)) ||
    typeof raw.packageBytes !== "number" ||
    !Number.isSafeInteger(raw.packageBytes) ||
    raw.packageBytes < 1 ||
    raw.packageBytes > fusionPackageMaxBytes ||
    !record(raw.manifest) ||
    raw.id !== raw.manifest.requestId ||
    raw.manifest.policy !== "experimentalPreflight" ||
    raw.manifest.bridgeProtocol !== "1.0.0" ||
    typeof raw.manifest.calculationJobId !== "string" ||
    typeof raw.manifest.calculationRequestSha256 !== "string" ||
    typeof raw.manifest.draftRevision !== "number" ||
    !Array.isArray(raw.manifest.targetComponents) ||
    raw.manifest.targetComponents.some((id) => id !== "TPU_Case" && id !== "Camera_Frame") ||
    !record(raw.manifest.geometryPlanRef) ||
    typeof raw.manifest.geometryPlanRef.resultSha256 !== "string" ||
    !sha256Pattern.test(raw.manifest.geometryPlanRef.resultSha256)
  ) {
    throw new Error("The local API returned incompatible Build Package metadata.");
  }
  if (raw.report !== null) {
    const parsed = validateReport(raw.report);
    const preflight = parsed.ok ? preflightOf(parsed.value) : null;
    if (
      !preflight ||
      preflight.result.requestId !== raw.id ||
      preflight.manifestSha256 !== raw.manifestSha256 ||
      preflight.geometryPlanRef.resultSha256 !== raw.manifest.geometryPlanRef.resultSha256
    )
      throw new Error("The local API returned a report for another Build Package.");
  }
  return raw as unknown as FusionBuildSummary;
}

export async function prepareBuild(intent: PrepareFusionBuild) {
  const item = summary(await (await request("/prepare", intent)).json());
  if (
    item.manifest.calculationJobId !== intent.calculationJobId ||
    item.manifest.calculationRequestSha256 !== intent.calculationRequestSha256 ||
    item.manifest.draftRevision !== intent.draftRevision ||
    item.manifest.geometryPlanRef.resultSha256 !== intent.resultSha256 ||
    item.manifest.targetComponents.join(",") !== intent.targetComponents.join(",")
  )
    throw new Error("The Build Package response belongs to another calculation.");
  return item;
}

export async function parseReportFile(file: File): Promise<FusionImportedReport> {
  if (!file.size || file.size > fusionReportMaxBytes)
    throw new Error("The report file must be at most 64 KiB.");
  let raw: unknown;
  try {
    raw = JSON.parse(await file.text());
  } catch {
    throw new Error("The selected file is not valid JSON.");
  }
  const parsed = validateReport(raw);
  if (!parsed.ok)
    throw new Error(
      "Select a preflight or Native Body Prototype report from CaseStudioFusionBridge.",
    );
  return parsed.value;
}

export async function importBuildResult(item: FusionBuildSummary, report: FusionImportedReport) {
  const updated = summary(await (await request(`/${item.id}/result`, report)).json());
  if (updated.id !== item.id || updated.manifestSha256 !== item.manifestSha256 || !updated.report)
    throw new Error("The report response belongs to a different Build Package.");
  return updated;
}

export async function readBuildPackage(item: FusionBuildSummary) {
  const text = await (await request(`/${item.id}/package`)).text();
  if (new TextEncoder().encode(text).byteLength !== item.packageBytes)
    throw new Error("The downloaded Build Package size differs from its prepared metadata.");
  return text;
}
