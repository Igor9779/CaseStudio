"""Connect the pure body planner to the trusted Phase 2B reference library."""

from pathlib import Path

from case_geometry import RearProtection, calculate_case, nominal_parameters
from case_studio_contracts import validate_configuration
from geometry_core import BoundingBox2D, Point2D, normal_offset_section
from legacy_v64_geometry import read_v64_sweep
from reference_library import DATA, ROOT, ReferenceError, _read_contract, load_reference


def frozen_camera_protection(reference):
    """Conservative hull of the already audited seat/frame/liner station arrays."""
    dims = reference.audit["frame_dimensions_mm"]
    seat = dims["wall"]+dims["fit"]
    farthest = max(seat+dims["capture"]+dims["liner_relief"],
                   dims["bevel"]+dims["wall"]+.045)
    sweep = read_v64_sweep(reference.geometry)
    outer = normal_offset_section(sweep.stations,"archivedProtection",farthest)
    base = sweep.section("rearGlassProjection")
    bound = BoundingBox2D.from_points(Point2D(p.x,p.y) for p in (*base.points,*outer.points))
    return RearProtection((bound,),reference.configuration["reference"]["engineeringAudit"]["path"])


def calculate_reference_case(*, trial_changes=None, root=ROOT, tolerance=None):
    root = Path(root).resolve()
    snapshot = load_reference(root)
    configuration = snapshot.configuration
    catalog,digest = _read_contract(root,DATA/"current-parameter-catalog.json",
                                    "ParameterCatalog",configuration["catalogRef"])
    if not validate_configuration(configuration,catalog,catalog_sha256=digest)["ok"]:
        raise ReferenceError("reference.parameters", "Reference configuration is incompatible with the catalog.")
    inputs,limits = nominal_parameters(catalog,configuration)
    extra = {"tolerance":tolerance} if tolerance is not None else {}
    return calculate_case(
        snapshot.profile,snapshot.template,configuration,inputs,limits,
        trial_changes=trial_changes,rear_protection=frozen_camera_protection(snapshot),**extra,
    )


if __name__ == "__main__":
    result = calculate_reference_case()
    if not result.ok:
        for error in result.errors:
            print(f"{error.code}: {error.message}")
        raise SystemExit(1)
    plan = result.plan
    dimensions = " × ".join(f"{value:.2f}" for value in plan.body.bbox.size.coords)
    print(f"{plan.case_reference_id}: TPU {dimensions} mm, {len(plan.openings)} open zones.")
    print(f"Keepout 2: {plan.archived_keepout2}. Native: {plan.native_verification}. Physical: {plan.physical_verification}.")
