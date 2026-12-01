import { validateContract } from "@case-studio/config-schema";
import type {
  ContractByName,
  ContractName,
  GeometryCalculationRequest,
} from "@case-studio/config-schema";
import { canonicalGeometryText } from "@case-studio/shared";
import phoneJson from "../../../../phone-profiles/apple.iphone16/1.0.0.json";
import templateJson from "../../../../case-templates/universal-leather-case/1.0.0.json";
import configurationJson from "../../../../case-configurations/iphone16-v64-experimental/1.0.0.json";
import catalogJson from "../../../../packages/config-schema/src/data/current-parameter-catalog.json";
import cameraJson from "../../../../packages/config-schema/src/data/camera-parameter-catalog.json";
import planUrl from "./fixtures/iphone16-v64.json?url";
import type { CalculationService, ReferenceLibrary } from "./calculation";

function checked<Name extends ContractName>(name: Name, raw: unknown): ContractByName<Name> {
  const validation = validateContract(name, raw);
  if (!validation.ok) {
    const issue = validation.issues[0];
    throw new Error(`${name} ${issue?.path ?? ""} ${issue?.message ?? "failed validation"}`);
  }
  return validation.value;
}

function readLibrary(): ReferenceLibrary {
  const template = checked("CaseTemplate", templateJson);
  const configuration = checked("CaseConfiguration", configurationJson);
  const request = checked("GeometryCalculationRequest", {
    type: "GeometryCalculationRequest",
    schemaVersion: "1.0.0",
    configuration,
    calculationPolicy: { mode: "reference" },
    validationPolicy: template.validationPolicyRef,
    exportIntent: [{ format: "json", targetRole: "assembly" }],
  });
  return {
    profile: checked("PhoneProfile", phoneJson),
    template,
    catalog: checked("ParameterCatalog", catalogJson),
    cameraCatalog: checked("ParameterCatalog", cameraJson),
    configuration,
    request,
  };
}

// Callers pass data already checked by the contract validator. JSON serialization exposes
// the structural JSON value accepted by the shared canonicalizer.
export function contractIdentity(value: object): string {
  return canonicalGeometryText(JSON.parse(JSON.stringify(value)));
}

function requestIdentity(request: GeometryCalculationRequest): string {
  return contractIdentity({
    ...request,
    calculationPolicy: { trialInputs: {}, ...request.calculationPolicy },
  });
}

async function loadAsset(): Promise<unknown> {
  const response = await fetch(planUrl);
  if (!response.ok)
    throw new Error(`Reference fixture could not be loaded (HTTP ${response.status}).`);
  return response.json();
}

export function createFixtureService(
  loadPlan: () => Promise<unknown> = loadAsset,
): CalculationService {
  return {
    kind: "reference-fixture",
    async loadReferenceLibrary() {
      return structuredClone(readLibrary());
    },
    async requestGeometryPlan(request) {
      const parsed = validateContract("GeometryCalculationRequest", request);
      if (!parsed.ok) {
        return {
          ok: false,
          issue: {
            code: "invalidRequest",
            messageKey: "calculation.invalidRequest",
            detail: parsed.issues[0]?.message ?? "Invalid calculation request.",
          },
        };
      }

      try {
        const { request: reference } = readLibrary();
        if (requestIdentity(parsed.value) !== requestIdentity(reference)) {
          return {
            ok: false,
            issue: {
              code: "unsupported",
              messageKey: "calculation.referenceOnly",
              detail: "This workspace includes one archived V6.4 calculation snapshot.",
            },
          };
        }
        const plan = checked("GeometryPlan", await loadPlan());
        const metadata = reference.configuration.reference;
        const binding = metadata && `${metadata.id}@${metadata.revision}`;
        const actual = {
          profileRef: plan.input.profileRef,
          templateRef: plan.input.templateRef,
          catalogRef: plan.input.catalogRef,
          calculationPolicy: { trialInputs: {}, ...plan.input.calculationPolicy },
          validationPolicy: plan.input.validationPolicy,
          exportIntent: plan.exportIntent.map((entry) => entry.target),
          binding: plan.provenance.archivedBinding,
        };
        const expected = {
          profileRef: reference.configuration.profileRef,
          templateRef: reference.configuration.templateRef,
          catalogRef: reference.configuration.catalogRef,
          calculationPolicy: { trialInputs: {}, ...reference.calculationPolicy },
          validationPolicy: reference.validationPolicy,
          exportIntent: reference.exportIntent,
          binding,
        };
        if (contractIdentity(actual) !== contractIdentity(expected)) {
          throw new Error("The fixture does not match the pinned reference request.");
        }
        return { ok: true, plan };
      } catch (error) {
        return {
          ok: false,
          issue: {
            code: "fixtureUnavailable",
            messageKey: "calculation.fixtureUnavailable",
            detail:
              error instanceof Error ? error.message : "The reference snapshot is unavailable.",
          },
        };
      }
    },
  };
}

export const referenceService = createFixtureService();
export const referencePlanUrl = planUrl;
