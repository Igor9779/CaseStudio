import { create } from "zustand";
import type { FusionBridgeReport } from "@case-studio/config-schema";
import type { FusionBuildSummary, PrepareFusionBuild } from "@case-studio/shared/fusion-build";
import { prepareBuild, importBuildResult } from "../services/fusion-builds";

interface FusionBuildState {
  last: FusionBuildSummary | null;
  phase: "idle" | "preparing" | "importing";
  issue: string | null;
  prepare(intent: PrepareFusionBuild): Promise<void>;
  importReport(entry: FusionBuildSummary, report: FusionBridgeReport): Promise<void>;
}

const message = (error: unknown) =>
  error instanceof Error ? error.message : "The local Fusion preparation request failed.";

export const useFusionBuilds = create<FusionBuildState>((set, get) => ({
  last: null,
  phase: "idle",
  issue: null,
  async prepare(intent) {
    if (get().phase !== "idle") return;
    set({ phase: "preparing", issue: null });
    try {
      set({ last: await prepareBuild(intent) });
    } catch (error) {
      set({ issue: message(error) });
    } finally {
      set({ phase: "idle" });
    }
  },
  async importReport(entry, report) {
    if (get().phase !== "idle" || get().last?.id !== entry.id) return;
    set({ phase: "importing", issue: null });
    try {
      set({ last: await importBuildResult(entry, report) });
    } catch (error) {
      set({ issue: message(error) });
    } finally {
      set({ phase: "idle" });
    }
  },
}));
