import type {
  Category,
  GeometryPlan,
  ParameterDefinition,
  PlanMeasurement,
  PlanValue,
} from "@case-studio/config-schema";
import type { ReferenceLibrary } from "../services/calculation";
import { findingLabels, labelFor, nameOf } from "./display";
import { sectionIds, sections } from "./sections";
import type { SectionId } from "./sections";

export interface ParameterEntry {
  id: string;
  definition: ParameterDefinition | undefined;
  resolved: PlanValue | undefined;
}

export const entityKinds = [
  "parameter",
  "measurement",
  "component",
  "finding",
  "geometry",
] as const;
export type EntityKind = (typeof entityKinds)[number];
export interface Selection {
  kind: EntityKind;
  id: string;
}
export type LinkKind =
  | "dependency"
  | "impact"
  | "valueSource"
  | "checkParameter"
  | "checkMeasurement"
  | "checkComponent"
  | "checkGeometry"
  | "measurementComponent"
  | "measurementGeometry"
  | "componentGeometry"
  | "componentDependency";
export interface EngineeringLink {
  from: Selection;
  to: Selection;
  kind: LinkKind;
}
export interface SearchEntry extends Selection {
  label: string;
  section: string;
  keywords: string;
}

export const cameraGroups: Record<string, string> = {
  strategy: "Camera contour",
  openingWidth: "Opening dimensions",
  openingHeight: "Opening dimensions",
  openingPosition: "Opening position",
  asymmetricContour: "Asymmetric geometry",
  cornerRadius: "Rounded rectangle geometry",
  frameEnabled: "Camera frame",
  frameWallThickness: "Camera frame",
  frameMaterial: "Camera frame",
  grooveDepth: "Retention groove",
  grooveWidth: "Retention groove",
  retainedStack: "Retention groove",
  innerFlangeThickness: "Retention flanges",
  outerFlangeThickness: "Retention flanges",
  flangeOverlap: "Retention flanges",
  frameHeight: "Frame height",
  variableHeightProfile: "Frame height",
  transitionLength: "Frame height",
  innerBevelEnabled: "Inner bevel",
  bevelAngle: "Inner bevel",
  bevelWidth: "Inner bevel",
  leatherOpeningAllowance: "Material openings",
  liningOpeningAllowance: "Material openings",
  leatherEnabled: "Material openings",
  liningEnabled: "Material openings",
  cameraClearance: "Optical clearance",
  flashClearance: "Optical clearance",
  radialFitClearance: "Mechanical clearance",
  axialFitClearance: "Mechanical clearance",
  magsafeEnabled: "Mechanical clearance",
};
export const cameraGroupOrder = [...new Set(Object.values(cameraGroups))];

export const categoryLabels: Partial<Record<Category, string>> = {
  phoneProfile: "Phone profile",
  caseBody: "Case body",
  fitAndClearances: "Fit & clearance",
  screenProtection: "Screen protection",
  buttons: "Buttons",
  functionalCutouts: "Functional cutouts",
  cameraOpenings: "Camera openings",
  cameraFrame: "Camera frame",
  magSafe: "MagSafe",
  leather: "Leather",
  innerLining: "Inner lining",
  additionalFeatures: "Additional features",
};

export const classificationLabels = {
  phoneProfile: "Factory phone data",
  userEditable: "Design parameters",
  derived: "Derived values",
  manufacturing: "Manufacturing settings",
  engineeringConstraint: "Engineering constraints",
  internal: "Internal parameters",
} satisfies Record<ParameterDefinition["classification"], string>;

export const componentTypes = {
  physicalPart: "Physical part",
  finishMaterial: "Finish material",
  purchasedComponent: "Purchased component",
  referenceGeometry: "Reference geometry",
  constructionGeometry: "Construction geometry",
  cutPattern: "Cut pattern",
} satisfies Record<GeometryPlan["components"][number]["kind"], string>;

