import type {
  EditLevel,
  GeometryPlan,
  JsonValue,
  ParameterDefinition,
} from "@case-studio/config-schema";
import metadata from "./draft-metadata.json" with { type: "json" };

const sections = {
  fitAndClearances: "case-body",
  caseBody: "case-body",
  screenProtection: "screen-protection",
  functionalCutouts: "functional-zones",
  buttons: "functional-zones",
  magSafe: "magsafe",
  leather: "materials",
  innerLining: "materials",
} as const satisfies Partial<Record<ParameterDefinition["category"], string>>;
type SectionId = (typeof sections)[keyof typeof sections] | "camera-system";

type Scalar = "number" | "integer" | "boolean" | "enum" | "string";
export type DraftValues = Readonly<Record<string, JsonValue>>;
type Shape = "manualOpening" | "asymmetric";
type Constraint = "positive" | "nonnegative";
export interface InputRule {
  allowedValues?: readonly JsonValue[];
  range?: { minimum?: number; maximum?: number };
  dataType: Scalar;
  constraint?: Constraint;
}

export interface DraftField {
  id: string;
  title: string;
  section: SectionId;
  level: EditLevel;
  definition?: ParameterDefinition;
  rule: InputRule;
  unit: string | null;
  original: JsonValue;
  support: "supported" | "supportedWithLimits";
  limits: string | null;
  shape?: Shape;
  mode?: "manualOpening" | "manualWidth";
  requires?: { id: string; values: readonly JsonValue[]; message: string };
  conflicts?: readonly string[];
  referenceIds: string[];
}

export interface DraftPart {
  path: readonly string[];
  title: string;
  rule: InputRule;
  original: JsonValue;
  unit: string | null;
}

const positive = { dataType: "number", constraint: "positive" } as const;
const numeric = { dataType: "number" } as const;
const asymmetric = metadata.asymmetricDefaults;
const manually = metadata.manualOpening;
const parts: Record<Shape, DraftPart[]> = {
  manualOpening: [
    {
      path: ["width"],
      title: "Opening width",
      rule: positive,
      original: manually.width,
      unit: "mm",
    },
    {
      path: ["height"],
      title: "Opening height",
      rule: positive,
      original: manually.height,
      unit: "mm",
    },
    {
      path: ["center", "x"],
      title: "Opening center X",
      rule: numeric,
      original: manually.center.x,
      unit: "mm",
    },
    {
      path: ["center", "y"],
      title: "Opening center Y",
      rule: numeric,
      original: manually.center.y,
      unit: "mm",
    },
  ],
  asymmetric: [
    {
      path: ["cameraRadius"],
      title: "Camera lobe radius",
      rule: positive,
      original: null,
      unit: "mm",
    },
    {
      path: ["flashRadius"],
      title: "Flash lobe radius",
      rule: positive,
      original: null,
      unit: "mm",
    },
    {
      path: ["flashShift", "x"],
      title: "Flash shift X",
      rule: numeric,
      original: asymmetric.flashShift.x,
      unit: "mm",
    },
    {
      path: ["flashShift", "y"],
      title: "Flash shift Y",
      rule: numeric,
      original: asymmetric.flashShift.y,
      unit: "mm",
    },
    {
      path: ["shoulderRadius"],
      title: "Shoulder radius",
      rule: positive,
      original: asymmetric.shoulderRadius,
      unit: "mm",
    },
    {
      path: ["transitionLength"],
      title: "Asymmetric transition length",
      rule: positive,
      original: asymmetric.transitionLength,
      unit: "mm",
    },
    {
      path: ["stations"],
      title: "Contour stations",
      rule: { dataType: "integer", range: { minimum: 16, maximum: 256 } },
      original: asymmetric.stations,
      unit: null,
    },
  ],
};

export const getDraftParts = (shape: Shape) => parts[shape];
export const manualOpeningSeed = (): JsonValue => structuredClone(manually);
export const cameraStrategyId = "camera-system.strategy";

