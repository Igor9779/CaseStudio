import type { JsonValue } from "@case-studio/config-schema";
import { create } from "zustand";
import {
  applyDraftValue,
  canEdit,
  draftIssues,
  importDraft,
  parseDraftText,
  updateDraftPart,
  validateDraftValue,
} from "../domain/configuration-draft";
import type { DraftIssue, DraftPolicy } from "../domain/configuration-draft";
import { manualOpeningSeed } from "@case-studio/shared/draft-fields";
import type { DraftPart, DraftValues } from "@case-studio/shared/draft-fields";
import { contractIdentity } from "../services/reference-fixture";

export const draftStorageKey = "case-studio:engineering-draft";
export const draftHistoryLimit = 40;
const storageVersion = 1;

interface PendingInput {
  id: string;
  text: string;
  issue?: DraftIssue;
}

interface DraftState {
  policy: DraftPolicy | null;
  revision: number;
  created: boolean;
  enabled: boolean;
  values: DraftValues;
  pending: Readonly<Record<string, PendingInput>>;
  past: readonly DraftValues[];
  future: readonly DraftValues[];
  recovery: string | null;
  mount(policy: DraftPolicy): void;
  createDraft(): void;
  setEnabled(enabled: boolean): void;
  setInput(id: string, part: DraftPart | undefined, text: string): void;
  finishInput(id: string, part: DraftPart | undefined, text: string): void;
  cancelInput(key: string): void;
  edit(id: string, value: JsonValue): void;
  setManual(id: string, manual: boolean): void;
  reset(ids: readonly string[]): void;
  undo(): void;
  redo(): void;
  replace(raw: unknown): DraftIssue | null;
  discard(): void;
}

const fresh = { created: false, enabled: false, values: {}, pending: {}, past: [], future: [] };
export const draftInputKey = (id: string, part?: DraftPart) =>
  part ? [id, ...part.path].join("/") : id;

function restore(storage: Storage | undefined, policy: DraftPolicy): Partial<DraftState> {
  try {
    const text = storage?.getItem(draftStorageKey);
    if (!text) return {};
    const raw: unknown = JSON.parse(text);
    if (
      typeof raw !== "object" ||
      raw === null ||
      !("version" in raw) ||
      raw.version !== storageVersion ||
      !("referenceSha" in raw) ||
      raw.referenceSha !== policy.referenceSha ||
      !("enabled" in raw) ||
      typeof raw.enabled !== "boolean" ||
      !("request" in raw)
    ) {
      return { recovery: "The saved draft has an incompatible version or reference." };
    }
    const checked = importDraft(policy, raw.request, true);
    if (!checked.ok)
      return { recovery: `Saved draft could not be restored. ${checked.issue.message}` };
    return { created: true, enabled: raw.enabled, values: checked.value };
  } catch {
    return {
      recovery:
        "The saved draft could not be read. You can import a configuration or start a new draft.",
    };
  }
}

