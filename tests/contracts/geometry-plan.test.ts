import { createHash } from "node:crypto";
import { describe, expect, it } from "vitest";
import { validateContract } from "@case-studio/config-schema";
import type { GeometryPlan, JsonValue } from "@case-studio/config-schema";
import {
  canonicalGeometryText,
  geometryPlanParameterImpact,
  geometryPlanReference,
} from "@case-studio/shared";
import request from "../../docs/architecture/examples/geometry-request.json" with { type: "json" };
import diagnostics from "../../docs/architecture/examples/geometry-diagnostic-result.json" with { type: "json" };
import identity from "./fixtures/geometry-identity.json" with { type: "json" };
import fixtures from "./fixtures/cases.json" with { type: "json" };

describe("GeometryPlan cross-language contracts", () => {
  it("validates the reproducible Python request and diagnostic response", () => {
    expect(validateContract("GeometryCalculationRequest", request).ok).toBe(true);
    const result = validateContract("GeometryPlanDiagnostics", diagnostics);
    expect(result.ok).toBe(true);
    if (!result.ok) throw new Error(JSON.stringify(result.issues));
    expect(result.value.readiness.calculation).toBe("failed");
    expect(result.value.diagnostics.some((row) => row.code === "body.thickness")).toBe(true);
  });

  it("rejects a missing input pin and unsupported format at the schema boundary", () => {
    expect(
      validateContract("GeometryCalculationRequest", { ...request, validationPolicy: {} }).ok,
    ).toBe(false);
    expect(
      validateContract("GeometryCalculationRequest", {
        ...request,
        exportIntent: [{ format: "obj", targetRole: "assembly" }],
      }).ok,
    ).toBe(false);
  });

  it("uses the same binary64, Unicode and UTF-16 key ordering as Python", () => {
    const hash = createHash("sha256")
      .update(canonicalGeometryText(identity.input as JsonValue))
      .digest("hex");
    expect(hash).toBe(identity.sha256);
    expect(canonicalGeometryText({ a: -0 })).toBe(canonicalGeometryText({ a: 0 }));
    expect(canonicalGeometryText(0.1)).not.toBe(canonicalGeometryText(0.10000000000000002));
    expect(() => canonicalGeometryText(Number.NaN)).toThrow();
  });

  it("derives affected stages and components from plan dependencies", () => {
    const plan: Pick<GeometryPlan, "resolvedConfiguration"> = {
      resolvedConfiguration: {
        synthetic: false,
        features: {},
        capabilities: {},
        constraints: {},
        strategies: {},
        values: {
          leather: {
            source: "engineeringTrial",
            sourceRef: "trial",
            support: "supported",
            value: 0.5,
            readOnly: true,
            trialEditable: true,
            applicable: true,
            available: true,
            dependencies: [],
            affectedStages: ["materials"],
            affectedComponents: ["Outer_Leather"],
            unit: "mm",
            limits: null,
          },
          grooveWidth: {
            source: "derived",
            sourceRef: "groove.width",
            support: "supported",
            value: 1.6,
            readOnly: true,
            trialEditable: false,
            applicable: true,
            available: true,
            dependencies: ["leather"],
            affectedStages: ["groove", "validation"],
            affectedComponents: ["Camera_Frame"],
            unit: "mm",
            limits: null,
          },
        },
      },
    };
    expect(geometryPlanParameterImpact(plan, ["leather", "unknown"])).toEqual({
      stages: ["groove", "materials", "validation"],
      componentIds: ["Camera_Frame", "Outer_Leather"],
      parameterIds: ["grooveWidth", "leather"],
    });
  });

  it("extends the existing BuildRequest with a versioned plan reference", () => {
    const plan = {
      schemaVersion: "1.0.0",
      engineVersion: diagnostics.engineVersion,
      identity: { ...diagnostics.identity, algorithm: "case-studio-binary64-v1" },
    } as const;
    const geometryPlanRef = geometryPlanReference(plan);
    const body = { ...fixtures.valid.BuildRequest, geometryPlanRef };
    expect(validateContract("BuildRequest", body).ok).toBe(true);
    expect(
      validateContract("BuildRequest", {
        ...body,
        geometryPlanRef: { ...geometryPlanRef, resultSha256: "invalid" },
      }).ok,
    ).toBe(false);
  });
});
