import { beforeEach, describe, expect, it } from "vitest";
import { selectCurrentPlan, selectDraftChanged, useConfiguration } from "../stores/configuration";
import { readTheme, settingsKey, useAppSettings } from "../stores/settings";
import { useWorkspace } from "../stores/workspace";
import type { CalculationResponse, CalculationService } from "../services/calculation";
import { createFixtureService } from "../services/reference-fixture";
import fixture from "../services/fixtures/iphone16-v64.json";

const service = createFixtureService(async () => fixture);

beforeEach(() => {
  useConfiguration.setState(useConfiguration.getInitialState(), true);
  useWorkspace.setState(useWorkspace.getInitialState(), true);
  window.localStorage.clear();
});

describe("workspace stores", () => {
  it("persists only a versioned appearance preference", async () => {
    useAppSettings.getState().setTheme("dark");
    await useConfiguration.getState().load(service);
    expect(readTheme(localStorage)).toBe("dark");
    expect(localStorage.length).toBe(1);
    expect(JSON.parse(localStorage.getItem(settingsKey) ?? "")).toEqual({
      version: 1,
      theme: "dark",
    });
  });

  it("recovers from damaged, outdated, unavailable and unsupported settings", () => {
    for (const value of ["{", '{"version":0,"theme":"dark"}', '{"version":1,"theme":"warm"}']) {
      localStorage.setItem(settingsKey, value);
      expect(readTheme(localStorage)).toBe("system");
    }
    expect(
      readTheme({
        getItem() {
          throw new Error("Storage blocked");
        },
      }),
    ).toBe("system");
  });

  it("switches display level and side panels independently", () => {
    const view = useWorkspace.getState();
    view.setLevel("expert");
    view.toggleNavigation(true);
    view.toggleInspector();
    expect(useWorkspace.getState()).toMatchObject({
      level: "expert",
      navigationOpen: true,
      inspectorHidden: true,
    });
    view.closeNavigation();
    expect(useWorkspace.getState().navigationOpen).toBe(false);
  });

  it("keeps an earlier result but stops presenting it as current when the draft changes", async () => {
    await useConfiguration.getState().load(service);
    const before = useConfiguration.getState();
    expect(before.calculation).toBe("success");
    if (!before.draft) throw new Error("Missing state");
    before.setDraft({ ...before.draft, overrides: { caseBody: { "fusion.backThickness": 1.1 } } });
    expect(useConfiguration.getState().last).toBe(before.last);
    expect(useConfiguration.getState().calculation).toBe("stale");
    expect(selectDraftChanged(useConfiguration.getState())).toBe(true);
    expect(selectCurrentPlan(useConfiguration.getState())).toBeNull();
  });

  it("ignores a response arriving after the draft revision changed", async () => {
    await useConfiguration.getState().load(service);
    const initial = useConfiguration.getState();
    if (!initial.library || !initial.draft) throw new Error("Missing state");
    const response = await service.requestGeometryPlan(initial.library.request);
    const pending = Promise.withResolvers<CalculationResponse>();
    const delayed: CalculationService = { ...service, requestGeometryPlan: () => pending.promise };
    const run = initial.calculate(delayed);
    expect(useConfiguration.getState().calculation).toBe("pending");
    initial.setDraft({
      ...initial.draft,
      overrides: { caseBody: { "fusion.backThickness": 1.1 } },
    });
    pending.resolve(response);
    await run;
    expect(useConfiguration.getState().calculation).toBe("stale");
    expect(selectCurrentPlan(useConfiguration.getState())).toBeNull();
  });

  it("applies only the latest request at the same revision", async () => {
    await useConfiguration.getState().load(service);
    const { calculate, library } = useConfiguration.getState();
    if (!library) throw new Error("Missing state");
    const first = Promise.withResolvers<CalculationResponse>();
    const second = Promise.withResolvers<CalculationResponse>();
    const a = calculate({ ...service, requestGeometryPlan: () => first.promise });
    const b = calculate({ ...service, requestGeometryPlan: () => second.promise });
    second.resolve(await service.requestGeometryPlan(library.request));
    await b;
    first.resolve({ ok: false, issue: { code: "unsupported", messageKey: "old", detail: "old" } });
    await a;
    expect(useConfiguration.getState()).toMatchObject({ calculation: "success", issue: null });
  });
});
