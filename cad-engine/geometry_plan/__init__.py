"""Public, offline GeometryPlan calculation and identity."""

from dataclasses import asdict
import hmac

from camera_engineering import validate_camera
from camera_geometry import FrameCalculation
from camera_geometry.frame import _calculate_frame
from camera_library import _archive
from case_body_library import frozen_camera_protection
from case_geometry import calculate_case
from case_studio_contracts import validate_contract
from engineering_library import evaluate_reference_engineering, reference_drawing_evidence
from geometry_core import DEFAULT_TOLERANCE, GeometryError
from reference_library import ReferenceError

from .canonical import digest
from .graph import check_links, components, operations
from .integration import planner_diagnostic, policy_coverage, validation_records
from .resolution import GeometryLibrary, InputError, resolve, trial_ids
from camera_geometry import mathematical_strategy_support, parameter_support
from case_geometry.parameters import PARAMETER_DEPENDENCIES
from .serialization import (
    Geometry, Measurements, json_evidence, serialize_body, serialize_camera, serialize_magnets, serialize_materials,
)

SCHEMA_VERSION = "1.0.0"
ENGINE_VERSION = "1.0.0"
ALGORITHM = "case-studio-binary64-v1"


def _stage(id_, status, depends=(), codes=()):
    return {"id":id_,"status":status,"dependsOn":list(depends),"diagnosticCodes":list(dict.fromkeys(codes))}


def _provenance(resolved, drawing):
    cfg = resolved.library.snapshot.configuration
    profile = resolved.library.profile
    template = resolved.library.template
    sources = [
        {"id":row["id"],"kind":row["kind"],"sha256":row["sha256"],
         **({"path":row["file"]} if "file" in row else {})}
        for row in profile["sources"]
    ]
    for key, kind in (("profileRef","phoneProfile"),("templateRef","caseTemplate"),("catalogRef","parameterCatalog")):
        pin = resolved.configuration[key]
        sources.append({"id":pin["id"],"kind":kind,"sha256":pin["sha256"]})
    for key,kind in (("validationPolicyRef","validationPolicy"),("cameraStrategyRegistryRef","strategyRegistry"),
                     ("cameraParameterCatalogRef","parameterCatalog")):
        pin = template[key]
        sources.append({"id":pin["id"],"kind":kind,"sha256":pin["sha256"]})
    original = cfg["reference"]
    for key,id_,kind in (("engineeringAudit","v64.engineering-audit","engineeringAudit"),
                         ("geometryProfile","v64.station-profile","archivedGeometry")):
        if resolved.library.synthetic:
            continue
        sources.append({"id":id_,"kind":kind,**original[key]})
    validation_profile = resolved.library.validation_profile
    if validation_profile is not None:
        sources.append({"id": "synthetic.validation-profile", "kind":"syntheticValidationProfile",
                        "sha256":digest(validation_profile)})
    binding = f"{original['id']}@{original['revision']}" if resolved.archived else None
    return {"sources":sources,"evidence":profile["evidence"],"archivedBinding":binding,
            "tolerance":asdict(DEFAULT_TOLERANCE),"drawing":drawing}


def _identity_request(request, provenance):
    return digest({"schemaVersion":SCHEMA_VERSION,"engineVersion":ENGINE_VERSION,
                   "request":request,"provenance":provenance})


def reference_for_plan(plan):
    """Pin the exact mathematical payload from the existing BuildRequest contract."""
    if not verify_identity(plan):
        raise ValueError("GeometryPlan has an invalid result digest.")
    return {"schemaVersion":plan["schemaVersion"],"engineVersion":plan["engineVersion"],
            "inputSha256":plan["identity"]["inputSha256"],"resultSha256":plan["identity"]["resultSha256"]}


def verify_identity(plan):
    identity = plan["identity"]
    unsigned = dict(plan, identity={key:value for key,value in identity.items() if key != "resultSha256"})
    return hmac.compare_digest(identity["resultSha256"], digest(unsigned))


def _export_intent(targets, part_rows, template, *, complete):
    parts = {row["id"]:row for row in part_rows}
    cad_targets = template["exportTargets"]
    rows = []
    for target in targets:
        format_, part = target["format"], target["targetRole"]
        if format_ == "json" and part in ("assembly","diagnostics"):
            state, reason = "availableAsJson","export.jsonSerialization"
        elif format_ in ("svg","dxf") and part in (
            "Outer_Leather","Outer_Adhesive","Inner_Lining","Inner_Adhesive"
        ) and parts[part]["enabled"] and parts[part]["geometryRefs"]:
            state, reason = "planned","export.trimOutlineExecutorPending"
        elif target in cad_targets and (part == "assembly" or parts[part]["enabled"]):
            state, reason = (("planned","export.nativeExecutorPending") if complete else
                             ("blocked","export.geometryUnavailable"))
        else:
            state, reason = "blocked","export.targetUnavailable"
        rows.append({"target":target,"state":state,"reason":reason})
    return rows


