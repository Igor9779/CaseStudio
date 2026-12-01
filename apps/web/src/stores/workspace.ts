import type { EditLevel } from "@case-studio/config-schema";
import { create } from "zustand";

type DisplaySettings = {
  level: EditLevel;
  navigationHidden: boolean;
  inspectorHidden: boolean;
};
const defaults: DisplaySettings = {
  level: "basic",
  navigationHidden: false,
  inspectorHidden: false,
};
export const workspaceStorageKey = "case-studio.web.workspace";

export function readWorkspaceDisplay(storage: Pick<Storage, "getItem">): DisplaySettings {
  try {
    const value: unknown = JSON.parse(storage.getItem(workspaceStorageKey) ?? "null");
    if (!value || typeof value !== "object" || !("version" in value) || value.version !== 1)
      return { ...defaults };
    const level = "level" in value ? value.level : null;
    return {
      level:
        level === "basic" || level === "advanced" || level === "expert" ? level : defaults.level,
      navigationHidden: "navigationHidden" in value && value.navigationHidden === true,
      inspectorHidden: "inspectorHidden" in value && value.inspectorHidden === true,
    };
  } catch {
    return { ...defaults };
  }
}

function initialDisplay() {
  try {
    return readWorkspaceDisplay(window.localStorage);
  } catch {
    return { ...defaults };
  }
}

interface WorkspaceView extends DisplaySettings {
  navigationOpen: boolean;
  searchQuery: string;
  filters: Record<string, Record<string, string>>;
  setLevel(level: EditLevel): void;
  toggleNavigation(compact: boolean): void;
  closeNavigation(): void;
  toggleInspector(): void;
  showInspector(): void;
  setSearchQuery(query: string): void;
  setFilter(scope: string, field: string, value: string): void;
  resetFilters(scope: string): void;
}

export const useWorkspace = create<WorkspaceView>((set, get) => {
  const updateDisplay = (patch: Partial<DisplaySettings>, persist = true) => {
    set(patch);
    if (!persist) return;
    const { level, navigationHidden, inspectorHidden } = get();
    try {
      window.localStorage.setItem(
        workspaceStorageKey,
        JSON.stringify({
          version: 1,
          level,
          navigationHidden,
          inspectorHidden,
        }),
      );
    } catch {
      // The in-memory view is usable when preferences cannot be written.
    }
  };

  return {
    ...initialDisplay(),
    navigationOpen: false,
    searchQuery: "",
    filters: {},
    setLevel: (level) => updateDisplay({ level }),
    toggleNavigation: (compact) =>
      compact
        ? set((state) => ({ navigationOpen: !state.navigationOpen }))
        : updateDisplay({ navigationHidden: !get().navigationHidden }),
    closeNavigation: () => set({ navigationOpen: false }),
    toggleInspector: () => updateDisplay({ inspectorHidden: !get().inspectorHidden }),
    showInspector: () => updateDisplay({ inspectorHidden: false }, false),
    setSearchQuery: (searchQuery) => set({ searchQuery }),
    setFilter: (scope, field, value) =>
      set((state) => ({
        filters: { ...state.filters, [scope]: { ...state.filters[scope], [field]: value } },
      })),
    resetFilters: (scope) =>
      set((state) => ({
        filters: { ...state.filters, [scope]: {} },
      })),
  };
});

const emptyFilters: Readonly<Record<string, string>> = Object.freeze({});

export function useExplorerFilters(scope: string) {
  const filters = useWorkspace((state) => state.filters[scope] ?? emptyFilters);
  const set = useWorkspace((state) => state.setFilter);
  const reset = useWorkspace((state) => state.resetFilters);
  return {
    filters,
    set: (field: string, value: string) => set(scope, field, value),
    reset: () => reset(scope),
  };
}
