"""Repository integration and the narrowly scoped V6.4 archive adapter."""

from collections.abc import Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from case_body_library import frozen_camera_protection
from case_geometry import calculate_case, nominal_parameters
from camera_geometry import (
    BevelInputs, CameraCalculation, CameraInputs, FrameCalculation, FrameInputs, GrooveInputs, HeightInputs,
    MatingOffsets, calculate_camera,
    mathematical_strategy_support, parameter_support,
)
from camera_geometry.asymmetric import AsymmetricContour
from camera_geometry.frame import _calculate_frame
from camera_geometry.planner import _archived_plan
from geometry_core import GeometryDiagnostic, GeometryError, Point2D, SpatialProfile, Vector2D
from legacy_v64_geometry import read_v64_sweep
from reference_library import DATA, ROOT, _read_contract, load_reference


def camera_support(root=ROOT):
    root=Path(root).resolve()
    template=load_reference(root).template
    registry,_=_read_contract(root,DATA/"camera-strategies.json","CameraStrategyRegistry",
                                template["cameraStrategyRegistryRef"])
    catalog,_=_read_contract(root,DATA/"camera-parameter-catalog.json","ParameterCatalog",
                                template["cameraParameterCatalogRef"])
    return mathematical_strategy_support(registry),parameter_support(catalog)


def _reference_body(root, body_changes):
    ref=load_reference(root)
    cfg=ref.configuration
    catalog,_=_read_contract(root,DATA/"current-parameter-catalog.json","ParameterCatalog",cfg["catalogRef"])
    nominal,limits=nominal_parameters(catalog,cfg)
    body=calculate_case(ref.profile,ref.template,cfg,nominal,limits,trial_changes=body_changes,
                        rear_protection=frozen_camera_protection(ref))
    return ref, nominal, limits, body


@dataclass(frozen=True, slots=True)
class _ArchivedCamera:
    shape: AsymmetricContour
    crest: SpatialProfile
    identity: str
    exception: str


def _archive(ref, body):
    reference = ref.configuration["reference"]
    check = next(item for item in reference["checks"] if item["checkId"] == "keepout.dielectricThickness")
    crest = read_v64_sweep(ref.geometry)
    shape = AsymmetricContour(
        tuple(Point2D(s.anchor.x, s.anchor.y) for s in crest.stations),
        tuple(Vector2D(s.normal.x, s.normal.y) for s in crest.stations),
        body.body.factory.outline.source.tolerance,
    )
    return _ArchivedCamera(shape, crest, reference["id"] + "@" + reference["revision"], check["exception"]["id"])


def _reference_contour_inputs(ref):
    dims = ref.audit["frame_dimensions_mm"]
    offsets = MatingOffsets(dims["wall"], dims["fit"], dims["capture"], 0., dims["liner_relief"])
    selected = ref.audit["selected"]
    seed = selected["camera"], selected["radius"], selected["stretch"]
    return offsets, seed, ref.geometry["plateau_radius"]


def calculate_reference_camera(*, options=None, offsets=None, body_changes=None, root=ROOT):
    ref, _, limits, body = _reference_body(Path(root).resolve(), body_changes)
    cfg = ref.configuration
    if not body.ok:
        return CameraCalculation(None,body.errors,body.warnings)
    nominal_offsets, seed, radius = _reference_contour_inputs(ref)
    unchanged=options is None and offsets is None and not body_changes
    if not unchanged:
        result=calculate_camera(ref.profile,ref.template,cfg,body.plan,limits,options or CameraInputs(),
                                offsets or nominal_offsets,preset=seed,plateau_radius=radius)
        return CameraCalculation(result.plan,result.errors,body.warnings+result.warnings)
    try:
        archive = _archive(ref, body.plan)
        plan = _archived_plan(ref.profile, body.plan, limits, archive.shape, nominal_offsets, radius,
                              archive.crest, archive.identity, archive.exception)
        return CameraCalculation(plan,warnings=body.warnings+(
            GeometryDiagnostic("camera.archived","Crest is loaded from the pinned experimental geometry."),
        ))
    except GeometryError as error:
        return CameraCalculation(None,(error.diagnostic,),body.warnings)


