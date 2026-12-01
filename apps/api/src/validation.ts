import { createHash } from "node:crypto";
import { readFile } from "node:fs/promises";
import { join } from "node:path";
import { validateContract } from "@case-studio/config-schema";
import type {
  ContractByName,
  ContractName,
  GeometryCalculationRequest,
} from "@case-studio/config-schema";
import { createDraftPolicy, importDraft } from "@case-studio/shared/draft-policy";
import type { DraftPolicy } from "@case-studio/shared/draft-policy";
import {
  contractIdentity,
  matchesCalculationRequest,
  normalizedCalculationRequest,
  planIdentityPayloads,
} from "@case-studio/shared/request-identity";
import { projectRoot } from "./config.js";
import { apiError } from "./errors.js";

export function sha256(value: object) {
  return createHash("sha256").update(contractIdentity(value)).digest("hex");
}

export function parseEngineJson(data: Buffer) {
  try {
    const result: unknown = JSON.parse(new TextDecoder("utf-8", { fatal: true }).decode(data));
    return result;
  } catch {
    throw apiError(502, "engine.invalidJson", "Python returned malformed JSON.");
  }
}

export function checkPayload<Name extends ContractName>(
  name: Name,
  value: unknown,
): ContractByName<Name> {
  const checked = validateContract(name, value);
  if (!checked.ok)
    throw apiError(
      502,
      "engine.invalidContract",
      `Python data does not match ${name}.`,
      checked.issues[0]?.path,
    );
  return checked.value;
}

async function readContract<Name extends ContractName>(name: Name, path: string) {
  return checkPayload(name, parseEngineJson(await readFile(join(projectRoot, path))));
}

export async function readDraftPolicy() {
  const [configuration, template, catalog, cameraCatalog, plan] = await Promise.all([
    readContract("CaseConfiguration", "case-configurations/iphone16-v64-experimental/1.0.0.json"),
    readContract("CaseTemplate", "case-templates/universal-leather-case/1.0.0.json"),
    readContract(
      "ParameterCatalog",
      "packages/config-schema/src/data/current-parameter-catalog.json",
    ),
    readContract(
      "ParameterCatalog",
      "packages/config-schema/src/data/camera-parameter-catalog.json",
    ),
    readContract("GeometryPlan", "apps/web/src/services/fixtures/iphone16-v64.json"),
  ]);
  const request = checkPayload("GeometryCalculationRequest", {
    type: "GeometryCalculationRequest",
    schemaVersion: "1.0.0",
    configuration,
    calculationPolicy: { mode: "reference" },
    validationPolicy: template.validationPolicyRef,
    exportIntent: [{ format: "json", targetRole: "assembly" }],
  });
  if (sha256(configuration) !== plan.input.configurationSha256)
    throw new Error("Draft policy reference pin differs from the archived configuration.");
  const policy = createDraftPolicy({ request, catalog, cameraCatalog }, plan);
  if (policy.fields.size === 0)
    throw new Error("Engineering overrides are unavailable for the pinned reference.");
  return policy;
}

export function checkRequest(policy: DraftPolicy, body: unknown) {
  const checked = validateContract("GeometryCalculationRequest", body);
  if (!checked.ok) {
    const first = checked.issues[0];
    throw apiError(
      422,
      first?.code ?? "request.contract",
      first?.message ?? "Invalid calculation request.",
      first?.path,
    );
  }
  const draft = importDraft(policy, checked.value);
  if (!draft.ok) {
    const { layer, id, message } = draft.issue;
    const path = id
      ? `/calculationPolicy/trialInputs/${id.replaceAll("~", "~0").replaceAll("/", "~1")}`
      : undefined;
    throw apiError(layer === "permission" ? 403 : 422, `request.${layer}`, message, path);
  }
  return normalizedCalculationRequest(checked.value);
}

export function checkPlan(
  bytes: Buffer,
  request: GeometryCalculationRequest,
  engineVersion: string,
) {
  const plan = checkPayload("GeometryPlan", parseEngineJson(bytes));
  const compatible =
    plan.engineVersion === engineVersion && matchesCalculationRequest(plan, request);
  const validHashes =
    compatible &&
    Object.values(planIdentityPayloads(plan, request)).every(
      ({ value, sha }) => sha256(value) === sha,
    );
  if (!validHashes)
    throw apiError(
      502,
      "engine.identity",
      "The plan version, request binding or SHA-256 verification failed.",
    );
  return plan;
}
