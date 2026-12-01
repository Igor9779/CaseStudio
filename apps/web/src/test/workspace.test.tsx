import { act, fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useNavigate } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { App } from "../app/App";
import { NumberInput } from "../components/ui/controls";
import { createFixtureService } from "../services/reference-fixture";
import { useAppSettings } from "../stores/settings";
import { useConfiguration } from "../stores/configuration";
import { useWorkspace } from "../stores/workspace";
import fixture from "../services/fixtures/iphone16-v64.json";

const service = createFixtureService(async () => fixture);

beforeEach(() => {
  useConfiguration.setState(useConfiguration.getInitialState(), true);
  useWorkspace.setState(useWorkspace.getInitialState(), true);
  useAppSettings.setState({ theme: "system" });
});

function NavigationTest() {
  const navigate = useNavigate();
  return (
    <>
      <button
        onClick={() => {
          void navigate(-1);
        }}
      >
        History back
      </button>
      <button
        onClick={() => {
          void navigate(1);
        }}
      >
        History forward
      </button>
    </>
  );
}

function workspace(route = "/", history = false) {
  return render(
    <MemoryRouter initialEntries={[route]}>
      <App service={service} />
      {history && <NavigationTest />}
    </MemoryRouter>,
  );
}

async function loaded() {
  await screen.findByRole("tab", { name: "Overview" });
}

describe("Case Studio workspace", () => {
  it("opens the default Case Body with actual measurements, fixture and disconnected services", async () => {
    workspace();
    expect(await screen.findByRole("heading", { name: "Case Body" })).toBeTruthy();
    await loaded();
    expect(screen.getByRole("img", { name: /Rear XY/ })).toBeTruthy();
    const inspector = within(screen.getByRole("complementary", { name: "Workspace inspector" }));
    expect(inspector.getByText("74.23")).toBeTruthy();
    expect(inspector.getByText("iPhone 16")).toBeTruthy();
    expect(screen.getByRole("button", { name: "Fixture mode" })).toBeTruthy();
    expect(screen.getByText("Calculation service: disconnected")).toBeTruthy();
    expect(screen.getByText("Fusion: disconnected")).toBeTruthy();
  });

  it("supports direct section routes, active links, back and forward", async () => {
    const user = userEvent.setup();
    workspace("/workspace/camera-system", true);
    await screen.findByRole("heading", { name: "Camera System" });
    const navigation = within(screen.getByRole("navigation", { name: "Design sections" }));
    expect(
      navigation.getByRole("link", { name: "Camera System" }).getAttribute("aria-current"),
    ).toBe("page");
    await user.click(navigation.getByRole("link", { name: "MagSafe" }));
    expect(screen.getByRole("heading", { name: "MagSafe" })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "History back" }));
    expect(screen.getByRole("heading", { name: "Camera System" })).toBeTruthy();
    await user.click(screen.getByRole("button", { name: "History forward" }));
    expect(screen.getByRole("heading", { name: "MagSafe" })).toBeTruthy();
  });

  it("uses the route fallback for invalid section IDs", async () => {
    workspace("/workspace/invalid");
    expect(await screen.findByRole("heading", { name: "Page not found" })).toBeTruthy();
    await userEvent.click(screen.getByRole("link", { name: "Return to workspace" }));
    expect(screen.getByRole("heading", { name: "Case Body" })).toBeTruthy();
  });

  it("exposes the real Phone Library and a truthful planned Projects state", async () => {
    const user = userEvent.setup();
    workspace("/projects");
    expect(await screen.findByRole("heading", { name: "Project library planned" })).toBeTruthy();
    const nav = within(screen.getByRole("navigation", { name: "Application" }));
    await user.click(nav.getByRole("link", { name: "Phone Library" }));
    expect(await screen.findByText(/apple\.iphone16@1\.0\.0/)).toBeTruthy();
  });

  it("supports light, dark and system appearance", async () => {
    const user = userEvent.setup();
    workspace("/settings");
    const control = screen.getByRole("combobox", { name: "Theme" });
    await user.selectOptions(control, "dark");
    expect(document.documentElement.dataset.theme).toBe("dark");
    await user.selectOptions(control, "light");
    expect(document.documentElement.dataset.theme).toBe("light");
    await user.selectOptions(control, "system");
    expect(document.documentElement.dataset.theme).toBe("light");
  });

  it("keeps parameters read-only when Advanced and Expert are selected", async () => {
    const user = userEvent.setup();
    workspace();
    await loaded();
    const overview = screen.getByRole("tab", { name: "Overview" });
    overview.focus();
    await user.keyboard("{ArrowRight}");
    expect(screen.getByRole("tab", { name: "Parameters" }).getAttribute("aria-selected")).toBe(
      "true",
    );
    await user.click(screen.getByRole("radio", { name: "Advanced" }));
    expect(useWorkspace.getState().level).toBe("advanced");
    await user.click(screen.getByRole("radio", { name: "Expert" }));
    expect(useWorkspace.getState().level).toBe("expert");
    const table = within(screen.getByRole("region", { name: "Read-only parameters" }));
    const fields = table.getAllByRole<HTMLInputElement>("spinbutton");
    expect(fields.length).toBeGreaterThan(1);
    expect(fields.every((field) => field.readOnly)).toBe(true);
  });

  it("shows Keepout 2 fail, incomplete optics and the narrowly scoped exception", async () => {
    workspace("/workspace/validation");
    await loaded();
    const list = screen.getByRole("list");
    const keepout = within(list).getByRole("heading", { name: "Keepout 2" }).closest("li");
    const flash = within(list).getByRole("heading", { name: "Flash envelope" }).closest("li");
    expect(keepout?.textContent).toContain("Fail");
    expect(keepout?.textContent).toContain("Archived experimental exception");
    expect(flash?.textContent).toContain("Inconclusive");
    await userEvent.selectOptions(
      screen.getByRole("combobox", { name: "Filter findings" }),
      "fail",
    );
    expect(within(list).queryByRole("heading", { name: "Flash envelope" })).toBeNull();
  });

  it("hides stale measurements when configuration changes", async () => {
    workspace();
    await loaded();
    const state = useConfiguration.getState();
    if (!state.draft) throw new Error("Missing state");
    const draft = { ...state.draft, overrides: { caseBody: { "fusion.backThickness": 1.1 } } };
    act(() => state.setDraft(draft));
    expect(screen.getByRole("heading", { name: "Calculation required" })).toBeTruthy();
    expect(screen.getByText("Result outdated")).toBeTruthy();
    expect(screen.queryByText("74.23")).toBeNull();
  });

  it("opens the provenance dialog, sets focus and restores focus after Escape", async () => {
    const user = userEvent.setup();
    workspace();
    await loaded();
    const button = screen.getByRole("button", { name: "Fixture mode" });
    await user.click(button);
    const dialog = screen.getByRole("dialog", { name: "Reference data source" });
    expect(document.activeElement).toBe(
      within(dialog).getByRole("button", { name: "Close dialog" }),
    );
    fireEvent(dialog, new Event("cancel", { cancelable: true }));
    expect(screen.queryByRole("dialog", { name: "Reference data source" })).toBeNull();
    expect(document.activeElement).toBe(button);
  });

  it("exports the one real JSON asset and shows native outputs as planned", async () => {
    workspace("/workspace/export");
    await loaded();
    expect(screen.getByRole("link", { name: "Download JSON" }).getAttribute("download")).toBe(
      "iphone16-v64-geometry-plan.json",
    );
    expect(screen.getAllByText("Native executor required")).toHaveLength(6);
  });
});