const locked = new Set(["phoneProfile", "derived", "internal", "engineeringConstraint"]);
const trialIds = new Set(metadata.trialInputIds);
export const draftReferenceSha = metadata.referenceConfigurationSha256;

const catalogFields = [
  "fusion.wallThickness",
  "fusion.backThickness",
  "fusion.fitClearance",
  "fusion.rearAirGap",
  "fusion.innerFillet",
  "fusion.outerFillet",
  "fusion.frontGlassGap",
  "fusion.lipFillet",
  "fusion.lipHeight",
  "fusion.retentionInset",
  "fusion.bottomCutoutExtraClearance",
  "fusion.buttonClearance",
  "fusion.buttonCutoutExtraClearance",
  "fusion.cutoutOverrun",
  "fusion.cutoutRadius",
  "fusion.openCutoutBottomLipHeight",
  "fusion.openCutoutButtonLipHeight",
  "fusion.openCutoutControlLipHeight",
  "fusion.openCutoutTransitionLength",
  "fusion.magSafeAlignmentGap",
  "fusion.magSafeAlignmentLength",
  "fusion.magSafeAlignmentWidth",
  "fusion.magSafeInnerDiameter",
  "fusion.magSafeInsertThickness",
  "fusion.magSafeOuterDiameter",
  "fusion.magSafePocketDepth",
  "v64.LEATHER",
  "v64.LINING",
  cameraStrategyId,
  "camera-system.cornerRadius",
  "camera-system.asymmetricContour",
  "camera-system.cameraClearance",
  "camera-system.flashClearance",
  "camera-system.frameEnabled",
  "camera-system.frameWallThickness",
  "camera-system.radialFitClearance",
  "camera-system.flangeOverlap",
  "camera-system.axialFitClearance",
  "camera-system.innerFlangeThickness",
  "camera-system.outerFlangeThickness",
  "camera-system.frameHeight",
  "camera-system.variableHeightProfile",
  "camera-system.transitionLength",
  "camera-system.innerBevelEnabled",
  "camera-system.bevelWidth",
  "camera-system.bevelAngle",
  "camera-system.leatherOpeningAllowance",
  "camera-system.liningOpeningAllowance",
  "camera-system.leatherEnabled",
  "camera-system.liningEnabled",
  "camera-system.magsafeEnabled",
];

const fromEngine = [
  ["preview.wallHeight", "Wall height override", "case-body", "mm"],
  ["preview.fitX", "Fit clearance X", "case-body", "mm"],
  ["preview.fitY", "Fit clearance Y", "case-body", "mm"],
  ["preview.outerAdhesive", "Outer adhesive thickness", "materials", "mm"],
  ["preview.innerAdhesive", "Inner adhesive thickness", "materials", "mm"],
  ["preview.magnetAdhesive", "Magnet adhesive thickness", "magsafe", "mm"],
  ["engineering.manualOpening", "Manual opening", "camera-system", "mm"],
  ["engineering.grooveDepth", "Groove depth override", "camera-system", "mm"],
  ["engineering.grooveWidth", "Manual groove width", "camera-system", "mm"],
] as const;

const camera = (id: string) => "camera-system." + id;
const enabled = (id: string, label: string) => ({
  id: camera(id),
  values: [true],
  message: `Enable ${label} to use this input.`,
});
const frame = enabled("frameEnabled", "the camera frame");
const magSafe = enabled("magsafeEnabled", "MagSafe");
const leather = enabled("leatherEnabled", "leather");
const lining = enabled("liningEnabled", "the lining");
const bevel = enabled("innerBevelEnabled", "the inner bevel");

