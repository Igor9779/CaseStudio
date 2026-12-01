import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router";
import { beforeEach, describe, expect, it } from "vitest";
import { App } from "../app/App";
import { createFixtureService } from "../services/reference-fixture";
import { useConfiguration } from "../stores/configuration";
import { readWorkspaceDisplay, useWorkspace, workspaceStorageKey } from "../stores/workspace";
import fixture from "../services/fixtures/iphone16-v64.json";

const service = createFixtureService(async () => fixture);

function Location() {
  const current = useLocation();
  return (
    <output data-testid="route">
      {current.pathname}
      {current.search}
    </output>
  );
}

function show(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <App service={service} />
      <Location />
    </MemoryRouter>,
  );
}

beforeEach(() => {
  useConfiguration.setState(useConfiguration.getInitialState(), true);
  useWorkspace.setState(useWorkspace.getInitialState(), true);
  localStorage.clear();
});

describe("engineering workspace", () => {
  it("groups camera parameters and exposes search, class, applicability, sorting and support filters", async () => {
    const user = userEvent.setup();
    show("/workspace/camera-system?view=parameters");
    await screen.findByRole("region", { name: "Read-only parameters" });
    await user.click(screen.getByRole("radio", { name: "Expert" }));
    const browser = within(screen.getByRole("region", { name: "Read-only parameters" }));
    expect(browser.getByRole("heading", { name: /Retention groove/ })).toBeTruthy();
    expect(browser.getByRole("heading", { name: /Rounded rectangle geometry/ })).toBeTruthy();
    expect(screen.getByText("29 of 30 parameters supported")).toBeTruthy();
    expect(screen.getByText("Custom Contour").parentElement?.textContent).toContain("Planned");
    await user.selectOptions(
      browser.getByRole("combobox", { name: "Parameter classification" }),
      "derived",
    );
    await user.selectOptions(browser.getByRole("combobox", { name: "Sort parameters" }), "id");
    fireEvent.change(browser.getByRole("searchbox", { name: "Search parameters" }), {
      target: { value: "camera-system.grooveDepth" },
    });
    expect(browser.getByRole("link", { name: "Groove Depth" })).toBeTruthy();
    await user.selectOptions(
      browser.getByRole("combobox", { name: "Mathematical support" }),
      "planned",
    );
    expect(browser.getByText("No records match these filters.")).toBeTruthy();
    await user.click(browser.getByRole("button", { name: "Clear filters" }));
    expect(browser.getByRole("link", { name: "Groove Depth" })).toBeTruthy();
  });

  it("opens a parameter inspector with the actual groove value, dependency, source and cross-links", async () => {
    const user = userEvent.setup();
    show("/workspace/camera-system?inspect=parameter&id=camera-system.grooveDepth&view=parameters");
    const panel = within(await screen.findByRole("complementary", { name: "Parameter Inspector" }));
    expect(panel.getByRole("heading", { name: "Groove Depth" })).toBeTruthy();
    expect(panel.getByText("0.25")).toBeTruthy();
    expect(panel.getByText("Read only")).toBeTruthy();
    expect(panel.getByText("Published minimum").parentElement?.textContent).toContain(
      "Unavailable",
    );
    expect(panel.getByRole("link", { name: "Inspect Radial Fit Clearance" })).toBeTruthy();
    await user.click(panel.getByRole("link", { name: "Inspect Groove depth" }));
    const measurement = within(
      await screen.findByRole("complementary", { name: "Measurement Inspector" }),
    );
    expect(measurement.getByText("Archived measurement")).toBeTruthy();
    await user.click(measurement.getByRole("link", { name: "Inspect Camera Frame" }));
    const component = within(
      await screen.findByRole("complementary", { name: "Component Inspector" }),
    );
    expect(component.getByText("Unknown")).toBeTruthy();
    expect(component.getByText("Physical part")).toBeTruthy();
    await user.click(component.getByRole("link", { name: "Inspect Frame surface" }));
    expect(await screen.findByRole("complementary", { name: "Geometry Inspector" })).toBeTruthy();
  });

  it("shows whether a parameter is planned and leaves unpublished values unavailable", async () => {
    show(
      "/workspace/camera-system?inspect=parameter&id=camera-system.frameMaterial&view=parameters",
    );
    const panel = within(await screen.findByRole("complementary", { name: "Parameter Inspector" }));
    expect(panel.getByText("Planned")).toBeTruthy();
    expect(panel.getByText("Resolved value").parentElement?.textContent).toContain("Unavailable");
    expect(panel.getByText("No direct measurement link published.")).toBeTruthy();
  });

  it("filters measurements by component and category and shows the scope of a lower bound", async () => {
    const user = userEvent.setup();
    show("/workspace/measurements");
    const explorer = within(await screen.findByRole("region", { name: "Measurement results" }));
    expect(explorer.getByText("150 of 150 measurements")).toBeTruthy();
    await user.selectOptions(
      explorer.getByRole("combobox", { name: "Measurement component" }),
      "Camera_Frame",
    );
    await user.selectOptions(
      explorer.getByRole("combobox", { name: "Measurement category" }),
      "Camera system",
    );
    await user.selectOptions(explorer.getByRole("combobox", { name: "Sort measurements" }), "id");
    fireEvent.change(explorer.getByRole("searchbox", { name: "Search measurements" }), {
      target: { value: "frame.radialWebLower" },
    });
    expect(explorer.getByText("Lower bound")).toBeTruthy();
    await user.click(explorer.getByRole("link", { name: /radial web lower/i }));
    const panel = within(
      await screen.findByRole("complementary", { name: "Measurement Inspector" }),
    );
    expect(panel.getByText(/global spatial minimum remains unverified/)).toBeTruthy();
    expect(panel.getByText("Reported error").parentElement?.textContent).toContain("Unknown");
  });

  it("filters the component explorer by type and exposes actual operations", async () => {
    const user = userEvent.setup();
    show("/workspace/components");
    const explorer = within(await screen.findByRole("region", { name: "GeometryPlan components" }));
    expect(explorer.getByText("9 of 9 components")).toBeTruthy();
    await user.selectOptions(
      explorer.getByRole("combobox", { name: "Component type" }),
      "physicalPart",
    );
    expect(explorer.getByText("2 of 9 components")).toBeTruthy();
    await user.click(explorer.getByRole("link", { name: "Camera Frame" }));
    const panel = within(await screen.findByRole("complementary", { name: "Component Inspector" }));
    expect(panel.getByText("Build status").parentElement?.textContent).toContain("Planned");
    expect(panel.getByText(/Declarative CAD operations/)).toBeTruthy();
  });

  it("filters validation by actual parameter, component, domain, severity and evidence status", async () => {
    const user = userEvent.setup();
    show("/workspace/validation");
    const explorer = within(await screen.findByRole("region", { name: "Validation results" }));
    expect(explorer.getByText("64 of 64 checks")).toBeTruthy();
    await user.selectOptions(explorer.getByRole("combobox", { name: "Filter findings" }), "fail");
    await user.selectOptions(
      explorer.getByRole("combobox", { name: "Finding severity" }),
      "warning",
    );
    await user.selectOptions(
      explorer.getByRole("combobox", { name: "Finding category" }),
      "keepout",
    );
    await user.selectOptions(
      explorer.getByRole("combobox", { name: "Finding component" }),
      "Camera_Frame",
    );
    await user.selectOptions(
      explorer.getByRole("combobox", { name: "Finding parameter" }),
      "camera-system.openingWidth",
    );
    expect(explorer.getByText("1 of 64 checks")).toBeTruthy();
    await user.click(explorer.getByRole("link", { name: "Keepout 2" }));
    const panel = within(
      await screen.findByRole("complementary", { name: "Validation Inspector" }),
    );
    expect(panel.getByText("Fail")).toBeTruthy();
    expect(panel.getByText("Archived experimental exception")).toBeTruthy();
    expect(panel.getByText("Critical XYZ").parentElement?.textContent).toContain("-1.225");
    expect(panel.getByRole("link", { name: "Inspect Opening Width" })).toBeTruthy();
    await user.selectOptions(explorer.getByRole("combobox", { name: "Filter findings" }), "pass");
    expect(explorer.getByText("Keepout 2 · Fail")).toBeTruthy();
  });

  it("supports global search using keyboard and opens the selected record on its route", async () => {
    const user = userEvent.setup();
    show("/workspace/case-body");
    await screen.findByRole("tab", { name: "Overview" });
    fireEvent.keyDown(window, { key: "k", metaKey: true });
    const dialog = within(await screen.findByRole("dialog", { name: "Search workspace" }));
    const input = dialog.getByRole("combobox", { name: "Search workspace records" });
    expect(document.activeElement).toBe(input);
    await user.type(input, "camera-system.grooveDepth");
    expect(within(dialog.getByRole("listbox")).getByRole("option").textContent).toContain(
      "camera-system.grooveDepth",
    );
    await user.keyboard("{Enter}");
    expect(screen.queryByRole("dialog", { name: "Search workspace" })).toBeNull();
    expect(await screen.findByRole("complementary", { name: "Parameter Inspector" })).toBeTruthy();
    expect(screen.getByTestId("route").textContent).toContain(
      "/workspace/camera-system?inspect=parameter",
    );
  });

  it("drops unavailable selection URLs and removes selected records on a stale result", async () => {
    show("/workspace/case-body?inspect=parameter&id=absent.parameter");
    await screen.findByRole("heading", { name: "Case Body" });
    await screen.findByRole("tab", { name: "Overview" });
    await waitFor(() =>
      expect(screen.getByTestId("route").textContent).toBe("/workspace/case-body"),
    );
    await userEvent.click(screen.getByRole("link", { name: "Inspect Overall width" }));
    expect(
      await screen.findByRole("complementary", { name: "Measurement Inspector" }),
    ).toBeTruthy();
    const state = useConfiguration.getState();
    if (!state.draft) throw new Error("Missing draft");
    const draft = { ...state.draft, overrides: { caseBody: { "fusion.backThickness": 1.1 } } };
    act(() => state.setDraft(draft));
    expect(screen.queryByRole("complementary", { name: "Measurement Inspector" })).toBeNull();
    expect(screen.getByTestId("route").textContent).toBe("/workspace/measurements");
  });

  it("persists only versioned display controls and safely ignores corrupt preferences", () => {
    const state = useWorkspace.getState();
    state.setLevel("expert");
    state.toggleInspector();
    state.setFilter("measurements", "component", "Camera_Frame");
    state.setSearchQuery("groove");
    expect(readWorkspaceDisplay(localStorage)).toEqual({
      level: "expert",
      navigationHidden: false,
      inspectorHidden: true,
    });
    const raw = localStorage.getItem(workspaceStorageKey) ?? "";
    expect(raw.includes("Camera_Frame")).toBe(false);
    expect(raw.includes("groove")).toBe(false);
    localStorage.setItem(workspaceStorageKey, "broken");
    expect(readWorkspaceDisplay(localStorage).level).toBe("basic");
  });
});
