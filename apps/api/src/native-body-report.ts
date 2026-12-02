import type { FusionNativeBodyReport, FusionNativeMeasurement } from "@case-studio/config-schema";
import { apiError } from "./errors.js";
import { sha256 } from "./validation.js";

type Measurement = Pick<
  FusionNativeMeasurement,
  "id" | "unit" | "expected" | "tolerance" | "toleranceSource"
>;

export interface NativeReportMetadata {
  operations: { id: string; dependsOn: string[] }[];
  selected: string[];
  measurements: Measurement[];
  checks: string[];
}

function assertEvidence(ok: boolean) {
  if (!ok)
    throw apiError(
      409,
      "build.nativeEvidence",
      "The native report's scope, measurements or results differ from the prepared prototype.",
    );
}

function checkOperations(report: FusionNativeBodyReport, metadata: NativeReportMetadata) {
  assertEvidence(report.operations.length === metadata.operations.length);
  const states = new Map<string, string>();
  const selected = new Set(metadata.selected);
  let lastCompleted: string | null = null;
  let failed = false;
  for (const [i, expected] of metadata.operations.entries()) {
    const row = report.operations[i]!;
    assertEvidence(row.id === expected.id);
    const dependencies = expected.dependsOn.map((id) => states.get(id));
    if (!selected.has(row.id)) {
      assertEvidence(row.status === "skipped" && !row.blockedBy.length);
    } else if (row.status === "completed") {
      assertEvidence(!failed && dependencies.every((status) => status === "completed"));
      assertEvidence(!row.blockedBy.length);
      lastCompleted = row.id;
    } else if (row.status === "failed") {
      assertEvidence(!failed && dependencies.every((status) => status === "completed"));
      assertEvidence(!row.blockedBy.length);
      failed = true;
    } else {
      assertEvidence(row.status === "blocked" && (failed || report.stage === "preparation"));
      const blockers = expected.dependsOn.filter((id) =>
        ["blocked", "failed"].includes(states.get(id) ?? ""),
      );
      assertEvidence(sha256(blockers) === sha256(row.blockedBy));
    }
    states.set(row.id, row.status);
  }
  const cut = metadata.selected.at(-1);
  const built = Boolean(cut && states.get(cut) === "completed");
  if (built) assertEvidence(report.stage === "validation");
  else assertEvidence(report.stage === (lastCompleted ?? (failed ? "document" : "preparation")));
  if (report.nativeBuild !== "failed")
    assertEvidence(built && !failed && report.result.errors.length === 0);
  else assertEvidence(report.result.errors.length > 0);
  return built;
}

function checkMeasurements(report: FusionNativeBodyReport, metadata: NativeReportMetadata) {
  assertEvidence(report.measurements.length === metadata.measurements.length);
  const comparable: string[] = [];
  for (const [i, expected] of metadata.measurements.entries()) {
    const { actual, deviation, status, ...identity } = report.measurements[i]!;
    assertEvidence(sha256(identity) === sha256(expected));
    if (actual === null) {
      assertEvidence(status === "notRun" && deviation === null);
    } else if (expected.expected === null) {
      assertEvidence(expected.id === "body.volume" && actual > 0);
      assertEvidence(status === "measured" && deviation === null);
    } else {
      const computed = Math.abs(actual - expected.expected);
      assertEvidence(
        deviation !== null &&
          Number.isFinite(computed) &&
          Math.abs(computed - deviation) < 1e-9 &&
          expected.tolerance !== null &&
          (computed <= expected.tolerance ? status === "pass" : status === "fail"),
      );
    }
    if (expected.expected !== null) comparable.push(status);
  }
  return comparable.includes("fail")
    ? "fail"
    : comparable.every((status) => status === "pass")
      ? "pass"
      : "inconclusive";
}

export function checkNativePrototype(
  report: FusionNativeBodyReport,
  metadata: NativeReportMetadata | null,
) {
  if (!metadata)
    throw apiError(409, "build.nativeTarget", "The package has no supported TPU base-body scope.");
  const built = checkOperations(report, metadata);
  const dimensions = checkMeasurements(report, metadata);
  const { result, preflight } = report;
  const nativeCanonical = report.nativeBRep === "inconclusive" ? "notRun" : report.nativeBRep;
  const { finishedAt, status, components, errors, warnings } = result;
  const expectedResult = {
    ...preflight.result,
    finishedAt,
    status,
    verification: { ...preflight.result.verification, nativeBRep: nativeCanonical },
    stages: preflight.result.stages.map((row) =>
      row.stage === "nativeBRep" ? { ...row, status: nativeCanonical } : row,
    ),
    components,
    errors,
    warnings,
  };
  assertEvidence(sha256(result) === sha256(expectedResult));
  assertEvidence(
    Date.parse(finishedAt) >= Date.parse(preflight.result.finishedAt) &&
      status === (report.nativeBuild === "failed" ? "failed" : "partial") &&
      errors.every((row) => row.stage === "nativeBRep") &&
      warnings.every((row) => row.stage === "nativeBRep") &&
      components.length <= 1 &&
      (built || components.length === 0) &&
      components.every((row) => row.role === report.component && row.label === report.component),
  );
  assertEvidence(
    sha256(report.checks.map((row) => row.id)) === sha256(metadata.checks) &&
      report.checks.at(-1)?.status !== "pass" &&
      report.measurements.every((row) => built || row.status === "notRun"),
  );
  const primary = report.checks.slice(0, -1);
  const primaryVerdict = primary.some((row) => row.status === "fail")
    ? "fail"
    : primary.every((row) => row.status === "pass")
      ? "pass"
      : "inconclusive";
  assertEvidence(
    (built && report.nativeBRep === primaryVerdict) ||
      (!built && report.nativeBRep === "notRun" && primary.every((row) => row.status === "notRun")),
  );
  const dimensionsCheck = report.checks.find((row) => row.id === "native.dimensions")!;
  if (dimensionsCheck.status !== "notRun") assertEvidence(dimensionsCheck.status === dimensions);
  if (report.nativeBuild !== "failed") {
    assertEvidence(report.checks.find((row) => row.id === "native.overlap")?.status === "pass");
    assertEvidence(
      report.measurements.find((row) => row.id === "body.volume")?.status === "measured",
    );
    assertEvidence(components.length === 1 && components[0]?.bodyCount === 1);
    assertEvidence(
      report.nativeBRep === (report.nativeBuild === "bodyBuilt" ? "pass" : "inconclusive"),
    );
  }
}
