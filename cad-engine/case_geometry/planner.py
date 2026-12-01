"""Pure Phase 2C.2 entry point with typed results and engineering trials."""

from dataclasses import dataclass

from geometry_core import BoundingBox2D, DEFAULT_TOLERANCE, GeometryDiagnostic, GeometryError, TolerancePolicy

from .body import BodyPlan, build_body, read_outline
from .functional import OpeningPlan, box_gap, plan_openings
from .magsafe import MagSafePlan, plan_magsafe
from .parameters import CaseParameters, EngineeringConstraints, with_trial
from .stack import StackPlan, plan_stack


@dataclass(frozen=True, slots=True)
class RearProtection:
    footprints: tuple[BoundingBox2D, ...]
    evidence: str

    def __post_init__(self):
        if not self.footprints or any(not isinstance(box,BoundingBox2D) for box in self.footprints):
            raise GeometryError("case.cameraGuard", "Frozen camera protection requires certified planar bounds.")


@dataclass(frozen=True, slots=True)
class CasePlan:
    body: BodyPlan
    openings: tuple[OpeningPlan, ...]
    magnets: MagSafePlan | None
    materials: StackPlan
    inputs: CaseParameters
    factory_sources: tuple[str, ...]
    factory_authority: tuple[tuple[str,str,str | None], ...]
    input_evidence: tuple[str, ...]
    deferred_features: tuple[str, ...]
    application: tuple[str, ...]
    archived_keepout2: str | None
    camera_guard: RearProtection | None
    case_reference_id: str | None
    native_verification: str = "notRun"
    physical_verification: str = "notRun"


@dataclass(frozen=True, slots=True)
class PartialCase:
    body: BodyPlan | None
    openings: tuple[OpeningPlan, ...] | None
    materials: StackPlan | None


@dataclass(frozen=True, slots=True)
class CaseCalculation:
    plan: CasePlan | None
    errors: tuple[GeometryDiagnostic, ...] = ()
    warnings: tuple[GeometryDiagnostic, ...] = ()
    partial: PartialCase | None = None

    @property
    def ok(self) -> bool:
        return self.plan is not None and not self.errors


def calculate_case(
    phone_profile, case_template, configuration, nominal: CaseParameters,
    constraints: EngineeringConstraints, tolerance: TolerancePolicy = DEFAULT_TOLERANCE,
    *, trial_changes=None, rear_protection: RearProtection | None = None, frame_enabled: bool | None = None,
) -> CaseCalculation:
    """Build an offline body plan from validated versioned inputs.

    Configuration drives features and identity at the contract boundary.
    Engineering trials are an internal channel, preserving public read-only policy.
    """
    warnings = []
    body = openings = stack = None
    try:
        identity, revision = phone_profile["identity"]["id"],phone_profile["profileRevision"]
        t_id, t_revision = case_template["id"],case_template["revision"]
        pr, tr = configuration["profileRef"],configuration["templateRef"]
        if any(doc.get("schemaVersion") != "1.0.0" for doc in (phone_profile,case_template,configuration)):
            raise GeometryError("configuration.version", "Expected Phase 2A/2B schema version 1.0.0.")
        if (identity,revision,t_id,t_revision) != (pr["id"],pr["revision"],tr["id"],tr["revision"]):
            raise GeometryError("configuration.identity", "The configuration references different revisions.")
        if configuration.get("overrides"):
            raise GeometryError("configuration.readOnly", "Published overrides remain locked. Use an engineering trial.")
        p = with_trial(nominal,{} if trial_changes is None else trial_changes)
        reference = configuration.get("reference",{})
        framed = "camera-frame" in reference.get("features", ())
        if framed and rear_protection is None:
            raise GeometryError("case.cameraGuard", "The retained camera frame requires its frozen guard.")
        if framed and not any(item["checkId"] == "keepout.dielectricThickness" and item["status"] == "fail"
                              for item in reference.get("checks", ())):
            raise GeometryError("case.keepout", "The archived V6.4 Keepout 2 failure must remain explicit.")
        if framed:
            warnings.append(GeometryDiagnostic("case.keepout2",
                "V6.4 Keepout 2 failed. Its existing experimental exception belongs to the pinned snapshot."))
        if trial_changes:
            warnings.append(GeometryDiagnostic("case.trial",
                "Engineering trial only. Archived assembly and optical checks do not certify the edited inputs."))
        warnings.extend((
            GeometryDiagnostic("case.nativeRequired","Native fillets, Loft topology and BRep remain unverified."),
            GeometryDiagnostic("case.physicalRequired","Phone fit, material behavior and assembly need physical trials."),
        ))

        factory = read_outline(phone_profile,tolerance)
        body = build_body(factory,p.body,constraints)
        candidates = plan_openings(phone_profile,body,p.body,p.access,constraints)
        protection = rear_protection.footprints if rear_protection else ()
        if any(box_gap(opening.bend_footprint,box) < constraints.minimum_web-constraints.legacy_coordinate_mm
               for opening in candidates for box in protection):
            raise GeometryError("access.camera", "An exterior bend conflicts with a frozen camera guard.")
        openings = candidates
        stack = plan_stack(body,p.body,p.materials,constraints,framed if frame_enabled is None else frame_enabled)
        if p.magnets.enabled and phone_profile.get("magSafe",{}).get("availability") == "absent":
            raise GeometryError("magsafe.capability", "The profile explicitly lacks this magnetic capability.")
        magnets = plan_magsafe(body,p.magnets,stack,openings,protection,constraints)
        if magnets:
            warnings.append(GeometryDiagnostic("magsafe.physical",
                "Insert placement is provisional. Charging, magnetic force and adhesive remain unverified."))
        deferred = tuple(feature["id"] for feature in (*phone_profile.get("speakers",()),
                         *phone_profile.get("microphones",())) if feature["face"] in ("front","rear"))
        if deferred:
            warnings.append(GeometryDiagnostic("access.deferred",
                "Front and rear acoustic features remain inputs to other geometry stages."))
        evidence = tuple(dict.fromkeys(
            (*p.evidence,*factory.evidence,*(a.evidence for opening in openings for a in opening.access),
             *((rear_protection.evidence,) if rear_protection else ()))
        ))
        authority = tuple((row["id"],row["confidence"],row.get("sourceId"))
                          for row in phone_profile["evidence"] if row["id"] in evidence)
        plan = CasePlan(
            body,openings,magnets,stack,p,tuple(src["id"] for src in phone_profile["sources"]),
            authority,evidence,deferred,("smoothConvexC1",p.access.strategy,
                              "magsafePlanned" if magnets else "magsafeDisabled",
                              "frozenCameraGuard" if protection else "noCameraGuard"),
            "fail" if framed else None,rear_protection,reference.get("id"),
        )
        return CaseCalculation(plan,warnings=tuple(warnings))
    except GeometryError as error:
        return CaseCalculation(None,(error.diagnostic,),tuple(warnings),PartialCase(body, openings, stack))
