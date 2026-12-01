import type { GeometryLibraryManifest } from "@case-studio/config-schema";
import type { CalculationProblem, EngineHealth } from "@case-studio/shared/local-calculation";
import type { DraftPolicy } from "@case-studio/shared/draft-policy";
import { contractIdentity } from "@case-studio/shared/request-identity";
import { ApiError, apiError } from "./errors.js";
import type { PythonRunner } from "./python-runner.js";
import { checkPayload, parseEngineJson } from "./validation.js";

export function createEngineProbe(runner: Pick<PythonRunner, "describe">, policy: DraftPolicy) {
  let engine: EngineHealth = { status: "checking" };
  let library: GeometryLibraryManifest | null = null;
  let lastCheck = -Infinity;
  let pending: Promise<void> | null = null;
  return {
    status: () => engine,
    library: () => library,
    refresh() {
      if (pending || engine.status === "ready" || performance.now() - lastCheck < 5000)
        return pending;
      lastCheck = performance.now();
      pending = (async () => {
        try {
          const result = await runner.describe();
          const manifest = checkPayload("GeometryLibraryManifest", parseEngineJson(result.stdout));
          const expected = policy.request;
          const actual = manifest.defaultRequest;
          const pins = (request: typeof expected) => ({
            profileRef: request.configuration.profileRef,
            templateRef: request.configuration.templateRef,
            catalogRef: request.configuration.catalogRef,
            validationPolicy: request.validationPolicy,
          });
          if (
            actual.schemaVersion !== expected.schemaVersion ||
            contractIdentity(pins(actual)) !== contractIdentity(pins(expected)) ||
            [...policy.fields.keys()].some((id) => !manifest.engineeringTrialInputs.includes(id))
          ) {
            throw apiError(
              503,
              "engine.incompatible",
              "Python does not match the pinned editor contracts.",
            );
          }
          library = manifest;
          engine = {
            status: "ready",
            engineVersion: manifest.engineVersion,
            schemaVersion: manifest.schemaVersion,
            probeMs: result.timings.pythonMs,
          };
        } catch (error) {
          library = null;
          engine = {
            status: "unavailable",
            error:
              error instanceof ApiError
                ? error.problem
                : { code: "engine.unavailable", detail: "Python could not be verified." },
          };
        } finally {
          pending = null;
        }
      })();
      return pending;
    },
    markUnavailable(error: CalculationProblem) {
      library = null;
      engine = { status: "unavailable", error };
      lastCheck = performance.now();
    },
  };
}

export type EngineProbe = ReturnType<typeof createEngineProbe>;