def _readiness(body, frame, report, operation_rows):
    flags = report.readiness
    complete = body.ok and frame.ok
    available = body.ok or bool(body.partial and body.partial.body)
    geometry = "pass" if complete else "fail"
    reasons = list(dict.fromkeys(flags["failedChecks"] + flags["unresolvedChecks"] + flags["pendingExternalChecks"]))
    if not complete:
        reasons.append("calculation.dependencyFailed")
    if any(row["status"] == "unresolved" for row in operation_rows):
        reasons.append("nativeCAD.unresolvedOperations")
    if report.synthetic:
        reasons.append("profile.synthetic")
    experimental = "eligible" if flags["experimentalPrototypeCandidate"] else (
        "inconclusive" if flags["health"] == "inconclusive" else "blocked")
    return {"calculation":"complete" if complete else "partial" if available else "failed",
            "completeness":"complete" if complete else "partial" if available else "unavailable",
            "geometry":geometry,
            "engineering":"pass" if flags["offlineEngineeringValidated"] else
            "blocked" if flags["health"] == "blocked" else "inconclusive",
            "experimental":experimental,
            "nativeCAD":"pending" if experimental == "eligible" else "blocked",
            "physical":"notRun","production":"blocked",
            "reasons":reasons,"externalChecks":flags["pendingExternalChecks"]}


def _derived(values, measures):
    for id_, measurement in (
        ("fusion.caseWidth","body.width"),("fusion.caseHeight","body.height"),("fusion.caseDepth","body.depth"),
        ("fusion.bodyTop","body.wallTopZ"),("fusion.caseTop","body.rimTopZ"),
        ("camera-system.openingWidth","camera.aperture.width"),("camera-system.openingHeight","camera.aperture.height"),
        ("camera-system.grooveWidth","groove.width"),("camera-system.grooveDepth","groove.depth"),
        ("camera-system.retainedStack","groove.retainedStack"),
    ):
        row = values[id_]
        row.pop("value", None)
        row.update(source="derived", sourceRef=measurement, applicable=measurement in measures,
                   available=measurement in measures)
        if measurement in measures:
            row["value"] = measures[measurement]["value"]


def describe_geometry_library(*, library=None):
    """Expose versioned choices and the existing read-only contracts to clients."""
    published = (library or GeometryLibrary()).published()
    configuration = published.snapshot.configuration
    profile = published.profile
    definitions = {row["id"]:row for catalog in (published.catalog,published.camera_catalog)
                   for row in catalog["definitions"]}
    def request(config, mode):
        return {"type":"GeometryCalculationRequest","schemaVersion":SCHEMA_VERSION,"configuration":config,
                "calculationPolicy":{"mode":mode},"validationPolicy":published.template["validationPolicyRef"],
                "exportIntent":[{"format":"json","targetRole":"assembly"}]}
    result = {
        "type":"GeometryLibraryManifest","schemaVersion":SCHEMA_VERSION,"engineVersion":ENGINE_VERSION,
        "phones":[{"reference":configuration["profileRef"],"manufacturer":profile["identity"]["manufacturer"],
                   "model":profile["identity"]["modelName"],"capabilities":profile["capabilities"]}],
        "template":published.template,"parameterCatalog":published.catalog,"cameraCatalog":published.camera_catalog,
        "strategyRegistry":published.registry,"engineeringTrialInputs":sorted(trial_ids(definitions)),
        "mathematicalSupport":{"strategies":dict(mathematical_strategy_support(published.registry)),
                               "camera":{row.id:row.mathematics for row in parameter_support(published.camera_catalog)},
                               "bodyParameterIds":list(PARAMETER_DEPENDENCIES)},
        "defaultRequest":request({key:value for key,value in configuration.items() if key != "reference"},"engineering"),
        "referenceRequest":request(configuration,"reference"),
    }
    if not validate_contract("GeometryLibraryManifest",result)["ok"]:
        raise RuntimeError("The library metadata violates its manifest contract.")
    return result


def diagnostics_for_plan(plan):
    fields = ("schemaVersion","engineVersion","identity","validation","diagnostics","readiness")
    return {"type":"GeometryPlanDiagnostics",**{key:plan[key] for key in fields}}