export function createEngineeringDraftStore(getStorage: () => Storage | undefined) {
  const store = create<DraftState>((set, get) => {
    const complete = (values: DraftValues) => {
      const state = get();
      if (contractIdentity(state.values) === contractIdentity(values)) return;
      set({
        values,
        revision: state.revision + 1,
        past: [...state.past, state.values].slice(-draftHistoryLimit),
        future: [],
      });
    };
    const writableField = (id: string) => {
      const { enabled, values, policy } = get();
      const field = policy?.fields.get(id);
      return enabled && policy && field && !canEdit(field, policy, values) ? field : undefined;
    };

    return {
      ...fresh,
      policy: null,
      revision: 0,
      recovery: null,
      mount(policy) {
        if (get().policy?.referenceSha === policy.referenceSha) {
          if (get().policy !== policy) set({ policy });
          return;
        }
        set({
          ...fresh,
          policy,
          revision: get().revision + 1,
          recovery: null,
          ...restore(getStorage(), policy),
        });
      },
      createDraft() {
        if (get().policy?.fields.size && !get().created)
          set({ ...fresh, created: true, revision: get().revision + 1, recovery: null });
      },
      setEnabled(enabled) {
        if (get().created) set({ enabled });
      },
      setInput(id, part, text) {
        if (writableField(id)) {
          const key = draftInputKey(id, part);
          set((state) => ({ pending: { ...state.pending, [key]: { id, text } } }));
        }
      },
      finishInput(id, part, text) {
        const field = writableField(id);
        if (!field) return;
        const key = draftInputKey(id, part);
        const checked = parseDraftText(text, part?.rule ?? field.rule, id);
        if (!checked.ok) {
          set((state) => ({
            pending: { ...state.pending, [key]: { id, text, issue: checked.issue } },
          }));
          return;
        }
        const { values } = get();
        const value = part ? updateDraftPart(values, field, part, checked.value) : checked.value;
        get().edit(id, value);
        get().cancelInput(key);
      },
      cancelInput(key) {
        if (!Object.hasOwn(get().pending, key)) return;
        const pending = { ...get().pending };
        delete pending[key];
        set({ pending });
      },
      edit(id, value) {
        const field = writableField(id);
        if (!field) return;
        const checked = validateDraftValue(field, value);
        if (checked.ok) complete(applyDraftValue(get().values, field, checked.value));
      },
      setManual(id, manual) {
        const field = writableField(id);
        if (!field?.mode) return;
        if (manual)
          get().edit(id, field.mode === "manualOpening" ? manualOpeningSeed() : field.original);
        else get().reset([id]);
      },
      reset(ids) {
        const values = { ...get().values };
        const keys = new Set(ids);
        for (const id of ids) delete values[id];
        set((state) => ({
          pending: Object.fromEntries(
            Object.entries(state.pending).filter(([, input]) => !keys.has(input.id)),
          ),
        }));
        complete(values);
      },
      undo() {
        const { past, values, future, created } = get();
        const previous = past.at(-1);
        if (created && previous)
          set({
            values: previous,
            revision: get().revision + 1,
            past: past.slice(0, -1),
            future: [values, ...future],
            pending: {},
          });
      },
      redo() {
        const { past, values, future, created } = get();
        const next = future[0];
        if (created && next)
          set({
            values: next,
            revision: get().revision + 1,
            past: [...past, values],
            future: future.slice(1),
            pending: {},
          });
      },
      replace(raw) {
        const { policy } = get();
        if (!policy?.fields.size)
          return { layer: "permission", message: "No compatible reference is available.", id: "" };
        const checked = importDraft(policy, raw);
        if (!checked.ok) return checked.issue;
        set({ created: true, enabled: false, recovery: null, pending: {} });
        complete(checked.value);
        return null;
      },
      discard() {
        set({ ...fresh, revision: get().revision + 1, recovery: null });
        try {
          getStorage()?.removeItem(draftStorageKey);
        } catch {
          /* Storage is optional. */
        }
      },
    };
  });
  store.subscribe((state, previous) => {
    const { values, created, enabled, policy } = state;
    if (
      !created ||
      !policy ||
      policy !== previous.policy ||
      (values === previous.values && created === previous.created && enabled === previous.enabled)
    )
      return;
    try {
      getStorage()?.setItem(
        draftStorageKey,
        JSON.stringify({
          version: storageVersion,
          referenceSha: policy.referenceSha,
          enabled,
          request: {
            ...policy.request,
            calculationPolicy: { mode: "engineering", trialInputs: values },
          },
        }),
      );
    } catch {
      // Local storage is optional. The in-memory draft remains available to export.
    }
  });
  return store;
}

export const useEngineeringDraft = createEngineeringDraftStore(() => {
  try {
    return globalThis.localStorage;
  } catch {
    return undefined;
  }
});
export const selectDraftCount = (state: DraftState) => Object.keys(state.values).length;

export const selectDraftStatus = (state: DraftState) => {
  if (!state.created) return "Reference";
  if (
    Object.values(state.pending).some((input) => input.issue) ||
    (state.policy && draftIssues(state.policy, state.values).length > 0)
  )
    return "Invalid draft";
  if (Object.keys(state.pending).length > 0) return "Editing draft";
  return selectDraftCount(state) > 0 ? "Draft modified" : "Reference";
};

export const selectDraftPlanStatus = (state: DraftState): "reference" | "stale" =>
  selectDraftCount(state) > 0 ? "stale" : "reference";
