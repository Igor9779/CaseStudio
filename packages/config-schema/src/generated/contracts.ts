// Generated from the canonical Draft 2020-12 schemas. Do not edit.

/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ContractDocument".
 */
export type ContractDocument =
  | BuildRequest
  | BuildResult
  | CameraStrategyRegistry
  | CaseConfiguration
  | CaseTemplate
  | CaseValidationPolicy
  | ExportArtifact
  | ParameterCatalog
  | ParameterDefinition
  | PhoneProfile
  | PlannedFeatureCatalog
  | ProjectVersion
  | ValidationResult;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Identifier".
 */
export type Identifier = string;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Timestamp".
 */
export type Timestamp = string;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Version".
 */
export type Version = string;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Mode".
 */
export type Mode = "prototype" | "experimental" | "production";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Sha256".
 */
export type Sha256 = string;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "JsonValue".
 */
export type JsonValue = Scalar | JsonObject | JsonArray;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Scalar".
 */
export type Scalar = FiniteNumber | boolean | string | null;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FiniteNumber".
 */
export type FiniteNumber = number;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "JsonArray".
 */
export type JsonArray = JsonValue[];
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "RelativePath".
 */
export type RelativePath = string;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ResultStatus".
 */
export type ResultStatus = "pass" | "fail" | "notRun" | "notApplicable";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Stage".
 */
export type Stage = "schema" | "mathematics" | "nativeBRep" | "physicalFit" | "export";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "EngineeringCategory".
 */
export type EngineeringCategory =
  | "schema"
  | "parameterDependencies"
  | "geometry"
  | "nativeBRep"
  | "manufacturing"
  | "opticalClearance"
  | "keepoutCompliance"
  | "physicalFit"
  | "export";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Severity".
 */
export type Severity = "info" | "warning" | "error";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Unit".
 */
export type Unit = "mm" | "deg" | "mm2" | "mm3" | "count" | "unitless";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "NonEmptyString".
 */
export type NonEmptyString = string;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CadFormat".
 */
export type CadFormat = "f3d" | "step" | "stl" | "3mf";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Count".
 */
export type Count = number;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ImplementationStatus".
 */
export type ImplementationStatus = "implemented" | "partial" | "planned" | "unsupported";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Category".
 */
export type Category = OverrideGroup | ("phoneProfile" | "validation");
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "OverrideGroup".
 */
export type OverrideGroup =
  | "fitAndClearances"
  | "caseBody"
  | "screenProtection"
  | "buttons"
  | "functionalCutouts"
  | "cameraOpenings"
  | "cameraFrame"
  | "magSafe"
  | "leather"
  | "innerLining"
  | "manufacturing"
  | "additionalFeatures"
  | "export";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "EditLevel".
 */
export type EditLevel = "basic" | "advanced" | "expert";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ChangeImpact".
 */
export type ChangeImpact = "displayOnly" | "recompute" | "fullBuild" | "recompileStrategy";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Confidence".
 */
export type Confidence =
  | "manufacturerNominal"
  | "derivedFromManufacturer"
  | "tracedApproximation"
  | "engineeringBound"
  | "provisional"
  | "measuredPrototype"
  | "unknown"
  | "notApplicable";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "VerificationStatus".
 */
export type VerificationStatus = "unverified" | "verified" | "failed" | "notApplicable";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PositiveNumber".
 */
export type PositiveNumber = number;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Condition".
 */
export type Condition =
  | {
      op: "all" | "any";
      /**
       * @minItems 1
       */
      conditions: [Condition, ...Condition[]];
    }
  | {
      op: "not";
      condition: Condition;
    }
  | {
      op: "exists";
      parameterId: Identifier;
    }
  | {
      op: "eq" | "ne";
      parameterId: Identifier;
      value: Scalar;
    }
  | {
      op: "gt" | "gte" | "lt" | "lte";
      parameterId: Identifier;
      value: FiniteNumber;
    }
  | {
      op: "in";
      parameterId: Identifier;
      /**
       * @minItems 1
       */
      values: [Scalar, ...Scalar[]];
    };
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CurveSegment".
 */
