import type { CaseConfiguration, GeometryPlan } from "@case-studio/config-schema";
import { create } from "zustand";
import type {
  CalculationIssue,
  CalculationService,
  ReferenceLibrary,
} from "../services/calculation";
import { contractIdentity } from "../services/reference-fixture";

export type CalculationPhase = "idle" | "pending" | "success" | "error" | "stale";

interface ConfigurationState {
  library: ReferenceLibrary | null;
  draft: CaseConfiguration | null;
  revision: number;
  requestId: number;
  calculation: CalculationPhase;
  issue: CalculationIssue | null;
  last: { plan: GeometryPlan; revision: number } | null;
  load(service: CalculationService): Promise<void>;
  calculate(service: CalculationService): Promise<void>;
  setDraft(configuration: CaseConfiguration): void;
}

function freezeReference(value: object) {
  for (const child of Object.values(value)) {
    if (child !== null && typeof child === "object") freezeReference(child);
  }
  Object.freeze(value);
}

function unavailable(error: unknown): CalculationIssue {
  return {
    code: "serviceUnavailable",
    messageKey: "calculation.serviceUnavailable",
    detail: error instanceof Error ? error.message : "The workspace data is unavailable.",
  };
}

export const useConfiguration = create<ConfigurationState>((set, get) => ({
  library: null,
  draft: null,
  revision: 0,
  requestId: 0,
  calculation: "idle",
  issue: null,
  last: null,

  async load(service) {
    const state = get();
    if (state.library || state.calculation === "pending") return;
    const id = state.requestId + 1;
    set({ calculation: "pending", requestId: id, issue: null });
    try {
      const library = await service.loadReferenceLibrary();
      if (get().requestId !== id) return;
      freezeReference(library.configuration);
      set({ library, draft: library.configuration });
      await get().calculate(service);
    } catch (error) {
      if (get().requestId === id) set({ calculation: "error", issue: unavailable(error) });
    }
  },

  async calculate(service) {
    const { library, draft, revision, requestId } = get();
    if (!library || !draft) return;
    const id = requestId + 1;
    set({ calculation: "pending", requestId: id, issue: null });
    try {
      const result = await service.requestGeometryPlan({
        ...library.request,
        configuration: draft,
      });
      if (get().requestId !== id || get().revision !== revision) return;
      if (result.ok) {
        set({ calculation: "success", last: { plan: result.plan, revision } });
      } else {
        set({ calculation: "error", issue: result.issue });
      }
    } catch (error) {
      if (get().requestId === id && get().revision === revision) {
        set({ calculation: "error", issue: unavailable(error) });
      }
    }
  },

  setDraft(draft) {
    const state = get();
    if (!state.draft || contractIdentity(state.draft) === contractIdentity(draft)) return;
    set({
      draft,
      revision: state.revision + 1,
      requestId: state.requestId + 1,
      calculation: "stale",
      issue: null,
    });
  },
}));

export const selectCurrentPlan = (state: ConfigurationState) =>
  state.last?.revision === state.revision ? state.last.plan : null;

export const selectDraftChanged = (state: ConfigurationState) =>
  Boolean(
    state.library &&
    state.draft &&
    contractIdentity(state.library.configuration) !== contractIdentity(state.draft),
  );