def _finish_changes(body_changes, leather, lining):
    if body_changes is not None and not isinstance(body_changes, Mapping):
        raise GeometryError("configuration.trial", "Expected a map of engineering inputs.")
    changes = dict(body_changes or {})
    for enabled, layer, adhesive in (
        (leather, "v64.LEATHER", "preview.outerAdhesive"),
        (lining, "v64.LINING", "preview.innerAdhesive"),
    ):
        if enabled is not None and type(enabled) is not bool:
            raise GeometryError("frame.finish", "Finish enable flags must be Boolean.")
        if enabled is False:
            if any(changes.get(key, 0) != 0 for key in (layer, adhesive)):
                raise GeometryError("frame.finish", "A disabled finish conflicts with its supplied thickness.")
            changes.update({layer: 0., adhesive: 0.})
    return changes


def _reference_frame_inputs(ref, nominal):
    dims = ref.audit["frame_dimensions_mm"]
    measured = ref.audit["measured"]
    nominal_skin = nominal.body.rear_air + measured["retained_axial_mm"]
    return FrameInputs(
        groove=GrooveInputs(axial_clearance=dims["axial_play"],
                            inner_flange_thickness=dims["lower_flange"],
                            minimum_outer_thickness=dims["minimum_upper_flange"],
                            axial_shift_reserve=dims["validated_shift"]),
        height=HeightInputs(mode="variable", datum="skin",
                            maximum=measured["maximum_crown_mm"] - nominal_skin,
                            minimum=measured["minimum_crown_mm"] - nominal_skin),
        bevel=BevelInputs(width=dims["bevel"],
                          outer_rim_extra=measured["maximum_radial_wall_top_mm"] - dims["wall"]),
    )


def calculate_reference_frame(*, options=None, offsets=None, frame=None, body_changes=None,
                              leather_enabled=None, lining_enabled=None, root=ROOT):
    """Use the verified reference, with engineering controls on a separate path."""
    warnings = ()
    try:
        changes = _finish_changes(body_changes, leather_enabled, lining_enabled)
        ref, nominal, limits, body = _reference_body(Path(root).resolve(), changes)
        if not body.ok:
            return FrameCalculation(None, body.errors, body.warnings)
        warnings = body.warnings
        layers = body.plan.materials.nominal
        if (leather_enabled is True and not layers.leather) or (lining_enabled is True and not layers.lining):
            raise GeometryError("frame.finish", "An enabled finish requires an actual layer thickness.")
        unchanged = (options is None and offsets is None and frame is None and not changes and
                     leather_enabled is None and lining_enabled is None)
        archive = _archive(ref, body.plan) if unchanged else None
        nominal_offsets, seed, radius = _reference_contour_inputs(ref)
        defaults = _reference_frame_inputs(ref, nominal)
        if frame is None:
            frame = defaults
        elif isinstance(frame, FrameInputs) and frame.height is None:
            frame = replace(frame, height=defaults.height)
        result = _calculate_frame(ref.profile, ref.template, ref.configuration, body.plan, limits,
                                  options if options is not None else CameraInputs(),
                                  offsets if offsets is not None else nominal_offsets,
                                  frame,
                                  seed, radius, archive=archive)
        return FrameCalculation(result.plan, result.errors, warnings + result.warnings)
    except GeometryError as error:
        return FrameCalculation(None, (error.diagnostic,), warnings)


if __name__=="__main__":
    import sys

    if sys.argv[1:] == ["--frame"]:
        result = calculate_reference_frame()
        if not result.ok:
            for error in result.errors:
                print(f"{error.code}: {error.message}")
            raise SystemExit(1)
        plan = result.plan
        groove = plan.frame.groove
        print(f"{plan.camera.archived_configuration}, groove {groove.width_mm:.3f} × {groove.depth_mm:.3f} mm.")
        print(f"Radial web ≥ {plan.thickness.bevel_root_web_lower_mm:.6f} mm. Keepout 2 {plan.keepout2}.")
        raise SystemExit(0)
    result=calculate_reference_camera()
    if not result.ok:
        for error in result.errors:
            print(f"{error.code}: {error.message}")
        raise SystemExit(1)
    plan=result.plan
    a,b=plan.aperture.bounds().size.coords
    print(f"{plan.archived_configuration}, {plan.strategy}, aperture {a:.6f} × {b:.6f} mm.")
    print(f"Keepout 2 {plan.keepout2}. Optical {plan.optical_verification}. Native {plan.native_verification}.")
