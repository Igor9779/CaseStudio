import {
  Aperture,
  Box,
  ClipboardCheck,
  Download,
  Layers3,
  Magnet,
  PackageOpen,
  PanelTop,
  ScanLine,
  Shield,
  Smartphone,
} from "lucide-react";
import type { Category } from "@case-studio/config-schema";

export const sections = {
  "phone-profile": {
    name: "Phone & Profile",
    icon: Smartphone,
    group: "design",
    description: "Device dimensions and the pinned source profile.",
    categories: ["phoneProfile"],
    measurements: ["phone.width", "phone.height", "phone.thickness"],
  },
  "case-body": {
    name: "Case Body",
    icon: Box,
    group: "design",
    description: "Enclosure dimensions, seating cavity and rear panel.",
    categories: ["caseBody", "fitAndClearances"],
    measurements: [
      "body.width",
      "body.height",
      "body.depth",
      "body.backThickness",
      "body.wallThickness",
      "cavity.fitX",
    ],
  },
  "screen-protection": {
    name: "Screen Protection",
    icon: Shield,
    group: "design",
    description: "Front glass clearance and the retaining rim.",
    categories: ["screenProtection"],
    measurements: [
      "body.rimRadius",
      "body.rimTopZ",
      "body.wallTopZ",
      "cavity.width",
      "cavity.height",
    ],
  },
  "functional-zones": {
    name: "Functional Zones",
    icon: ScanLine,
    group: "design",
    description: "Side controls, USB-C and acoustic access openings.",
    categories: ["buttons", "functionalCutouts"],
    measurements: [],
  },
  "camera-system": {
    name: "Camera System",
    icon: Aperture,
    group: "design",
    description: "The unified opening, separate frame and retention groove.",
    categories: ["cameraOpenings", "cameraFrame"],
    measurements: [
      "camera.aperture.width",
      "camera.aperture.height",
      "groove.width",
      "groove.depth",
      "frame.crestMinimum",
      "frame.crestMaximum",
      "validation.optics.flash.rear-flash.outer-screen",
    ],
  },
  magsafe: {
    name: "MagSafe",
    icon: Magnet,
    group: "design",
    description: "Ring pocket, alignment pocket and remaining panel thickness.",
    categories: ["magSafe"],
    measurements: ["magsafe.ring.width", "magsafe.depth", "magsafe.rear_skin", "magsafe.edge_gap"],
  },
  materials: {
    name: "Materials",
    icon: Layers3,
    group: "design",
    description: "Measured thicknesses from the specified rear material stack.",
    categories: ["leather", "innerLining"],
    measurements: [
      "material.tpu.thickness",
      "material.leather.thickness",
      "material.lining.thickness",
      "material.outer-adhesive.thickness",
      "material.inner-adhesive.thickness",
    ],
  },
  manufacturing: {
    name: "Manufacturing",
    icon: PackageOpen,
    group: "review",
    description: "Process screening and the checks still required for a physical part.",
    categories: ["manufacturing"],
    measurements: [],
  },
  validation: {
    name: "Validation",
    icon: ClipboardCheck,
    group: "review",
    description: "Engineering findings and independent readiness from the reference calculation.",
    categories: ["validation"],
    measurements: [],
  },
  export: {
    name: "Export",
    icon: Download,
    group: "review",
    description: "Inspect the archived GeometryPlan and the template’s supported CAD targets.",
    categories: ["export"],
    measurements: [],
  },
} satisfies Record<
  string,
  {
    name: string;
    icon: typeof PanelTop;
    group: "design" | "review";
    description: string;
    categories: Category[];
    measurements: string[];
  }
>;

export type SectionId = keyof typeof sections;
export const sectionIds = Object.keys(sections).filter(isSectionId);
export const defaultSection: SectionId = "case-body";

export function isSectionId(value: unknown): value is SectionId {
  return typeof value === "string" && Object.hasOwn(sections, value);
}