export const domainLabels = {
  geometry: "Geometry",
  optical: "Optical",
  mechanical: "Mechanical",
  spatialThickness: "Spatial thickness",
  keepout: "Keepout",
  magSafe: "MagSafe",
  manufacturing: "Manufacturing",
  nativeCAD: "Native CAD",
  physical: "Physical",
  rf: "RF",
} satisfies Record<GeometryPlan["validation"]["records"][number]["domain"], string>;

export const kindLabels: Record<EntityKind, string> = {
  parameter: "Parameter",
  measurement: "Measurement",
  component: "Component",
  finding: "Validation",
  geometry: "Geometry",
};

const byId = <T extends { id: string }>(rows: readonly T[]) =>
  new Map(rows.map((row) => [row.id, row]));

export function parameterLabel(item: ParameterEntry) {
  const id = item.id.slice(item.id.indexOf(".") + 1);
  return item.definition?.title.en ?? nameOf(id);
}

export function findingLabel(id: string) {
  return findingLabels[id] ?? nameOf(id);
}

export function parameterSection(item: ParameterEntry): SectionId {
  if (item.id.startsWith("camera-system.")) return "camera-system";
  if (!item.definition) {
    const stage = item.resolved?.affectedStages[0];
    if (stage && ["camera", "frame", "groove", "bevel", "finish"].includes(stage))
      return "camera-system";
    if (stage === "magsafe") return "magsafe";
    if (stage === "materials") return "materials";
    if (stage === "functional") return "functional-zones";
  }
  return (
    sectionIds.find((id) => {
      const categories: readonly Category[] = sections[id].categories;
      return item.definition && categories.includes(item.definition.category);
    }) ?? "case-body"
  );
}

export function selectionKey({ kind, id }: Selection) {
  return `${kind}:${id}`;
}

export function sameSelection(left: Selection, right: Selection | null) {
  return left.kind === right?.kind && left.id === right.id;
}

export function readSelection(query: URLSearchParams): Selection | null {
  const kind = entityKinds.find((item) => item === query.get("inspect"));
  const id = query.get("id");
  return kind && id ? { kind, id } : null;
}

export function measurementCategory(row: PlanMeasurement, domain: string | undefined) {
  if (domain) return domain;
  const category = row.id.split(".")[0];
  switch (category) {
    case "phone":
      return "Phone profile";
    case "body":
      return "Case body";
    case "cavity":
      return "Seating cavity";
    case "opening":
      return "Functional zones";
    case "frame":
    case "groove":
    case "camera":
      return "Camera system";
    case "magsafe":
      return "MagSafe";
    case "finish":
    case "material":
      return "Materials";
    default:
      return "Other";
  }
}

const sampledMethods = new Set([
  "sampledNormalRay",
  "sampledClosedShellIntegration",
  "sampledMeshNormalExit",
  "sampledDownFacingFacet",
]);
const lowerMethods = new Set([
  "stationSplineBoundaryLowerBound",
  "continuousMeridionalLowerBound",
  "continuousRadialContactLowerBound",
  "continuousEngineeringEnvelope",
]);
const lowerPlannerDimensions = new Set([
  "opening.right.transverseWebLower",
  "opening.left.transverseWebLower",
  "opening.bottom.transverseWebLower",
  "magsafe.housing_clearance_lower",
  "magsafe.camera_clearance_lower",
  "magsafe.functional_clearance_lower",
  "frame.radialWebLower",
  "frame.grooveCoreLower",
  "frame.upperFlangeLower",
  "validation.thickness.radial",
  "validation.thickness.upper-web",
  "validation.thickness.upper-flange",
]);

export function measurementKind(row: PlanMeasurement, native: boolean) {
  if (native) return "Native measurement";
  if (sampledMethods.has(row.method)) return "Sampled estimate";
  if (lowerMethods.has(row.method) || lowerPlannerDimensions.has(row.id)) return "Lower bound";
  if (row.method === "rearHorizontalPlaneUpperBound") return "Upper bound";
  if (row.confidence === "unknown") return "Uncertain";
  if (row.source === "manufacturer") return "Manufacturer nominal";
  if (row.source === "archived") return "Archived measurement";
  return row.source === "engineering" ? "Engineering estimate" : "Calculated value";
}

