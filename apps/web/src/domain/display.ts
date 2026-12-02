import type {
  GeometryPlan,
  PlanEngineeringEvidence,
  PlanMeasurement,
  Unit,
} from "@case-studio/config-schema";
import type { Tone } from "../components/ui/presentation";

export const unitLabels = {
  mm: "mm",
  deg: "°",
  mm2: "mm²",
  mm3: "mm³",
  count: "",
  unitless: "",
} satisfies Record<Unit, string>;

export const measureLabels: Partial<Record<string, string>> = {
  "phone.width": "Phone width",
  "phone.height": "Phone height",
  "phone.thickness": "Phone thickness",
  "body.width": "Overall width",
  "body.height": "Overall height",
  "body.depth": "Overall depth",
  "body.backThickness": "Rear panel",
  "body.wallThickness": "Side wall",
  "cavity.width": "Cavity width",
  "cavity.height": "Cavity height",
  "cavity.fitX": "Fit clearance X",
  "cavity.fitY": "Fit clearance Y",
  "body.rimRadius": "Rim radius",
  "body.rimTopZ": "Rim top Z",
  "body.wallTopZ": "Wall top Z",
  "camera.aperture.width": "Aperture width",
  "camera.aperture.height": "Aperture height",
  "groove.width": "Groove width",
  "groove.depth": "Groove depth",
  "frame.crestMinimum": "Minimum crest depth",
  "frame.crestMaximum": "Maximum crest depth",
  "magsafe.depth": "Pocket depth",
  "magsafe.rear_skin": "Remaining rear skin",
  "magsafe.ring.width": "Ring diameter",
  "magsafe.edge_gap": "Alignment gap",
  "material.TPU_Case.thickness": "TPU panel",
  "material.tpu.thickness": "TPU panel",
  "material.leather.thickness": "Leather",
  "material.lining.thickness": "Lining",
  "material.outer-adhesive.thickness": "Outer adhesive",
  "material.inner-adhesive.thickness": "Inner adhesive",
  "validation.optics.flash.rear-flash.outer-screen": "Flash clearance lower bound",
};

export function numeric(value: number, digits = 2) {
  return new Intl.NumberFormat("en", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
    useGrouping: false,
  }).format(value);
}

export function nameOf(id: string) {
  return id
    .replace(/([a-z])([A-Z])/g, "$1 $2")
    .replace(/[._-]/g, " ")
    .replace(/^./, (first) => first.toUpperCase());
}

export function labelFor(id: string) {
  return measureLabels[id] ?? nameOf(id.split(".").slice(1).join("."));
}

export function measurements(plan: GeometryPlan, ids: readonly string[]): PlanMeasurement[] {
  return ids.flatMap((id) => {
    const row = plan.measurements.find((entry) => entry.id === id);
    return row ? [row] : [];
  });
}

export const findingStatus = {
  pass: { label: "Pass", tone: "success" },
  fail: { label: "Fail", tone: "danger" },
  inconclusive: { label: "Inconclusive", tone: "warning" },
  notRun: { label: "Not run", tone: "neutral" },
  notApplicable: { label: "Not applicable", tone: "neutral" },
  warning: { label: "Warning", tone: "warning" },
  unsupported: { label: "Unsupported", tone: "neutral" },
} satisfies Record<PlanEngineeringEvidence["status"], { label: string; tone: Tone }>;

export const readinessStatus = {
  pass: findingStatus.pass,
  fail: findingStatus.fail,
  inconclusive: findingStatus.inconclusive,
  blocked: { label: "Blocked", tone: "danger" },
  notRun: findingStatus.notRun,
  eligible: { label: "Eligible", tone: "info" },
  pending: { label: "Pending", tone: "warning" },
} satisfies Record<GeometryPlan["readiness"]["engineering"], { label: string; tone: Tone }>;

export const findingLabels: Partial<Record<string, string>> = {
  "keepout.dielectricThickness": "Keepout 2",
  "optics.flash.rear-flash": "Flash envelope",
  "optics.lens.rear-camera-1": "Camera 1 field of view",
  "optics.lens.rear-camera-2": "Camera 2 field of view",
  "verification.brep": "Full case BRep",
  "verification.fit": "Physical fit",
  "verification.rf": "RF validation",
  "thickness.normal": "Spatial thickness",
  "mechanics.installation": "Mechanical installation",
};
