import type {
  FusionBridgeReport,
  FusionBuildManifest,
  FusionNativeBodyReport,
  FusionPhysicalTarget,
  GeometryPlan,
} from "@case-studio/config-schema";

export const fusionBridgeVersion = "1.0.0";
export const fusionPlanEngineVersion = "1.0.0";
export const fusionPackageMaxBytes = 8 * 1024 * 1024;
export const fusionReportMaxBytes = 64 * 1024;
export const experimentalAcknowledgement = "experimental-preflight-v1";
export const physicalTargets: readonly FusionPhysicalTarget[] = ["TPU_Case", "Camera_Frame"];
export const buildIdPattern = /^build\.[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
export const calculationIdPattern = /^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/;
export const sha256Pattern = /^[0-9a-f]{64}$/;

export type FusionImportedReport = FusionBridgeReport | FusionNativeBodyReport;

export function preflightOf(report: FusionImportedReport): FusionBridgeReport {
  return report.type === "FusionNativeBodyReport" ? report.preflight : report;
}

export function availableFusionTargets(plan: GeometryPlan) {
  return physicalTargets.filter((id) =>
    plan.components.some(
      (entry) => entry.id === id && entry.kind === "physicalPart" && entry.enabled,
    ),
  );
}

export function fusionPlanIssue(plan: GeometryPlan) {
  if (plan.engineVersion !== fusionPlanEngineVersion)
    return "This engine version is incompatible with the bridge.";
  if (
    plan.input.calculationPolicy.mode !== "engineering" ||
    plan.provenance.archivedBinding !== null ||
    plan.resolvedConfiguration?.synthetic !== false ||
    plan.validation.records.some(
      ({ result }) =>
        result.exception !== undefined || result.policyOutcome === "allowedExperimental",
    )
  )
    return "A current engineering calculation without an archive exception is required.";
  if (
    plan.readiness.calculation !== "complete" ||
    plan.readiness.completeness !== "complete" ||
    plan.readiness.geometry !== "pass" ||
    plan.readiness.production !== "blocked" ||
    !plan.geometry.body ||
    !plan.operations.length
  )
    return "A complete geometry-pass calculation is required for Fusion preflight.";
  return null;
}

export interface PrepareFusionBuild {
  calculationJobId: string;
  calculationRequestSha256: string;
  resultSha256: string;
  draftRevision: number;
  targetComponents: FusionBuildManifest["targetComponents"];
  acknowledgement: typeof experimentalAcknowledgement;
}

export interface FusionBuildSummary {
  id: string;
  manifest: FusionBuildManifest;
  manifestSha256: string;
  createdAt: string;
  expiresAt: string;
  packageBytes: number;
  report: FusionImportedReport | null;
}
