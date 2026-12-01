import type {
  GeometryCalculationRequest,
  GeometryPlan,
  JsonValue,
} from "@case-studio/config-schema";
import { canonicalGeometryText } from "./canonical.js";

export function contractIdentity(value: object): string {
  const json: JsonValue = JSON.parse(JSON.stringify(value));
  return canonicalGeometryText(json);
}

export function normalizedCalculationRequest(
  request: GeometryCalculationRequest,
): GeometryCalculationRequest {
  return { ...request, calculationPolicy: { trialInputs: {}, ...request.calculationPolicy } };
}

export function planIdentityPayloads(plan: GeometryPlan, request: GeometryCalculationRequest) {
  const { resultSha256, ...unsignedIdentity } = plan.identity;
  const normalized = normalizedCalculationRequest(request);
  return {
    configuration: { value: request.configuration, sha: plan.input.configurationSha256 },
    input: {
      value: {
        schemaVersion: plan.schemaVersion,
        engineVersion: plan.engineVersion,
        request: normalized,
        provenance: plan.provenance,
      },
      sha: plan.identity.inputSha256,
    },
    result: { value: { ...plan, identity: unsignedIdentity }, sha: resultSha256 },
  };
}

export function matchesCalculationRequest(
  plan: GeometryPlan,
  request: GeometryCalculationRequest,
): boolean {
  const { profileRef, templateRef, catalogRef } = request.configuration;
  const expected = {
    configurationSha256: plan.input.configurationSha256,
    profileRef,
    templateRef,
    catalogRef,
    calculationPolicy: normalizedCalculationRequest(request).calculationPolicy,
    validationPolicy: request.validationPolicy,
  };
  return (
    plan.schemaVersion === request.schemaVersion &&
    plan.validation.configuration === plan.identity.inputSha256 &&
    contractIdentity(plan.input) === contractIdentity(expected) &&
    contractIdentity(plan.exportIntent.map((item) => item.target)) ===
      contractIdentity(request.exportIntent) &&
    (request.calculationPolicy.mode !== "engineering" ||
      (plan.provenance.archivedBinding === null &&
        plan.validation.records.every(
          ({ result }) => result.policyOutcome !== "allowedExperimental",
        )))
  );
}
