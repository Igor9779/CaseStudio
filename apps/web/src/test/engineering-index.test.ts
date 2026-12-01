import { beforeAll, describe, expect, it } from "vitest";
import type { GeometryPlan } from "@case-studio/config-schema";
import {
  buildEngineeringIndex,
  matchesSearch,
  measurementKind,
  readSelection,
  searchWorkspace,
  selectionHref,
  selectionKey,
} from "../domain/engineering";
import { browserRows, groupName } from "../components/engineering/ParameterBrowser";
import { createFixtureService } from "../services/reference-fixture";
import type { ReferenceLibrary } from "../services/calculation";
import fixture from "../services/fixtures/iphone16-v64.json";

let library: ReferenceLibrary;
let plan: GeometryPlan;
let index: ReturnType<typeof buildEngineeringIndex>;

beforeAll(async () => {
  const service = createFixtureService(async () => fixture);
  library = await service.loadReferenceLibrary();
  const result = await service.requestGeometryPlan(library.request);
  if (!result.ok) throw new Error(result.issue.detail);
  plan = result.plan;
  index = buildEngineeringIndex(library, plan);
});

describe("GeometryPlan index", () => {
  it("indexes actual catalogs, plan records, and geometry without duplicate edges", () => {
    expect(library.catalog.definitions.length + library.cameraCatalog.definitions.length).toBe(196);
    expect(index.measurements.size).toBe(150);
    expect(index.components.size).toBe(9);
    expect(index.findings.size).toBe(64);
    expect(index.geometry.size).toBe(97);
    expect(index.edges.every((edge) => index.has(edge.from) && index.has(edge.to))).toBe(true);
    const ids = new Set(
      index.edges.map((edge) => selectionKey(edge.from) + edge.kind + selectionKey(edge.to)),
    );
    expect(ids.size).toBe(index.edges.length);
  });

  it("links groove depth to its published value and never guesses the similarly named panel thickness", () => {
    const groove = { kind: "parameter", id: "camera-system.grooveDepth" } as const;
    expect(index.related(groove, "outgoing", "valueSource")).toEqual([
      { kind: "measurement", id: "groove.depth" },
    ]);
    expect(
      index.related({ kind: "measurement", id: "groove.depth" }, "incoming", "valueSource"),
    ).toEqual([groove]);
    expect(
      index.related({ kind: "parameter", id: "fusion.backThickness" }, "outgoing", "valueSource"),
    ).toEqual([]);
  });

  it("walks canonical check, component, and geometry references in both directions", () => {
    const measurement = { kind: "measurement", id: "groove.depth" } as const;
    const frame = { kind: "component", id: "Camera_Frame" } as const;
    const keepout = { kind: "finding", id: "keepout.dielectricThickness" } as const;
    expect(index.related(measurement, "outgoing", "measurementComponent")).toEqual([frame]);
    expect(index.related(frame, "outgoing", "componentGeometry")).toContainEqual({
      kind: "geometry",
      id: "frame.surface",
    });
    expect(index.related(keepout, "outgoing", "checkParameter")).toContainEqual({
      kind: "parameter",
      id: "camera-system.openingWidth",
    });
    expect(index.related(frame, "incoming", "checkComponent")).toContainEqual(keepout);
  });

  it("retains the IDs of unavailable references but does not emit navigation edges to them", () => {
    const changed = structuredClone(plan);
    changed.components
      .find((row) => row.id === "Camera_Frame")
      ?.geometryRefs.push("missing.surface");
    const next = buildEngineeringIndex(library, changed);
    const frame = { kind: "component", id: "Camera_Frame" } as const;
    expect(next.related(frame, "outgoing", "componentGeometry").map(({ id }) => id)).not.toContain(
      "missing.surface",
    );
    expect(next.unavailable.get(selectionKey(frame))).toEqual([
      { from: frame, to: { kind: "geometry", id: "missing.surface" }, kind: "componentGeometry" },
    ]);
  });

  it("uses the documented measurement semantics for bounds, samples, archive and unknown", () => {
    const kind = (id: string) => {
      const row = index.measurements.get(id);
      if (!row) throw new Error(id);
      return measurementKind(row, false);
    };
    expect(kind("frame.radialWebLower")).toBe("Lower bound");
    expect(kind("validation.protection.rear-camera-1.apple-flat")).toBe("Upper bound");
    expect(kind("frame.sampledNormal")).toBe("Sampled estimate");
    expect(kind("groove.depth")).toBe("Archived measurement");
    expect(kind("phone.width")).toBe("Manufacturer nominal");
    expect(kind("body.height")).toBe("Calculated value");
    expect(kind("validation.mechanics.installation")).toBe("Uncertain");
  });

  it("allows Expert camera grouping without expanding public edit permissions", () => {
    const expert = browserRows(index, "camera-system", "expert");
    const camera = expert.filter((item) => item.id.startsWith("camera-system."));
    expect(camera).toHaveLength(30);
    expect(new Set(camera.map((row) => groupName("camera-system", row))).size).toBe(13);
    expect(camera.every((row) => row.definition.editPolicy === "readOnly")).toBe(true);
    expect(
      browserRows(index, "camera-system", "basic").some(
        ({ id }) => id === "camera-system.grooveDepth",
      ),
    ).toBe(false);
  });

  it("searches labels and exact IDs and makes shareable inspection URLs", () => {
    expect(matchesSearch("groove depth", "camera-system.grooveDepth", "Groove Depth")).toBe(true);
    const record = searchWorkspace(index, "camera-system.grooveDepth")[0];
    expect(record?.id).toBe("camera-system.grooveDepth");
    if (!record) throw new Error("Search result missing");
    const url = new URL(selectionHref(record, index), "http://local");
    expect(url.pathname).toBe("/workspace/camera-system");
    expect(readSelection(url.searchParams)).toEqual({
      kind: "parameter",
      id: "camera-system.grooveDepth",
    });
    expect(readSelection(new URLSearchParams("inspect=unsupported&id=org.example"))).toBeNull();
  });
});
