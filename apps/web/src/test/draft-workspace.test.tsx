import { fireEvent, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { beforeEach, expect, it } from "vitest";
import { App } from "../app/App";
import { createFixtureService } from "../services/reference-fixture";
import fixture from "../services/fixtures/iphone16-v64.json";
import { useConfiguration } from "../stores/configuration";
import { useEngineeringDraft } from "../stores/engineering-draft";
import { useWorkspace } from "../stores/workspace";

const service = createFixtureService(async () => fixture);

beforeEach(() => {
  localStorage.clear();
  useConfiguration.setState(useConfiguration.getInitialState(), true);
  useWorkspace.setState(useWorkspace.getInitialState(), true);
  useEngineeringDraft.setState(useEngineeringDraft.getInitialState(), true);
});

it("edits draft-only inputs in the existing browser, marks stale data and links the diff to the inspector", async () => {
  const user = userEvent.setup();
  render(
    <MemoryRouter initialEntries={["/workspace/case-body"]}>
      <App service={service} />
    </MemoryRouter>,
  );
  await user.click(await screen.findByRole("button", { name: "Create draft" }));
  await user.click(screen.getByRole("radio", { name: "Expert" }));
  expect(screen.queryByRole("region", { name: "Engineering draft editor" })).toBeNull();
  await user.click(screen.getByRole("checkbox", { name: "Engineering Draft Mode" }));
  const editor = within(screen.getByRole("region", { name: "Engineering draft editor" }));
  const panel = within(editor.getByRole("region", { name: "Back panel thickness draft input" }));
  const field = panel.getByRole("textbox", { name: "Back panel thickness" });
  expect((field as HTMLInputElement).value).toBe("1");
  await user.clear(field);
  await user.tab();
  expect(panel.getByRole("alert").textContent).toContain("decimal point or comma");
  expect(screen.getByText("Invalid draft")).toBeTruthy();
  await user.type(field, "1,0500001{Enter}");
  expect(screen.getByText("Draft modified")).toBeTruthy();
  expect(screen.getByRole("region", { name: "Configuration draft" }).dataset.planStatus).toBe(
    "stale",
  );
  expect((screen.getByRole("button", { name: "Calculate" }) as HTMLButtonElement).disabled).toBe(
    true,
  );
  field.focus();
  fireEvent.keyDown(field, { key: "z", ctrlKey: true });
  expect(useEngineeringDraft.getState().values["fusion.backThickness"]).toBe(1.0500001);
  await user.click(editor.getByRole("checkbox", { name: "Only modified" }));
  expect(editor.queryByRole("region", { name: "Side wall thickness draft input" })).toBeNull();
  await user.click(screen.getByRole("button", { name: "Changes (1)" }));
  const diff = within(screen.getByRole("dialog", { name: "Configuration changes" }));
  expect(diff.getByText("1.0500001")).toBeTruthy();
  await user.click(diff.getByRole("link", { name: "Back panel thickness" }));
  expect(await screen.findByRole("complementary", { name: "Parameter Inspector" })).toBeTruthy();
  await user.click(screen.getByRole("button", { name: "Undo" }));
  expect(screen.getByRole("region", { name: "Configuration draft" }).dataset.planStatus).toBe(
    "reference",
  );
});