const titles: Record<string, string> = {
  "fusion.wallThickness": "Side wall thickness",
  "fusion.backThickness": "Back panel thickness",
  "v64.LEATHER": "Leather thickness",
  "v64.LINING": "Lining thickness",
  "camera-system.frameEnabled": "Camera frame enabled",
  "camera-system.magsafeEnabled": "MagSafe enabled",
  "camera-system.leatherEnabled": "Leather enabled",
  "camera-system.liningEnabled": "Lining enabled",
};
const basic = new Set([
  "fusion.wallThickness",
  "fusion.backThickness",
  "fusion.fitClearance",
  "v64.LEATHER",
  "v64.LINING",
]);
const eligibility: Record<string, DraftField["requires"]> = Object.fromEntries([
  ...[
    "frameWallThickness",
    "radialFitClearance",
    "flangeOverlap",
    "axialFitClearance",
    "innerFlangeThickness",
    "outerFlangeThickness",
    "frameHeight",
    "variableHeightProfile",
    "transitionLength",
    "innerBevelEnabled",
  ].map((id) => [camera(id), frame]),
  ...["bevelAngle", "bevelWidth"].map((id) => [camera(id), bevel]),
  ...catalogFields.filter((id) => id.startsWith("fusion.magSafe")).map((id) => [id, magSafe]),
  ["preview.magnetAdhesive", magSafe],
  ["engineering.grooveDepth", frame],
  ["engineering.grooveWidth", frame],
  ["v64.LEATHER", leather],
  ["preview.outerAdhesive", leather],
  [camera("leatherOpeningAllowance"), leather],
  ["v64.LINING", lining],
  ["preview.innerAdhesive", lining],
  [camera("liningOpeningAllowance"), lining],
  [
    camera("cornerRadius"),
    {
      id: cameraStrategyId,
      values: ["auto", "roundedRectangle"],
      message: "Use Automatic or Rounded Rectangle for a corner radius.",
    },
  ],
  [
    camera("asymmetricContour"),
    {
      id: cameraStrategyId,
      values: ["auto", "asymmetric"],
      message: "Use Automatic or Asymmetric for these contour inputs.",
    },
  ],
]);

const exclusive: Record<string, string[]> = {
  [camera("cornerRadius")]: [camera("asymmetricContour")],
  [camera("asymmetricContour")]: [camera("cornerRadius")],
  [camera("bevelWidth")]: [camera("bevelAngle")],
  [camera("bevelAngle")]: [camera("bevelWidth")],
  "fusion.fitClearance": ["preview.fitX", "preview.fitY"],
  "preview.fitX": ["fusion.fitClearance"],
  "preview.fitY": ["fusion.fitClearance"],
};
const sizes: Record<string, Constraint> = {
  [camera("cornerRadius")]: "positive",
  [camera("cameraClearance")]: "nonnegative",
  [camera("flashClearance")]: "nonnegative",
  [camera("frameWallThickness")]: "positive",
  [camera("radialFitClearance")]: "positive",
  [camera("flangeOverlap")]: "positive",
  [camera("leatherOpeningAllowance")]: "nonnegative",
  [camera("liningOpeningAllowance")]: "nonnegative",
};

const limits: Record<string, string> = {
  [camera("frameHeight")]:
    "Crest height is relative to skin. Lens protection and optical clearance require calculation.",
  [camera("variableHeightProfile")]:
    "Only the existing profile modes are accepted. Crest safety requires calculation.",
  "engineering.grooveDepth":
    "The retained stack, radial capture and glass gap require calculation.",
  "engineering.grooveWidth":
    "Manual width must fit the retained stack and axial fit. These are evaluated by Python.",
  [camera("outerFlangeThickness")]:
    "The outer flange has conditional support in the groove solver.",
  [camera("bevelAngle")]:
    "Angle is measured from Z. Use a width or an angle. Bevel clearance requires calculation.",
  [camera("bevelWidth")]: "Use a width or an angle. Bevel clearance requires calculation.",
  [camera("transitionLength")]:
    "Crest transitions depend on the selected height profile and contour.",
};

const isScalar = (type: ParameterDefinition["dataType"]): type is Scalar =>
  type !== "array" && type !== "object";