export function buildEngineeringIndex(library: ReferenceLibrary, plan: GeometryPlan) {
  const definitions = byId([...library.catalog.definitions, ...library.cameraCatalog.definitions]);
  const values = plan.resolvedConfiguration?.values ?? {};
  const parameters = new Map(
    [...new Set([...definitions.keys(), ...Object.keys(values)])].map((id) => [
      id,
      { id, definition: definitions.get(id), resolved: values[id] } satisfies ParameterEntry,
    ]),
  );
  const measurements = byId(plan.measurements);
  const components = byId(plan.components);
  const findings = new Map(plan.validation.records.map((row) => [row.result.checkId, row]));
  const geometry = byId(plan.geometry.objects);
  const operations = new Map<string, GeometryPlan["operations"]>();
  for (const operation of plan.operations) {
    const bucket = operations.get(operation.componentRef) ?? [];
    bucket.push(operation);
    operations.set(operation.componentRef, bucket);
  }
  const maps = {
    parameter: parameters,
    measurement: measurements,
    component: components,
    finding: findings,
    geometry,
  };
  const edges = new Map<string, EngineeringLink>();
  const outgoing = new Map<string, EngineeringLink[]>();
  const incoming = new Map<string, EngineeringLink[]>();
  const unavailable = new Map<string, EngineeringLink[]>();
  const add = (from: Selection, to: Selection, kind: LinkKind) => {
    const a = selectionKey(from);
    const b = selectionKey(to);
    const key = `${a}|${kind}|${b}`;
    if (edges.has(key)) return;
    const edge = { from, to, kind };
    if (!maps[from.kind].has(from.id) || !maps[to.kind].has(to.id)) {
      const present = maps[from.kind].has(from.id) ? a : b;
      const bucket = unavailable.get(present) ?? [];
      if (
        !bucket.some(
          (item) =>
            selectionKey(item.from) === a && selectionKey(item.to) === b && item.kind === kind,
        )
      )
        bucket.push(edge);
      unavailable.set(present, bucket);
      return;
    }
    edges.set(key, edge);
    const head = outgoing.get(a) ?? [];
    head.push(edge);
    outgoing.set(a, head);
    const tail = incoming.get(b) ?? [];
    tail.push(edge);
    incoming.set(b, tail);
  };
  for (const item of parameters.values()) {
    const p = { kind: "parameter", id: item.id } as const;
    for (const id of new Set([
      ...(item.definition?.dependsOn ?? []),
      ...(item.resolved?.dependencies ?? []),
    ]))
      add(p, { kind: "parameter", id }, "dependency");
    for (const id of item.resolved?.affectedComponents ?? [])
      add(p, { kind: "component", id }, "impact");
    if (item.resolved?.source === "derived" && measurements.has(item.resolved.sourceRef))
      add(p, { kind: "measurement", id: item.resolved.sourceRef }, "valueSource");
    for (const id of item.definition?.checkRefs ?? []) {
      // Catalog checkRefs can point at historical Python symbols.
      if (findings.has(id)) add({ kind: "finding", id }, p, "checkParameter");
    }
  }
  for (const row of findings.values()) {
    const f = { kind: "finding", id: row.result.checkId } as const;
    for (const id of row.parameterRefs) add(f, { kind: "parameter", id }, "checkParameter");
    for (const id of row.componentRefs) add(f, { kind: "component", id }, "checkComponent");
    for (const id of row.measurementRefs) add(f, { kind: "measurement", id }, "checkMeasurement");
    for (const id of row.geometryRefs) add(f, { kind: "geometry", id }, "checkGeometry");
  }
  for (const row of measurements.values()) {
    const m = { kind: "measurement", id: row.id } as const;
    add(m, { kind: "component", id: row.componentRef }, "measurementComponent");
    for (const id of row.geometryRefs) add(m, { kind: "geometry", id }, "measurementGeometry");
  }
  for (const row of components.values()) {
    const c = { kind: "component", id: row.id } as const;
    for (const id of row.geometryRefs) add(c, { kind: "geometry", id }, "componentGeometry");
    for (const id of row.dependencies) add(c, { kind: "component", id }, "componentDependency");
    for (const id of row.measurementRefs)
      add({ kind: "measurement", id }, c, "measurementComponent");
    for (const id of row.checkRefs) add({ kind: "finding", id }, c, "checkComponent");
  }
  function label(selection: Selection) {
    if (selection.kind === "parameter") {
      const item = parameters.get(selection.id);
      return item ? parameterLabel(item) : selection.id;
    }
    if (selection.kind === "measurement") return labelFor(selection.id);
    if (selection.kind === "finding") return findingLabel(selection.id);
    return nameOf(selection.id);
  }
  const entries: SearchEntry[] = [];
  for (const item of parameters.values()) {
    const id = parameterSection(item);
    entries.push({
      kind: "parameter",
      id: item.id,
      label: parameterLabel(item),
      section: sections[id].name,
      keywords: Object.values(item.definition?.title ?? {}).join(" "),
    });
  }
  for (const item of measurements.values())
    entries.push({
      kind: "measurement",
      id: item.id,
      label: labelFor(item.id),
      section: "Measurements",
      keywords: item.method,
    });
  for (const item of components.values())
    entries.push({
      kind: "component",
      id: item.id,
      label: nameOf(item.id),
      section: "Components",
      keywords: `${item.material ?? ""} ${item.purpose}`,
    });
  for (const [id, item] of findings)
    entries.push({
      kind: "finding",
      id,
      label: findingLabel(id),
      section: "Validation",
      keywords: domainLabels[item.domain],
    });

  function related(selection: Selection, direction: "incoming" | "outgoing", kind: LinkKind) {
    const rows =
      (direction === "incoming" ? incoming : outgoing).get(selectionKey(selection)) ?? [];
    return rows
      .filter((row) => row.kind === kind)
      .map((row) => (direction === "incoming" ? row.from : row.to));
  }
  function measurementFindings(id: string) {
    return related({ kind: "measurement", id }, "incoming", "checkMeasurement").flatMap(
      ({ id }) => {
        const finding = findings.get(id);
        return finding ? [finding] : [];
      },
    );
  }
  return {
    plan,
    parameters,
    measurements,
    components,
    findings,
    geometry,
    operations,
    evidence: byId(plan.provenance.evidence),
    sources: byId(plan.provenance.sources),
    edges: [...edges.values()],
    unavailable,
    entries,
    label,
    related,
    measurementFindings,
    has: (selection: Selection) => maps[selection.kind].has(selection.id),
  };
}