describe("NumberInput", () => {
  it("displays a precision without rounding a committed engineering value", async () => {
    const user = userEvent.setup();
    const changed = vi.fn();
    render(
      <NumberInput
        value={0.123456789}
        label="Clearance"
        unit="mm"
        precision={3}
        onChange={changed}
      />,
    );
    const input = screen.getByRole<HTMLInputElement>("spinbutton", { name: "Clearance" });
    expect(input.value).toBe("0.123");
    await user.tab();
    expect(input.value).toBe("0.123456789");
    await user.keyboard("{Enter}");
    expect(changed).toHaveBeenCalledWith(0.123456789);
  });

  it("exposes errors, disabled controls and native readonly behavior", () => {
    render(
      <>
        <NumberInput value={1} label="Disabled" disabled error="Unavailable" />
        <NumberInput value={1} label="Read only" readOnly />
      </>,
    );
    const disabled = screen.getByRole<HTMLInputElement>("spinbutton", { name: "Disabled" });
    expect(disabled.disabled).toBe(true);
    expect(disabled.getAttribute("aria-invalid")).toBe("true");
    const id = disabled.getAttribute("aria-describedby");
    expect(id && document.getElementById(id)?.textContent).toBe("Unavailable");
    expect(screen.getByRole<HTMLInputElement>("spinbutton", { name: "Read only" }).readOnly).toBe(
      true,
    );
  });
});