export function draftFields(
  plan: GeometryPlan,
  definitions: readonly ParameterDefinition[],
): Map<string, DraftField> {
  const catalog = new Map(definitions.map((definition) => [definition.id, definition]));
  const resolvedValues = plan.resolvedConfiguration?.values ?? {};
  const fields = new Map<string, DraftField>();
  if (plan.input.configurationSha256 !== draftReferenceSha) return fields;
  const ordered = new Set([
    "fusion.wallThickness",
    "fusion.backThickness",
    cameraStrategyId,
    "engineering.manualOpening",
    "engineering.grooveDepth",
    "engineering.grooveWidth",
    ...catalogFields,
    ...fromEngine.map(([id]) => id),
  ]);
  for (const id of ordered) {
    const definition = catalog.get(id);
    const resolved = resolvedValues[id];
    if (
      !resolved ||
      !trialIds.has(id) ||
      !["supported", "supportedWithLimits"].includes(resolved.support) ||
      (definition && locked.has(definition.classification))
    )
      continue;

    const projection = fromEngine.find(([key]) => key === id);
    const shape =
      id === "engineering.manualOpening"
        ? "manualOpening"
        : id === camera("asymmetricContour")
          ? "asymmetric"
          : undefined;
    const profile = id === camera("variableHeightProfile");
    const type = definition?.dataType ?? "number";
    if (!shape && !profile && !isScalar(type)) continue;
    const allowedValues =
      id === cameraStrategyId
        ? definition?.allowedValues?.filter(
            (value) =>
              typeof value === "string" &&
              ["supported", "partial"].includes(
                plan.resolvedConfiguration?.strategies[value] ?? "",
              ),
          )
        : profile
          ? ["uniform", "variable", "meridianLimited"]
          : definition?.allowedValues;
    const constraint = sizes[id];
    const opponent = exclusive[id];
    const requires = eligibility[id];

    const width = id === "engineering.grooveWidth";
    const depth = id === "engineering.grooveDepth";
    const referenceIds =
      shape === "manualOpening"
        ? [camera("openingWidth"), camera("openingHeight"), camera("openingPosition")]
        : depth
          ? [camera("grooveDepth")]
          : width
            ? [camera("grooveWidth")]
            : [];
    const original =
      depth || width ? (resolvedValues[referenceIds[0]!]?.value ?? null) : (resolved.value ?? null);
    fields.set(id, {
      id,
      title:
        projection?.[1] ??
        titles[id] ??
        definition?.title.en ??
        id
          .slice(id.indexOf(".") + 1)
          .replace(/([a-z])([A-Z])/g, "$1 $2")
          .replace(/^./, (first) => first.toUpperCase()),
      section:
        projection?.[2] ??
        (id === camera("magsafeEnabled")
          ? "magsafe"
          : id === camera("leatherEnabled") || id === camera("liningEnabled")
            ? "materials"
            : id.startsWith("camera-system.")
              ? "camera-system"
              : (sections[definition?.category as keyof typeof sections] ?? "case-body")),
      level: basic.has(id)
        ? "basic"
        : (definition?.level ?? (id === "preview.wallHeight" ? "advanced" : "expert")),
      ...(definition ? { definition } : {}),
      unit:
        profile || shape === "asymmetric" ? null : (projection?.[3] ?? definition?.unit ?? null),
      original,
      rule: {
        dataType: profile ? "enum" : isScalar(type) ? type : "number",
        ...(definition?.range ? { range: definition.range } : {}),
        ...(allowedValues ? { allowedValues } : {}),
        ...(constraint ? { constraint } : {}),
      },
      ...(shape ? { shape } : {}),
      ...(shape === "manualOpening" ? { mode: shape } : width ? { mode: "manualWidth" } : {}),
      ...(requires ? { requires } : {}),
      ...(opponent ? { conflicts: opponent } : {}),
      referenceIds,
      support: limits[id] ? "supportedWithLimits" : "supported",
      limits: limits[id] ?? null,
    });
  }
  return fields;
}
