import { create } from "zustand";
import type { GeometryCalculationRequest } from "@case-studio/config-schema";
import { isActiveJob } from "@case-studio/shared/local-calculation";
import type {
  CalculationHealth,
  CalculationJob,
  CalculationProblem,
  JobStatus,
} from "@case-studio/shared/local-calculation";
import { normalizedCalculationRequest } from "@case-studio/shared/request-identity";
import { assertJob, CalculationHttpError, pollDelay } from "../services/http-calculation";
import type { LiveResult, LiveService } from "../services/http-calculation";
import { draftRequestIdentity } from "../domain/configuration-draft";
import { selectCurrentPlan, useConfiguration } from "./configuration";
import { selectDraftCount, selectDraftStatus, useEngineeringDraft } from "./engineering-draft";

interface Submitted {
  token: number;
  revision: number;
  started: number;
  id: string | null;
  requestSha256: string | null;
  status: JobStatus | "submitting" | "downloading";
  cancelling: boolean;
}

interface Calculated extends LiveResult {
  job: CalculationJob;
  revision: number;
  modified: boolean;
  receivedAt: number;
  frontendMs: number | null;
}

type Connection =
  | { state: "checking" }
  | { state: "reachable"; health: CalculationHealth }
  | { state: "unreachable"; issue: CalculationProblem };

interface State {
  active: Submitted | null;
  last: Calculated | null;
  issue: CalculationProblem | null;
  lastStatus: JobStatus | null;
  connection: Connection;
  check(service: LiveService, signal: AbortSignal): Promise<void>;
  calculate(
    service: LiveService,
    request: GeometryCalculationRequest,
    revision: number,
  ): Promise<void>;
  cancel(service: LiveService): Promise<void>;
  recordRender(jobId: string): void;
}

const errorOf = (error: unknown): CalculationProblem =>
  error instanceof CalculationHttpError
    ? error.problem
    : { code: "service.failure", detail: "The calculation did not finish in the local API." };

export function createLiveCalculationStore(delay = pollDelay) {
  let nextToken = 0;
  let nextProbe = 0;
  return create<State>((set, get) => ({
    active: null,
    last: null,
    issue: null,
    lastStatus: null,
    connection: { state: "checking" },

    async check(service, signal) {
      const token = ++nextProbe;
      try {
        const health = await service.health(signal);
        if (!signal.aborted && token === nextProbe)
          set({ connection: { state: "reachable", health } });
      } catch (error) {
        if (!signal.aborted && token === nextProbe)
          set({ connection: { state: "unreachable", issue: errorOf(error) } });
      }
    },

    async calculate(service, supplied, revision) {
      if (get().active) return;
      const request = normalizedCalculationRequest(structuredClone(supplied));
      const token = ++nextToken;
      set({
        active: {
          token,
          revision,
          started: Date.now(),
          id: null,
          requestSha256: null,
          status: "submitting",
          cancelling: false,
        },
        issue: null,
        lastStatus: null,
      });
      const sameRun = () => get().active?.token === token;
      const deadline = AbortSignal.timeout(10 * 60 * 1000);
      let id: string | undefined;
      let terminal = false;
      try {
        const identity = await draftRequestIdentity(request);
        let job = await service.submit(request);
        id = job.id;
        assertJob(job, identity);
        if (!sameRun()) {
          if (isActiveJob(job.status)) void service.cancel(id).catch(() => {});
          return;
        }
        const active = get().active!;
        set({ active: { ...active, id, requestSha256: identity, status: job.status } });
        if (active.cancelling && isActiveJob(job.status)) {
          job = await service.cancel(id);
          assertJob(job, identity, id);
        }
        while (isActiveJob(job.status)) {
          await delay(deadline);
          job = await service.status(id, deadline);
          assertJob(job, identity, id);
          if (!sameRun()) return;
          set({ active: { ...get().active!, status: job.status } });
        }
        terminal = true;
        if (!sameRun()) return;
        if (job.hasResult && !get().active!.cancelling) {
          set({ active: { ...get().active!, status: "downloading" } });
          const computed = await service.result(job, request, deadline);
          if (!sameRun()) return;
          if (!get().active!.cancelling) {
            set({
              last: {
                ...computed,
                job,
                revision,
                modified: Object.keys(request.calculationPolicy.trialInputs ?? {}).length > 0,
                receivedAt: performance.now(),
                frontendMs: null,
              },
              active: null,
              lastStatus: job.status,
            });
            return;
          }
        }
        set({
          active: null,
          lastStatus: job.status,
          issue:
            job.error ??
            (get().active?.cancelling && job.status !== "cancelled"
              ? {
                  code: "job.finishedBeforeCancel",
                  detail: "The job finished before cancellation. Its result was discarded.",
                }
              : null),
        });
      } catch (error) {
        if (id && !terminal) void service.cancel(id).catch(() => {});
        if (sameRun())
          set({
            active: null,
            lastStatus: "failed",
            issue: deadline.aborted
              ? { code: "job.timeout", detail: "The browser stopped waiting for this calculation." }
              : errorOf(error),
          });
      }
    },

    async cancel(service) {
      const active = get().active;
      if (!active || active.cancelling) return;
      set({ active: { ...active, cancelling: true } });
      if (!active.id || !active.requestSha256 || active.status === "downloading") return;
      try {
        const job = await service.cancel(active.id);
        assertJob(job, active.requestSha256, active.id);
        if (get().active?.token === active.token && job.status === "cancelled")
          set({ active: null, lastStatus: "cancelled", issue: null });
      } catch (error) {
        if (get().active?.token === active.token) set({ issue: errorOf(error) });
      }
    },

    recordRender(jobId) {
      const last = get().last;
      if (last?.job.id === jobId && last.frontendMs === null)
        set({ last: { ...last, frontendMs: performance.now() - last.receivedAt } });
    },
  }));
}

export const useLiveCalculation = createLiveCalculationStore();

export function useWorkspacePlan() {
  const reference = useConfiguration(selectCurrentPlan);
  const last = useLiveCalculation((state) => state.last);
  const created = useEngineeringDraft((state) => state.created);
  const revision = useEngineeringDraft((state) => state.revision);
  const count = useEngineeringDraft(selectDraftCount);
  const status = useEngineeringDraft(selectDraftStatus);
  if (!reference || !created || !last || (!count && last.modified)) {
    return { plan: reference, source: "reference" as const, result: null };
  }
  const valid = status !== "Invalid draft" && status !== "Editing draft";
  return {
    plan: last.plan,
    source: valid && last.revision === revision ? ("current" as const) : ("previous" as const),
    result: last,
  };
}

export function connectionLabel(connection: Connection) {
  if (connection.state === "unreachable") return "API unavailable";
  if (connection.state === "checking" || connection.health.engine.status === "checking")
    return "Checking Python";
  return connection.health.engine.status === "ready" ? "Connected" : "Python unavailable";
}