export type EngineeringIndex = ReturnType<typeof buildEngineeringIndex>;

export function selectionHref(selection: Selection, index: EngineeringIndex) {
  const { kind, id } = selection;
  const parameter = index.parameters.get(id);
  const section =
    kind === "parameter" && parameter
      ? parameterSection(parameter)
      : kind === "finding"
        ? "validation"
        : kind === "measurement"
          ? "measurements"
          : "components";
  const query = new URLSearchParams({ inspect: kind, id });
  if (kind === "parameter") query.set("view", "parameters");
  return `/workspace/${section}?${query}`;
}

export function matchesSearch(query: string, ...fields: string[]) {
  const subject = fields.join(" ").toLocaleLowerCase("en");
  return query
    .trim()
    .toLocaleLowerCase("en")
    .split(/\s+/)
    .every((token) => subject.includes(token));
}

export function searchWorkspace(index: EngineeringIndex, query: string, kind = "all") {
  const term = query.trim().toLocaleLowerCase("en");
  return index.entries
    .filter(
      (entry) =>
        (kind === "all" || entry.kind === kind) &&
        matchesSearch(term, entry.label, entry.id, entry.section, entry.keywords),
    )
    .sort((a, b) => {
      const rank = (row: SearchEntry) =>
        row.id.toLocaleLowerCase("en") === term
          ? 0
          : row.label.toLocaleLowerCase("en") === term
            ? 1
            : row.label.toLocaleLowerCase("en").startsWith(term)
              ? 2
              : 3;
      return rank(a) - rank(b) || a.label.localeCompare(b.label);
    });
}