def calculate_geometry_plan(request, *, library=None):
    """Compute a contract-valid plan. InputError is a rejected request, findings live in the plan."""
    checked = validate_contract("GeometryCalculationRequest", request)
    if not checked["ok"]:
        first = checked["issues"][0]
        raise InputError(first["code"],first["path"],first["message"])
    # Keep the caller's inputs isolated from output and normalize implicit defaults.
    request = json_evidence(request)
    request["calculationPolicy"].setdefault("trialInputs", {})
    library = GeometryLibrary() if library is None else library
    resolved = resolve(request, library)
    snapshot, profile, template = resolved.library.snapshot, resolved.library.profile, resolved.library.template
    values = resolved.view["values"]
    independent_profile = resolved.library.validation_profile
    if independent_profile is not None and (not resolved.library.synthetic or
            not validate_contract("PhoneProfile",independent_profile)["ok"] or
            independent_profile["identity"].get("manufacturer") != "Synthetic"):
        raise RuntimeError("An independent validation profile must be an explicitly synthetic library fixture.")
    drawing_error = None
    verified, details = False, {}
    if not resolved.library.synthetic:
        try:
            verified, details = reference_drawing_evidence(snapshot,library.root)
        except GeometryError as error:
            drawing_error = error.diagnostic
            details = {"status":"inconclusive","reason":drawing_error.code}
    drawing = {"status":"notApplicable" if resolved.library.synthetic else "verified" if verified else
               "mismatch" if drawing_error else "unavailable","sha256":details.get("sha256")}
    provenance = _provenance(resolved,drawing)
    input_hash = _identity_request(request, provenance)

    protection = None if resolved.library.synthetic else frozen_camera_protection(snapshot)
    body = calculate_case(profile,template,resolved.configuration,resolved.nominal,resolved.limits,
                          trial_changes=resolved.changes,rear_protection=protection,frame_enabled=resolved.frame.enabled)
    if body.ok:
        archive = _archive(snapshot, body.plan) if resolved.archived else None
        build = _calculate_frame(profile,template,resolved.configuration,body.plan,resolved.limits,
                                 resolved.camera,resolved.offsets,resolved.frame,resolved.seed,
                                 resolved.platform_radius,archive=archive)
    else:
        build = FrameCalculation(None,body.errors)

    stages, diagnostics = _stages(body, build, resolved)
    if resolved.library.synthetic:
        report = validate_camera(independent_profile or profile,build,configuration=input_hash)
    else:
        report = evaluate_reference_engineering(snapshot,build,root=library.root,configuration=input_hash,
                                                drawing_evidence=(verified,details))
    if drawing_error:
        diagnostics.append(planner_diagnostic(drawing_error,"validation","warning",values))

    geo, measures = Geometry(), Measurements()
    body_result = body.plan if body.ok else body.partial
    body_model = body_result.body if body_result else None
    body_geometry = serialize_body(geo,measures,body_model,body_result.openings,resolved.limits,
                                   synthetic=resolved.library.synthetic) if body_model else None
    magnets = body.plan.magnets if body.ok else None
    magnet_geometry = serialize_magnets(geo, measures, magnets)
    camera = build.plan.camera if build.ok else build.partial_camera
    camera_geometry = serialize_camera(geo,measures,camera,build.plan,resolved.camera)
    if build.ok:
        body_geometry["cameraCutRefs"] = ["camera.section." + section.role for section in
                                          (build.plan.openings.tpu_inner,build.plan.openings.tpu_outer)]
    material_geometry = serialize_materials(measures,body_geometry,body_model,
                                            body_result.materials if body_result else None,
                                            build.plan,camera_geometry,magnets,magnet_geometry,values)
    geometry = {"objects":list(geo.objects.values()),"body":body_geometry,"magSafe":magnet_geometry,
                "camera":camera_geometry,"materials":material_geometry}
    records, engineering_diagnostics = validation_records(report, measures, geometry, resolved.view)
    _derived(values, measures.rows)
    measurements = list(measures.rows.values())
    parts = components(resolved.view,geometry,measurements,records)
    ops = operations(geometry,parts,geo.objects,body_complete=body.ok,camera_complete=build.ok)
    plan = {
        "type":"GeometryPlan","schemaVersion":SCHEMA_VERSION,"engineVersion":ENGINE_VERSION,
        "identity":{"algorithm":ALGORITHM,"inputSha256":input_hash},
        "input":{"profileRef":request["configuration"]["profileRef"],"templateRef":request["configuration"]["templateRef"],
                 "catalogRef":request["configuration"]["catalogRef"],"calculationPolicy":request["calculationPolicy"],
                 "validationPolicy":request["validationPolicy"],"configurationSha256":digest(request["configuration"])},
        "resolvedConfiguration":resolved.view,
        "coordinateSystem":{"frame":"phoneProfile","length":"mm","angle":"rad","rearGlassZ":0,"outwardDepthSign":-1,
                            "axes":{"x":"rearViewRight","y":"rearViewDown","z":"towardFrontGlass"}},
        "provenance":provenance,"components":parts,"geometry":geometry,"operations":ops,"measurements":measurements,
        "validation":{"configuration":input_hash,"records":records,"details":json_evidence(report.details),
                      "policyCoverage":policy_coverage(resolved.library.validation_policy,records)},
        "diagnostics":diagnostics + engineering_diagnostics,"readiness":_readiness(body,build,report,ops),
        "exportIntent":_export_intent(request["exportIntent"],parts,template,complete=body.ok and build.ok),
        "stages":stages + [_stage("validation","complete",("engineering","camera")),
                           _stage("operations","complete" if ops else "skipped",
                                  ("body","functional","magsafe","camera","frame","finish")),
                           _stage("serialization","complete",("validation","operations"))],
    }
    plan["identity"]["resultSha256"] = digest(plan)
    check_links(plan)
    result = validate_contract("GeometryPlan", plan)
    if not result["ok"]:
        first = result["issues"][0]
        raise RuntimeError(f"Invalid calculated GeometryPlan at {first['path']}: {first['message']}")
    return plan


