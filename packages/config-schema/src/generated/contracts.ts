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
  | FusionBridgeReport
  | FusionBuildPackage
  | FusionNativeBodyReport
  | GeometryCalculationRequest
  | GeometryLibraryManifest
  | GeometryPlanDiagnostics
  | GeometryPlan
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
 * via the `definition` "FusionPhysicalTarget".
 */
export type FusionPhysicalTarget = "TPU_Case" | "Camera_Frame";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "EngineMode".
 */
export type EngineMode = "reference" | "engineering";
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanExportTarget".
 */
export type PlanExportTarget =
  | ExportTarget
  | {
      format: "svg" | "dxf" | "json";
      targetRole: Identifier;
    };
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
 * via the `definition` "NonnegativeNumber".
 */
export type NonnegativeNumber = number;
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
  geometryPlanRef?: GeometryPlanRef;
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
 * via the `definition` "GeometryPlanRef".
 */
export interface GeometryPlanRef {
  schemaVersion: "1.0.0";
  engineVersion: Version;
  inputSha256: Sha256;
  resultSha256: Sha256;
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
 * via the `definition` "FusionBridgeReport".
 */
export interface FusionBridgeReport {
  type: "FusionBridgeReport";
  schemaVersion: "1.0.0";
  bridgeVersion: "1.0.0";
  manifestSha256: Sha256;
  geometryPlanRef: GeometryPlanRef;
  preflight: "pass";
  nativeBuild: "notRun";
  /**
   * @minItems 1
   * @maxItems 256
   */
  operations: [FusionPreflightOperation, ...FusionPreflightOperation[]];
  result: BuildResult;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionPreflightOperation".
 */
export interface FusionPreflightOperation {
  id: Identifier;
  kind: Identifier;
  componentRef: Identifier;
  plannedStatus: "planned" | "unresolved";
  implementation: "notImplemented";
  status: "unsupported" | "blocked" | "skipped";
  blockedBy: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionBuildPackage".
 */
export interface FusionBuildPackage {
  type: "FusionBuildPackage";
  schemaVersion: "1.0.0";
  manifest: FusionBuildManifest;
  files: {
    "build-request.json": string;
    "geometry-plan.json": string;
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionBuildManifest".
 */
export interface FusionBuildManifest {
  bridgeProtocol: "1.0.0";
  requestId: Identifier;
  calculationJobId: string;
  calculationRequestSha256: Sha256;
  draftRevision: number;
  geometryPlanRef: GeometryPlanRef;
  policy: "experimentalPreflight";
  acknowledgement: "experimental-preflight-v1";
  /**
   * @minItems 1
   * @maxItems 2
   */
  targetComponents: [FusionPhysicalTarget] | [FusionPhysicalTarget, FusionPhysicalTarget];
  files: {
    "build-request.json": FusionPackageFile;
    "geometry-plan.json": FusionPackageFile;
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionPackageFile".
 */
export interface FusionPackageFile {
  bytes: number;
  sha256: Sha256;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionNativeBodyReport".
 */
export interface FusionNativeBodyReport {
  type: "FusionNativeBodyReport";
  schemaVersion: "1.0.0";
  bridgeVersion: "1.1.0";
  executorVersion: "1.0.0";
  mode: "nativeBodyPrototype";
  preflight: FusionBridgeReport;
  nativeBuild: "bodyBuilt" | "bodyBuiltUnverified" | "failed";
  nativeBRep: "pass" | "fail" | "notRun" | "inconclusive";
  production: "blocked";
  component: "TPU_Case";
  stage: Identifier;
  runtime: {
    fusionVersion: string;
    pythonVersion: string;
  };
  /**
   * @minItems 1
   * @maxItems 256
   */
  operations: [FusionNativeOperation, ...FusionNativeOperation[]];
  /**
   * @minItems 1
   * @maxItems 64
   */
  measurements: [FusionNativeMeasurement, ...FusionNativeMeasurement[]];
  /**
   * @minItems 5
   * @maxItems 5
   */
  checks: [
    FusionNativeCheck,
    FusionNativeCheck,
    FusionNativeCheck,
    FusionNativeCheck,
    FusionNativeCheck,
  ];
  result: BuildResult;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionNativeOperation".
 */
export interface FusionNativeOperation {
  id: Identifier;
  status: "completed" | "failed" | "skipped" | "blocked";
  /**
   * @minItems 0
   * @maxItems 256
   */
  blockedBy: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionNativeMeasurement".
 */
export interface FusionNativeMeasurement {
  id: Identifier;
  unit: "mm" | "mm3";
  expected: number | null;
  actual: number | null;
  deviation: number | null;
  tolerance: number | null;
  toleranceSource: "native-body-prototype.dimension.v1" | null;
  status: "pass" | "fail" | "measured" | "notRun";
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "FusionNativeCheck".
 */
export interface FusionNativeCheck {
  id: Identifier;
  status: "pass" | "fail" | "notRun" | "inconclusive";
  detail: string;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "GeometryCalculationRequest".
 */
export interface GeometryCalculationRequest {
  type: "GeometryCalculationRequest";
  schemaVersion: "1.0.0";
  configuration: CaseConfiguration;
  calculationPolicy: CalculationPolicy;
  validationPolicy: VersionedRef;
  exportIntent: PlanExportTarget[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "CalculationPolicy".
 */
export interface CalculationPolicy {
  mode: EngineMode;
  trialInputs?: {
    [k: string]: JsonValue;
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "GeometryLibraryManifest".
 */
export interface GeometryLibraryManifest {
  type: "GeometryLibraryManifest";
  schemaVersion: "1.0.0";
  engineVersion: Version;
  phones: PlanPhoneLibraryEntry[];
  template: CaseTemplate;
  parameterCatalog: ParameterCatalog;
  cameraCatalog: ParameterCatalog;
  strategyRegistry: CameraStrategyRegistry;
  mathematicalSupport: {
    strategies: {
      [k: string]: string;
    };
    camera: {
      [k: string]: string;
    };
    bodyParameterIds: Identifier[];
  };
  engineeringTrialInputs: Identifier[];
  defaultRequest: GeometryCalculationRequest;
  referenceRequest: GeometryCalculationRequest;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanPhoneLibraryEntry".
 */
export interface PlanPhoneLibraryEntry {
  reference: VersionedRef;
  manufacturer: string;
  model: string;
  capabilities: {
    [k: string]: string;
  };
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
 * via the `definition` "GeometryPlanDiagnostics".
 */
export interface GeometryPlanDiagnostics {
  type: "GeometryPlanDiagnostics";
  schemaVersion: "1.0.0";
  engineVersion: Version;
  identity: PlanIdentity;
  readiness: PlanReadiness;
  diagnostics: PlanDiagnostic[];
  validation: {
    configuration: Sha256;
    records: PlanValidationRecord[];
    details: JsonObject;
    policyCoverage: PlanPolicyCoverage[];
  };
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanIdentity".
 */
export interface PlanIdentity {
  algorithm: "case-studio-binary64-v1";
  inputSha256: Sha256;
  resultSha256: Sha256;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanReadiness".
 */
export interface PlanReadiness {
  geometry: "pass" | "fail" | "inconclusive" | "blocked" | "notRun" | "eligible" | "pending";
  engineering: "pass" | "fail" | "inconclusive" | "blocked" | "notRun" | "eligible" | "pending";
  experimental: "pass" | "fail" | "inconclusive" | "blocked" | "notRun" | "eligible" | "pending";
  nativeCAD: "pass" | "fail" | "inconclusive" | "blocked" | "notRun" | "eligible" | "pending";
  physical: "pass" | "fail" | "inconclusive" | "blocked" | "notRun" | "eligible" | "pending";
  production: "pass" | "fail" | "inconclusive" | "blocked" | "notRun" | "eligible" | "pending";
  calculation: "complete" | "partial" | "failed";
  completeness: "complete" | "partial" | "unavailable";
  reasons: Identifier[];
  externalChecks: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanDiagnostic".
 */
export interface PlanDiagnostic {
  code: Identifier;
  category: Identifier;
  severity: Severity;
  messageKey: Identifier;
  arguments: JsonObject;
  parameterRefs: Identifier[];
  componentRefs: Identifier[];
  measured: FiniteNumber | null;
  limit: FiniteNumber | null;
  unit: Unit | null;
  reason: string;
  direction: Identifier | null;
  followup: string[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanValidationRecord".
 */
export interface PlanValidationRecord {
  result: ValidationResult;
  evidence: PlanEngineeringEvidence;
  domain:
    | "geometry"
    | "optical"
    | "mechanical"
    | "spatialThickness"
    | "keepout"
    | "magSafe"
    | "manufacturing"
    | "nativeCAD"
    | "physical"
    | "rf";
  componentRefs: Identifier[];
  geometryRefs: Identifier[];
  measurementRefs: Identifier[];
  parameterRefs: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanEngineeringEvidence".
 */
export interface PlanEngineeringEvidence {
  configuration: string;
  status: "pass" | "fail" | "inconclusive" | "notRun" | "notApplicable" | "warning" | "unsupported";
  method: string;
  confidence: string;
  numericalError: NonnegativeNumber | null;
  criticalXYZmm: [FiniteNumber, FiniteNumber, FiniteNumber] | null;
  sources: string[];
  relatedParameters: Identifier[];
  followup: string[];
  mandatory: boolean;
  criticalSurface?: JsonObject;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanPolicyCoverage".
 */
export interface PlanPolicyCoverage {
  checkId: Identifier;
  category: EngineeringCategory;
  findingRefs: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "GeometryPlan".
 */
export interface GeometryPlan {
  type: "GeometryPlan";
  schemaVersion: "1.0.0";
  engineVersion: Version;
  identity: PlanIdentity;
  input: {
    profileRef: VersionedRef;
    templateRef: VersionedRef;
    catalogRef: VersionedRef;
    calculationPolicy: CalculationPolicy;
    validationPolicy: VersionedRef;
    configurationSha256: Sha256;
  };
  resolvedConfiguration: {
    values: {
      [k: string]: PlanValue;
    };
    strategies: {
      [k: string]: string;
    };
    capabilities: {
      [k: string]: string;
    };
    synthetic: boolean;
    features: {
      [k: string]: boolean;
    };
    constraints: {
      [k: string]: FiniteNumber;
    };
  } | null;
  coordinateSystem: {
    frame: "phoneProfile";
    length: "mm";
    angle: "rad";
    rearGlassZ: 0;
    outwardDepthSign: -1;
    axes: {
      x: string;
      y: string;
      z: string;
    };
  };
  provenance: {
    sources: PlanProvenanceSource[];
    tolerance: {
      [k: string]: FiniteNumber;
    };
    archivedBinding: string | null;
    drawing: PlanDrawingEvidence;
    evidence: Evidence[];
  };
  components: PlanComponent[];
  geometry: {
    objects: PlanGeometryObject[];
    body: PlanBodyGeometry | null;
    magSafe: PlanMagSafeGeometry | null;
    camera: PlanCameraGeometry | null;
    materials: PlanMaterialLayer[];
  };
  operations: PlanOperation[];
  measurements: PlanMeasurement[];
  validation: {
    configuration: Sha256;
    records: PlanValidationRecord[];
    details: JsonObject;
    policyCoverage: PlanPolicyCoverage[];
  };
  diagnostics: PlanDiagnostic[];
  readiness: PlanReadiness;
  exportIntent: PlanExportIntent[];
  stages: PlanStage[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanValue".
 */
export interface PlanValue {
  source:
    | "manufacturer"
    | "catalogDefault"
    | "templateDefault"
    | "engineeringDefault"
    | "engineeringTrial"
    | "derived"
    | "internal"
    | "constraint"
    | "unsupported"
    | "archived"
    | "user";
  sourceRef: string;
  value?: JsonValue;
  support: string;
  readOnly: true;
  applicable: boolean | null;
  available: boolean | null;
  dependencies: Identifier[];
  affectedComponents: Identifier[];
  affectedStages: Identifier[];
  unit: Unit | null;
  limits: JsonObject | null;
  trialEditable: boolean;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanProvenanceSource".
 */
export interface PlanProvenanceSource {
  id: Identifier;
  kind: Identifier;
  sha256: Sha256;
  path?: RelativePath;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanDrawingEvidence".
 */
export interface PlanDrawingEvidence {
  status: "verified" | "unavailable" | "mismatch" | "notApplicable";
  sha256: Sha256 | null;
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
 * via the `definition` "PlanComponent".
 */
export interface PlanComponent {
  id: Identifier;
  kind:
    | "physicalPart"
    | "finishMaterial"
    | "purchasedComponent"
    | "referenceGeometry"
    | "constructionGeometry"
    | "cutPattern";
  purpose: Identifier;
  material: Identifier | null;
  enabled: boolean;
  geometryRefs: Identifier[];
  dependencies: Identifier[];
  measurementRefs: Identifier[];
  checkRefs: Identifier[];
  limitations: Identifier[];
  buildStatus: "planned" | "unresolved" | "disabled" | "referenceOnly";
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanGeometryObject".
 */
export interface PlanGeometryObject {
  id: Identifier;
  frame:
    "phoneXY" | "phoneXYZ" | "openingLongitudinalZ" | "openingRadialZ" | "factoryXZ" | "factoryYZ";
  quality: "analytic" | "parametric" | "approximation" | "stations" | "bound" | "sampled";
  origin: "profile" | "calculated" | "archived" | "mixed";
  errorMm: NonnegativeNumber | null;
  evidenceRefs: string[];
  shape:
    | PlanContour
    | PlanOffset
    | PlanPlane
    | PlanSection
    | PlanSpatial
    | PlanBounds
    | PlanGuide
    | PlanBend
    | PlanSweep;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanContour".
 */
export interface PlanContour {
  kind: "contour";
  /**
   * @minItems 1
   */
  segments: [PlanLine | PlanArc | PlanBezier, ...(PlanLine | PlanArc | PlanBezier)[]];
  closed: boolean;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanLine".
 */
export interface PlanLine {
  kind: "line";
  start: Point2 | Point3;
  end: Point2 | Point3;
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
 * via the `definition` "Point3".
 */
export interface Point3 {
  x: FiniteNumber;
  y: FiniteNumber;
  z: FiniteNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanArc".
 */
export interface PlanArc {
  kind: "arc";
  center: Point2;
  radiusMm: NonnegativeNumber;
  startRad: FiniteNumber;
  sweepRad: FiniteNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanBezier".
 */
export interface PlanBezier {
  kind: "cubicBezier";
  /**
   * @minItems 4
   * @maxItems 4
   */
  controlPoints: [Point2 | Point3, Point2 | Point3, Point2 | Point3, Point2 | Point3];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanOffset".
 */
export interface PlanOffset {
  kind: "normalOffset";
  baseRef: Identifier;
  distanceMm: FiniteNumber;
  minimumSpeedFactor: FiniteNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanPlane".
 */
export interface PlanPlane {
  kind: "plane";
  origin: Point3;
  normal: Point3;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanSection".
 */
export interface PlanSection {
  kind: "section";
  contourRef: Identifier;
  planeRef: Identifier;
  offsetMm: FiniteNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanSpatial".
 */
export interface PlanSpatial {
  kind: "stationProfile";
  closed: boolean;
  law: "undefined" | "periodicUniformCubic";
  /**
   * @minItems 2
   */
  stations: [
    {
      anchor: Point3;
      normal: Point3;
    },
    {
      anchor: Point3;
      normal: Point3;
    },
    ...{
      anchor: Point3;
      normal: Point3;
    }[],
  ];
  /**
   * @minItems 1
   */
  sections: [
    {
      sectionRef: Identifier;
      /**
       * @minItems 2
       */
      points: [Point3, Point3, ...Point3[]];
    },
    ...{
      sectionRef: Identifier;
      /**
       * @minItems 2
       */
      points: [Point3, Point3, ...Point3[]];
    }[],
  ];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanBounds".
 */
export interface PlanBounds {
  kind: "bounds";
  minimum: Point2 | Point3;
  maximum: Point2 | Point3;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanGuide".
 */
export interface PlanGuide {
  kind: "guide";
  /**
   * @minItems 1
   */
  segments: [PlanLine | PlanArc | PlanBezier, ...(PlanLine | PlanArc | PlanBezier)[]];
  closed: boolean;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanBend".
 */
export interface PlanBend {
  kind: "transitionProfile";
  side: "left" | "right" | "bottom";
  longitudinalRef: Identifier;
  upperToolRef: Identifier;
  innerRef: Identifier;
  /**
   * @minItems 1
   */
  transverse: [
    {
      stationMm: FiniteNumber;
      radialRadiusMm: FiniteNumber;
      verticalRadiusMm: FiniteNumber;
      curveRef: Identifier;
      toolRef: Identifier;
    },
    ...{
      stationMm: FiniteNumber;
      radialRadiusMm: FiniteNumber;
      verticalRadiusMm: FiniteNumber;
      curveRef: Identifier;
      toolRef: Identifier;
    }[],
  ];
  supportToolRef: Identifier | null;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanSweep".
 */
export interface PlanSweep {
  kind: "ruledSurface";
  apertureRef: Identifier;
  stationProfileRef: Identifier;
  rails: Identifier[];
  heightLaw: PlanHeightLaw;
  bevelLaw: PlanBevelLaw;
  groove: PlanGrooveLaw;
  normalLaw: "periodicUniformCubic" | "analyticOutwardNormal";
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanHeightLaw".
 */
export interface PlanHeightLaw {
  source: string;
  minimumDepthMm: FiniteNumber;
  maximumDepthMm: FiniteNumber;
  perimeterMm: FiniteNumber;
  spanBezierDepthMm: [FiniteNumber, FiniteNumber, FiniteNumber, FiniteNumber][];
  controlDepthMm: FiniteNumber[];
  flashStationsMm: FiniteNumber[];
  protectedStationsMm: {
    id: Identifier;
    stationMm: FiniteNumber;
  }[];
  lowHalfLengthMm: FiniteNumber;
  transitionLengthMm: FiniteNumber;
  spanLengthTablesMm: [FiniteNumber, FiniteNumber, ...FiniteNumber[]][];
  spanStartLengthsMm: FiniteNumber[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanBevelLaw".
 */
export interface PlanBevelLaw {
  mode: "disabled" | "width" | "angle";
  startDepthMm: FiniteNumber;
  slope: FiniteNumber;
  constantWidthMm: FiniteNumber;
  maximumWidthMm: FiniteNumber;
  outsideRimOffsetMm: FiniteNumber;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanGrooveLaw".
 */
export interface PlanGrooveLaw {
  innerBottomDepthMm: FiniteNumber;
  upperContactDepthMm: FiniteNumber;
  lowerContactDepthMm: FiniteNumber;
  rootOffsetMm: FiniteNumber;
  flangeOffsetMm: FiniteNumber;
  seatOffsetMm: FiniteNumber;
  outerShoulderDepthMm: FiniteNumber | null;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanBodyGeometry".
 */
export interface PlanBodyGeometry {
  phoneOutlineRef: Identifier;
  cavityRef: Identifier;
  outerRef: Identifier;
  screenOpeningRef: Identifier;
  boundsRef: Identifier;
  profileRefs: Identifier[];
  supportRefs: Identifier[];
  factorySectionRefs: Identifier[];
  openings: PlanFunctionalOpening[];
  cameraCutRefs: Identifier[];
  limits: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanFunctionalOpening".
 */
export interface PlanFunctionalOpening {
  id: Identifier;
  side: "left" | "right" | "bottom";
  transitionRef: Identifier;
  footprintRef: Identifier;
  supportFootprintRef: Identifier | null;
  lowMm: FiniteNumber;
  highMm: FiniteNumber;
  startMm: FiniteNumber;
  endMm: FiniteNumber;
  lipZMm: FiniteNumber;
  floorZMm: FiniteNumber;
  cutDepthMm: FiniteNumber;
  toolOutwardMm: FiniteNumber;
  access: {
    id: Identifier;
    role: Identifier;
    lowMm: FiniteNumber;
    highMm: FiniteNumber;
    bottomZMm: FiniteNumber;
    evidenceRef: string;
  }[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanMagSafeGeometry".
 */
export interface PlanMagSafeGeometry {
  ringRefs: Identifier[];
  alignmentRefs: Identifier[];
  center: Point2;
  alignmentCenter: Point2;
  facePlaneRef: Identifier;
  floorPlaneRef: Identifier;
  centerStatus: string;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanCameraGeometry".
 */
export interface PlanCameraGeometry {
  requested: string;
  strategy: "asymmetric" | "roundedRectangle";
  reason: Identifier;
  apertureRef: Identifier;
  sectionRefs: Identifier[];
  stationProfileRef: Identifier;
  frameSurfaceRef: Identifier | null;
  frameOuterRef: Identifier | null;
  frameRailRoles: Identifier[];
  leatherOpeningRef: Identifier | null;
  outerAdhesiveOpeningRef: Identifier | null;
  liningOpeningRef: Identifier | null;
  localLiningTrim: boolean | null;
  archivedConfiguration: string | null;
  limits: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanMaterialLayer".
 */
export interface PlanMaterialLayer {
  componentRef: Identifier;
  kind: Identifier;
  enabled: boolean;
  thicknessMm: NonnegativeNumber | null;
  innerZMm: FiniteNumber | null;
  outerZMm: FiniteNumber | null;
  applicability: Identifier;
  geometryRefs: Identifier[];
  affectsComponents: Identifier[];
  sourceRef: string;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanOperation".
 */
export interface PlanOperation {
  id: Identifier;
  kind:
    | "createComponent"
    | "createPlane"
    | "sketchContour"
    | "createGuide"
    | "extrude"
    | "loft"
    | "cut"
    | "formFunctionalOpening"
    | "formMagneticPocket"
    | "formCameraFrame"
    | "formRetentionGroove"
    | "formFinishOpening";
  componentRef: Identifier;
  geometryRefs: Identifier[];
  dependsOn: Identifier[];
  resultKind:
    "component" | "plane" | "sketch" | "guide" | "tool" | "bodyFeature" | "surface" | "outline";
  status: "planned" | "unresolved";
  preconditions: Identifier[];
  nativeChecks: Identifier[];
  limitations: Identifier[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanMeasurement".
 */
export interface PlanMeasurement {
  id: Identifier;
  value: FiniteNumber;
  unit: Unit;
  componentRef: Identifier;
  method: Identifier;
  source: "calculated" | "archived" | "manufacturer" | "engineering";
  confidence: Confidence;
  error: NonnegativeNumber | null;
  geometryRefs: Identifier[];
  evidenceRefs: string[];
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanExportIntent".
 */
export interface PlanExportIntent {
  target: PlanExportTarget;
  state: "availableAsJson" | "planned" | "blocked";
  reason: Identifier;
}
/**
 * This interface was referenced by `ContractTypeIndex`'s JSON-Schema
 * via the `definition` "PlanStage".
 */
export interface PlanStage {
  id: Identifier;
  status: "complete" | "failed" | "skipped" | "disabled";
  dependsOn: Identifier[];
  diagnosticCodes: Identifier[];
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