export type CurveSegment =
  | {
      kind: "line";
      start: Point2;
      end: Point2;
    }
  | {
      kind: "arc";
      start: Point2;
      mid: Point2;
      end: Point2;
    }
  | {
      kind: "cubicBezier";
      /**
       * @minItems 4
       * @maxItems 4
       */
      controlPoints: [Point2, Point2, Point2, Point2];
    }
  | {
      kind: "bSpline";
      degree: number;
      /**
       * @minItems 2
       */
      controlPoints: [Point2, Point2, ...Point2[]];
      /**
       * @minItems 2
       */
      knots: [FiniteNumber, FiniteNumber, ...FiniteNumber[]];
      closed?: boolean;
    };
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "NonnegativeNumber".
 */
export type NonnegativeNumber = number;
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "SafeInteger".
 */
export type SafeInteger = number;

export interface ContractTypeIndex {
  document: ContractDocument;
  issue: Issue;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "BuildRequest".
 */
export interface BuildRequest {
  type: "BuildRequest";
  schemaVersion: "1.0.0";
  requestId: Identifier;
  projectVersionId: Identifier;
  createdAt: Timestamp;
  engineVersion: Version;
  mode: Mode;
  configuration: CaseConfiguration;
  inputSha256: Sha256;
  configurationSha256: Sha256;
  workspaceId: Identifier;
  /**
   * @minItems 1
   */
  requestedStages: [Stage, ...Stage[]];
  requestedChecks: Identifier[];
  exportTargets: ExportTarget[];
  experimentalExceptions: ExperimentalException[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CaseConfiguration".
 */
export interface CaseConfiguration {
  type: "CaseConfiguration";
  schemaVersion: "1.0.0";
  profileRef: VersionedRef;
  templateRef: VersionedRef;
  catalogRef: VersionedRef;
  overrides: {
    fitAndClearances?: {
      [k: string]: JsonValue;
    };
    caseBody?: {
      [k: string]: JsonValue;
    };
    screenProtection?: {
      [k: string]: JsonValue;
    };
    buttons?: {
      [k: string]: JsonValue;
    };
    functionalCutouts?: {
      [k: string]: JsonValue;
    };
    cameraOpenings?: {
      [k: string]: JsonValue;
    };
    cameraFrame?: {
      [k: string]: JsonValue;
    };
    magSafe?: {
      [k: string]: JsonValue;
    };
    leather?: {
      [k: string]: JsonValue;
    };
    innerLining?: {
      [k: string]: JsonValue;
    };
    manufacturing?: {
      [k: string]: JsonValue;
    };
    additionalFeatures?: {
      [k: string]: JsonValue;
    };
    export?: {
      [k: string]: JsonValue;
    };
  };
  displayUnits?: {
    length: "mm" | "in";
    angle: "deg" | "rad";
  };
  reference?: {
    id: Identifier;
    revision: Version;
    mode: Mode;
    requestedCameraStrategy:
      "auto" | "asymmetric" | "roundedRectangle" | "capsule" | "customContour";
    resolvedCameraStrategy: "asymmetric" | "roundedRectangle" | "capsule" | "customContour";
    legacyModelId: Identifier;
    geometryProfile: PinnedFile;
    engineeringAudit: PinnedFile;
    features: Identifier[];
    verification: {
      schema: ResultStatus;
      mathematics: ResultStatus;
      nativeBRep: ResultStatus;
      physicalFit: ResultStatus;
    };
    checks: ValidationResult[];
    geometryProfileFormat: "v64PeriodicCubicSweep3D";
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "VersionedRef".
 */
export interface VersionedRef {
  id: Identifier;
  revision: Version;
  sha256: Sha256;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "JsonObject".
 */
export interface JsonObject {
  [k: string]: JsonValue;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PinnedFile".
 */
export interface PinnedFile {
  path: RelativePath;
  sha256: Sha256;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ValidationResult".
 */
export interface ValidationResult {
  type: "ValidationResult";
  schemaVersion: "1.0.0";
  checkId: Identifier;
  stage: Stage;
  category: EngineeringCategory;
  status: ResultStatus;
  severity: Severity;
  policyOutcome: "accepted" | "blocked" | "allowedExperimental" | "notEvaluated";
  partRoles: Identifier[];
  evidenceRefs: Identifier[];
  measured?: FiniteNumber;
  threshold?: FiniteNumber;
  unit?: Unit;
  diagnostic?: BuildDiagnostic;
  exception?: ExperimentalException;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "BuildDiagnostic".
 */
export interface BuildDiagnostic {
  code: Identifier;
  message: NonEmptyString;
  stage: Stage;
  retryable: boolean;
  fieldPaths?: string[];
  evidenceRefs?: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ExperimentalException".
 */
export interface ExperimentalException {
  id: Identifier;
  checkId: Identifier;
  reason: NonEmptyString;
  /**
   * @minItems 1
   */
  evidenceRefs: [Identifier, ...Identifier[]];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ExportTarget".
 */
export interface ExportTarget {
  format: CadFormat;
  targetRole: Identifier;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "BuildResult".
 */
export interface BuildResult {
  type: "BuildResult";
  schemaVersion: "1.0.0";
  requestId: Identifier;
  projectVersionId: Identifier;
  engineVersion: Version;
  inputSha256: Sha256;
  mode: Mode;
  status: "success" | "partial" | "failed" | "cancelled" | "interrupted";
  startedAt: Timestamp;
  finishedAt: Timestamp;
  /**
   * @minItems 1
   */
  stages: [
    {
      stage: Stage;
      status: ResultStatus;
      at?: Timestamp;
    },
    ...{
      stage: Stage;
      status: ResultStatus;
      at?: Timestamp;
    }[],
  ];
  verification: {
    schema: ResultStatus;
    mathematics: ResultStatus;
    nativeBRep: ResultStatus;
    physicalFit: ResultStatus;
  };
  resolvedParameters: {
    id: Identifier;
    value: JsonValue;
    unit: Unit;
    origin:
      "user" | "factory" | "preset" | "derived" | "manufacturing" | "engineering" | "internal";
    derivedFrom: Identifier[];
  }[];
  components: {
    role: Identifier;
    label: NonEmptyString;
    bodyCount: Count;
  }[];
  checks: ValidationResult[];
  exports: ExportArtifact[];
  errors: BuildDiagnostic[];
  warnings: BuildDiagnostic[];
  docRef?: NonEmptyString;
  sweepOutcome?: "pass" | "fail" | "notRun" | "notApplicable";
  restoration?: "restored" | "failed" | "notRun" | "notApplicable";
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ExportArtifact".
 */
export interface ExportArtifact {
  type: "ExportArtifact";
  schemaVersion: "1.0.0";
  format: CadFormat;
  targetRole: Identifier;
  status: "completed" | "failed" | "skipped";
  unit: "mm";
  relativePath?: RelativePath;
  byteSize?: number;
  sha256?: Sha256;
  error?: BuildDiagnostic;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CameraStrategyRegistry".
 */
export interface CameraStrategyRegistry {
  type: "CameraStrategyRegistry";
  schemaVersion: "1.0.0";
  id: Identifier;
  revision: Version;
  /**
   * @minItems 1
   */
  strategies: [
    {
      id: "auto" | "asymmetric" | "roundedRectangle" | "capsule" | "customContour";
      title: LocalizedText;
      implementation: ImplementationStatus;
      requiredCapabilities: Identifier[];
      controls: Identifier[];
      geometryInputs: Identifier[];
      references: {
        profileRef: VersionedRef;
        geometryProfile: PinnedFile;
        mode: "experimental";
      }[];
    },
    ...{
      id: "auto" | "asymmetric" | "roundedRectangle" | "capsule" | "customContour";
      title: LocalizedText;
      implementation: ImplementationStatus;
      requiredCapabilities: Identifier[];
      controls: Identifier[];
      geometryInputs: Identifier[];
      references: {
        profileRef: VersionedRef;
        geometryProfile: PinnedFile;
        mode: "experimental";
      }[];
    }[],
  ];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "LocalizedText".
 */
export interface LocalizedText {
  [k: string]: NonEmptyString;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CaseTemplate".
 */
export interface CaseTemplate {
  type: "CaseTemplate";
  schemaVersion: "1.0.0";
  id: Identifier;
  revision: Version;
  title: LocalizedText1;
  requiredCapabilities: Identifier[];
  strategies: {
    [k: string]: Identifier;
  };
  /**
   * @minItems 1
   */
  partRoles: [Identifier, ...Identifier[]];
  catalogRef: VersionedRef;
  validationPolicyRef: VersionedRef;
  /**
   * @minItems 1
   */
  supportedModes: [Mode, ...Mode[]];
  exportTargets: ExportTarget[];
  cameraStrategyRegistryRef?: VersionedRef;
  cameraParameterCatalogRef?: VersionedRef;
}
export interface LocalizedText1 {
  [k: string]: NonEmptyString;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CaseValidationPolicy".
 */
export interface CaseValidationPolicy {
  type: "CaseValidationPolicy";
  schemaVersion: "1.0.0";
  id: Identifier;
  revision: Version;
  /**
   * @minItems 1
   */
  requiredChecks: [
    {
      id: Identifier;
      category: EngineeringCategory;
      legacyGate?: Identifier;
    },
    ...{
      id: Identifier;
      category: EngineeringCategory;
      legacyGate?: Identifier;
    }[],
  ];
  experimentalExceptions: {
    id: Identifier;
    checkId: Identifier;
    referenceConfigurationId: Identifier;
    mode: "experimental";
    evidence: PinnedFile;
  }[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ParameterCatalog".
 */
export interface ParameterCatalog {
  type: "ParameterCatalog";
  schemaVersion: "1.0.0";
  id: Identifier;
  revision: Version;
  /**
   * @minItems 1
   */
  definitions: [ParameterDefinition, ...ParameterDefinition[]];
  origin?: {
    file: RelativePath;
    sha256: Sha256;
    revision: NonEmptyString;
  };
  synthetic?: boolean;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ParameterDefinition".
 */
export interface ParameterDefinition {
  type: "ParameterDefinition";
  schemaVersion: "1.0.0";
  id: Identifier;
  title: LocalizedText2;
  description: LocalizedText3;
  category: Category;
  classification:
    | "userEditable"
    | "phoneProfile"
    | "derived"
    | "manufacturing"
    | "engineeringConstraint"
    | "internal";
  dataType: "number" | "integer" | "boolean" | "enum" | "string" | "object" | "array";
  unit: Unit;
  editPolicy: "readOnly" | "presetOnly" | "editable";
  level: EditLevel;
  changeImpact: ChangeImpact;
  dependsOn: Identifier[];
  source: {
    kind:
      | "phoneProfile"
      | "caseDesign"
      | "calculation"
      | "insertOrMaterial"
      | "rule"
      | "runtime"
      | "synthetic";
    confidence: Confidence;
    location?: SourceLocation;
    dataLocation?: {
      file: RelativePath;
      jsonPointer: string;
    };
    legacyId?: Identifier;
    legacyExpression?: NonEmptyString;
  };
  implementation: ImplementationStatus;
  verification: {
    offline: VerificationStatus;
    native: VerificationStatus;
    physical: VerificationStatus;
    scope: "none" | "nominalValue" | "implementedCheck" | "physicalSample";
    evidence?: SourceLocation[];
  };
  checkRefs: Identifier[];
  subcategory?: Identifier;
  defaultValue?: JsonValue;
  /**
   * @minItems 1
   */
  allowedValues?: [JsonValue, ...JsonValue[]];
  range?: {
    evidenceRef: Identifier;
    minimum?: FiniteNumber;
    maximum?: FiniteNumber;
  };
  step?: PositiveNumber;
  control?:
    "numberInput" | "select" | "toggle" | "textInput" | "objectEditor" | "arrayEditor" | "readOnly";
  visibleWhen?: Condition;
  availableWhen?: Condition;
  requires?: Condition;
  /**
   * @minItems 1
   */
  changeNotes?: [NonEmptyString, ...NonEmptyString[]];
}
export interface LocalizedText2 {
  [k: string]: NonEmptyString;
}
export interface LocalizedText3 {
  [k: string]: NonEmptyString;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "SourceLocation".
 */
export interface SourceLocation {
  file: RelativePath;
  line: number;
  symbol?: NonEmptyString;
  jsonPointer?: string;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PhoneProfile".
 */
export interface PhoneProfile {
  type: "PhoneProfile";
  schemaVersion: "1.0.0";
  identity: {
    id: Identifier;
    manufacturer: NonEmptyString;
    modelName: NonEmptyString;
    displayName?: LocalizedText;
    formFactor?: Identifier;
  };
  profileRevision: Version;
  coordinateFrame: {
    originRef: "rearGlassAtPlanTopLeft";
    x: "rearViewRight";
    y: "rearViewDown";
    z: "towardFrontGlass";
    depthFromRearGlass: "negativeZ";
    lengthUnit: "mm";
    angleUnit: "deg";
    sourceTransforms?: {
      sourceId: Identifier;
      view: Identifier;
      operation: "identity" | "mirrorXAboutWidth" | "depthFromFrontGlass" | "depthFromRearGlass";
    }[];
  };
  /**
   * @minItems 1
   */
  sources: [Source, ...Source[]];
  /**
   * @minItems 1
   */
  evidence: [Evidence, ...Evidence[]];
  body: {
    dimensions: {
      width: PositiveNumber;
      height: PositiveNumber;
      thickness: PositiveNumber;
      evidenceRef: Identifier;
    };
    outline?: Contour;
    cornerProfiles?: {
      id: Identifier;
      /**
       * @minItems 1
       */
      segments: [CurveSegment, ...CurveSegment[]];
      evidenceRef: Identifier;
      continuity?: "G0" | "G1" | "G2" | "C0" | "C1" | "C2";
      maximumSampledDeviation?: NonnegativeNumber;
    }[];
    sections?: Section[];
  };
  capabilities: {
    [k: string]: "present" | "absent" | "unknown";
  };
  screen?: Screen;
  buttons?: Button[];
  ports?: Port[];
  speakers?: AcousticFeature[];
  microphones?: AcousticFeature[];
  cameraPlatforms?: CameraPlatform[];
  opticalEnvelopes?: OpticalEnvelope[];
  magSafe?: MagSafe;
  keepouts?: Keepout[];
  acousticGroups?: {
    id: Identifier;
    face: "top" | "bottom" | "left" | "right" | "front" | "rear";
    diameter: PositiveNumber;
    projectedXInterval: {
      start: FiniteNumber;
      end: FiniteNumber;
    };
    evidenceRef: Identifier;
  }[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Source".
 */
export interface Source {
  id: Identifier;
  kind: "manufacturerDrawing" | "measurement" | "engineeringReport";
  revision: NonEmptyString;
  sha256: Sha256;
  url?: string;
  file?: RelativePath;
  locator?: NonEmptyString;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Evidence".
 */
export interface Evidence {
  id: Identifier;
  confidence: Confidence;
  sourceId?: Identifier;
  locator?: NonEmptyString;
  notes?: NonEmptyString;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Contour".
 */
export interface Contour {
  closed: true;
  winding: "clockwise" | "counterclockwise";
  /**
   * @minItems 1
   */
  segments: [CurveSegment, ...CurveSegment[]];
  evidenceRef: Identifier;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Point2".
 */
export interface Point2 {
  x: FiniteNumber;
  y: FiniteNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Section".
 */
export interface Section {
  id: Identifier;
  plane: "xy" | "xz" | "yz";
  offset: FiniteNumber;
  /**
   * @minItems 1
   */
  segments: [CurveSegment, ...CurveSegment[]];
  evidenceRef: Identifier;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Screen".
 */
export interface Screen {
  evidenceRef: Identifier;
  coverGlass?: Contour;
  activeArea?: Contour;
  surfaceZ?: FiniteNumber;
  keepoutIds?: Identifier[];
  coverGlassSize?: {
    width: PositiveNumber;
    height: PositiveNumber;
  };
  activeAreaSize?: {
    width: PositiveNumber;
    height: PositiveNumber;
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Button".
 */
export interface Button {
  id: Identifier;
  role: Identifier;
  side: "left" | "right" | "top" | "bottom" | "front" | "rear";
  center: Point3;
  length: PositiveNumber;
  width: PositiveNumber;
  protrusion: FiniteNumber;
  evidenceRef: Identifier;
  contour?: Contour;
  keepoutIds?: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Point3".
 */
export interface Point3 {
  x: FiniteNumber;
  y: FiniteNumber;
  z: FiniteNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Port".
 */
export interface Port {
  id: Identifier;
  connector: Identifier;
  face: "left" | "right" | "top" | "bottom" | "front" | "rear";
  center: Point3;
  evidenceRef: Identifier;
  contour?: Contour;
  keepoutIds?: Identifier[];
  openingSize?: {
    width: PositiveNumber;
    height: PositiveNumber;
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "AcousticFeature".
 */
export interface AcousticFeature {
  id: Identifier;
  role: "speaker" | "microphone" | "receiver";
  face: "left" | "right" | "top" | "bottom" | "front" | "rear";
  evidenceRef: Identifier;
  center?: Point3;
  diameter?: PositiveNumber;
  groupOutline?: Contour;
  keepoutIds?: Identifier[];
  length?: PositiveNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CameraPlatform".
 */
export interface CameraPlatform {
  id: Identifier;
  evidenceRef: Identifier;
  outline?: Contour;
  sections?: Section[];
  height?: NonnegativeNumber;
  lenses?: Lens[];
  flashes?: Flash[];
  microphones?: AcousticFeature[];
  outerTransitionBounds?: {
    minX: FiniteNumber;
    maxX: FiniteNumber;
    minY: FiniteNumber;
    maxY: FiniteNumber;
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Lens".
 */
export interface Lens {
  id: Identifier;
  center: Point3;
  evidenceRef: Identifier;
  diameter?: PositiveNumber;
  contour?: Contour;
  opticalEnvelopeIds?: Identifier[];
  glassProtrusion?: NonnegativeNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Flash".
 */
export interface Flash {
  id: Identifier;
  center: Point3;
  evidenceRef: Identifier;
  diameter?: PositiveNumber;
  contour?: Contour;
  opticalEnvelopeIds?: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "OpticalEnvelope".
 */
export interface OpticalEnvelope {
  id: Identifier;
  featureId: Identifier;
  datum: "frontGlass" | "rearGlass" | "featureLocal";
  evidenceRef: Identifier;
  /**
   * @minItems 1
   */
  meridians: [
    {
      azimuth: FiniteNumber;
      baseOffset: FiniteNumber;
      baseRadius: NonnegativeNumber;
      /**
       * @minItems 1
       */
      stages: [
        {
          startDepth: NonnegativeNumber;
          fullAngle: number;
        },
        ...{
          startDepth: NonnegativeNumber;
          fullAngle: number;
        }[],
      ];
      maximumDepth?: PositiveNumber;
    },
    ...{
      azimuth: FiniteNumber;
      baseOffset: FiniteNumber;
      baseRadius: NonnegativeNumber;
      /**
       * @minItems 1
       */
      stages: [
        {
          startDepth: NonnegativeNumber;
          fullAngle: number;
        },
        ...{
          startDepth: NonnegativeNumber;
          fullAngle: number;
        }[],
      ];
      maximumDepth?: PositiveNumber;
    }[],
  ];
  interpolation?: "documented" | "conservativeCircularBound" | "unknown";
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "MagSafe".
 */
export interface MagSafe {
  availability: "present" | "absent" | "unknown";
  evidenceRef: Identifier;
  coilCenter?: Point2;
  orientation?: FiniteNumber;
  keepoutIds?: Identifier[];
  productCenter?: Point2;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Keepout".
 */
export interface Keepout {
  id: Identifier;
  kind: "mechanical" | "optical" | "acoustic" | "rf" | "magnetic";
  evidenceRef: Identifier;
  projectedOutline?: Contour;
  sections?: Section[];
  opticalEnvelopeId?: Identifier;
  materialRules?: Identifier[];
  datum?: "frontGlass" | "rearGlass" | "featureLocal";
  limitDepth?: NonnegativeNumber;
  fullSectionAngle?: number;
  footprint?: {
    center: Point2;
    width: PositiveNumber;
    height: PositiveNumber;
    cornerRadius?: NonnegativeNumber;
  };
  normalExtent?: PositiveNumber;
  applicability?: Identifier;
  footprintPlane?: "xy" | "xz" | "yz";
  flareAngleFromSurface?: number;
  /**
   * @minItems 1
   */
  normalSections?: [
    {
      distance: PositiveNumber;
      width: PositiveNumber;
      height: PositiveNumber;
    },
    ...{
      distance: PositiveNumber;
      width: PositiveNumber;
      height: PositiveNumber;
    }[],
  ];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlannedFeatureCatalog".
 */
export interface PlannedFeatureCatalog {
  type: "PlannedFeatureCatalog";
  schemaVersion: "1.0.0";
  id: Identifier;
  revision: Version;
  /**
   * @minItems 1
   */
  features: [
    {
      id: Identifier;
      title: LocalizedText4;
      description: LocalizedText5;
      category: Category;
      implementation: "planned" | "unsupported";
      prerequisites: Identifier[];
    },
    ...{
      id: Identifier;
      title: LocalizedText4;
      description: LocalizedText5;
      category: Category;
      implementation: "planned" | "unsupported";
      prerequisites: Identifier[];
    }[],
  ];
}
export interface LocalizedText4 {
  [k: string]: NonEmptyString;
}
export interface LocalizedText5 {
  [k: string]: NonEmptyString;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "ProjectVersion".
 */
export interface ProjectVersion {
  type: "ProjectVersion";
  schemaVersion: "1.0.0";
  projectVersionId: Identifier;
  projectId: Identifier;
  createdAt: Timestamp;
  configurationSha256: Sha256;
  configuration: CaseConfiguration;
  parentId?: Identifier;
  label?: NonEmptyString;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "Issue".
 */
export interface Issue {
  code: NonEmptyString;
  path: string;
  message: NonEmptyString;
  relatedIds?: Identifier[];
}