def _stages(body, build, resolved):
    preview = body.plan if body.ok else body.partial
    body_ready = bool(preview and preview.body)
    functional = preview and preview.openings is not None
    stack = bool(preview and preview.materials)
    camera = build.ok or bool(build.partial_camera)
    errors = [item.code for item in body.errors]
    frame_errors = [item.code for item in build.errors] if body.ok else []
    if not body_ready:
        body_stage = "body"
    elif not functional:
        body_stage = "functional"
    elif not stack:
        body_stage = "materials"
    else:
        body_stage = "magsafe"
    strategy_error = any(code.startswith("camera.strategy") for code in frame_errors)
    frame_preflight_error = any(code.startswith("frame.") for code in frame_errors)
    if frame_preflight_error and not camera:
        camera_stage = "frameInputs"
    elif strategy_error:
        camera_stage = "strategy"
    else:
        camera_stage = "frame" if camera else "camera"
    stages = [_stage("resolve","complete"),_stage("body","complete" if body_ready else "failed",("resolve",),
                   errors if body_stage == "body" else ()),
              _stage("functional","complete" if functional else "failed" if body_ready else "skipped",
                     ("body",),errors if body_stage == "functional" else ()),
              _stage("materials","complete" if stack else "failed" if functional else "skipped",
                     ("functional",),errors if body_stage == "materials" else ()),
              _stage("magsafe","complete" if body.ok and body.plan.magnets else "disabled" if body.ok else
                     "failed" if stack else "skipped",("materials",),errors if body_stage == "magsafe" else ()),
              _stage("frameInputs","failed" if frame_preflight_error and not camera else "complete" if body.ok else "skipped",
                     ("materials","magsafe"), frame_errors if camera_stage == "frameInputs" else ()),
              _stage("strategy","failed" if strategy_error else "complete" if body.ok and camera_stage != "frameInputs"
                     else "skipped",("frameInputs",),frame_errors if camera_stage == "strategy" else ()),
              _stage("camera","complete" if camera else "failed" if body.ok and camera_stage == "camera" else "skipped",
                     ("strategy",),frame_errors if camera_stage == "camera" else ()),
              _stage("frame","complete" if build.ok and build.plan.frame else "disabled" if build.ok else
                     "failed" if camera else "skipped",("camera",),frame_errors if camera_stage == "frame" else ()),
              _stage("finish","complete" if build.ok else "skipped",("camera","frame")),
              _stage("engineering","complete",("finish",))]
    values = resolved.view["values"]
    diagnostics = [planner_diagnostic(item,body_stage if body.errors else "body","warning",values) for item in body.warnings]
    diagnostics.extend(planner_diagnostic(item,body_stage,"error",values) for item in body.errors)
    diagnostics.extend(planner_diagnostic(item,"camera","warning",values) for item in build.warnings)
    if body.ok:
        diagnostics.extend(planner_diagnostic(item,camera_stage,"error",values) for item in build.errors)
    return stages, diagnostics
