import type {
  CaseConfiguration,
  CaseTemplate,
  GeometryCalculationRequest,
  GeometryPlan,
  ParameterCatalog,
  PhoneProfile,
} from "@case-studio/config-schema";

export interface ReferenceLibrary {
  profile: PhoneProfile;
  template: CaseTemplate;
  catalog: ParameterCatalog;
  cameraCatalog: ParameterCatalog;
  configuration: CaseConfiguration;
  request: GeometryCalculationRequest;
}

export type CalculationIssue = {
  code: "unsupported" | "invalidRequest" | "fixtureUnavailable" | "serviceUnavailable";
  messageKey: string;
  detail: string;
};

export type CalculationResponse =
  { ok: true; plan: GeometryPlan } | { ok: false; issue: CalculationIssue };

export interface CalculationService {
  readonly kind: "reference-fixture" | "local-service";
  loadReferenceLibrary(): Promise<ReferenceLibrary>;
  requestGeometryPlan(request: GeometryCalculationRequest): Promise<CalculationResponse>;
}
