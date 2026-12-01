import type { EditLevel } from "@case-studio/config-schema";
import { create } from "zustand";

interface WorkspaceView {
  level: EditLevel;
  navigationHidden: boolean;
  navigationOpen: boolean;
  inspectorHidden: boolean;
  setLevel(level: EditLevel): void;
  toggleNavigation(compact: boolean): void;
  closeNavigation(): void;
  toggleInspector(): void;
}

export const useWorkspace = create<WorkspaceView>((set) => ({
  level: "basic",
  navigationHidden: false,
  navigationOpen: false,
  inspectorHidden: false,
  setLevel: (level) => set({ level }),
  toggleNavigation: (compact) =>
    set((state) =>
      compact
        ? { navigationOpen: !state.navigationOpen }
        : { navigationHidden: !state.navigationHidden },
    ),
  closeNavigation: () => set({ navigationOpen: false }),
  toggleInspector: () => set((state) => ({ inspectorHidden: !state.inspectorHidden })),
}));
