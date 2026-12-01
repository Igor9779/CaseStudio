"""Controlled Phase 2C.3B scenarios and their computed witnesses."""

from dataclasses import replace
from functools import partial
import json

from frame_fixtures import REAL_HEIGHT, archived_plan, candidate as trial, inputs, real_with_changes
from camera_fixtures import calculate as calculate_footprint
from camera_geometry import AsymmetricShape, BevelInputs, CameraInputs, FrameInputs, GrooveInputs, ManualOpening, SectionRequest
from geometry_core import Point2D


def scenarios(height_policy=REAL_HEIGHT):
    real = inputs()
    synthetic = inputs(3)
    candidate = partial(trial,height=height_policy)
    defaults = FrameInputs(height=height_policy)
    nominal = calculate_footprint(real, CameraInputs())
    assert nominal.ok, nominal.errors
    bounds = nominal.plan.aperture.bounds()
    width, height = bounds.size.coords
    center = bounds.minimum.lerp(bounds.maximum, .5)

    def manual(w, h, location):
        return CameraInputs(sizing="manual", manual=ManualOpening(w, h, location))

    def groove(**kwargs):
        return replace(defaults, groove=GrooveInputs(**kwargs))

    def with_body(**changes):
        evaluation, dataset = real_with_changes(**changes)
        return evaluation if dataset is None else candidate(dataset)

    yield 1, "archive", archived_plan(real)
    yield 2, "width +0.75; center X +0.375", candidate(real, camera=manual(width+.75, height, Point2D(center.x+.375, center.y)))
    yield 3, "height +0.55", candidate(real, camera=manual(width, height+.55, center))
    yield 4, "flash extension 0.65; 120 stations", candidate(real, camera=CameraInputs(asymmetric=AsymmetricShape(
        flash_extension=.65, stations=120)))
    yield 5, "center X +0.08; Y +0.04", candidate(real, camera=manual(width, height, Point2D(center.x+.08, center.y+.04)))
    rounded = manual(38., 26., Point2D(41., 28.))
    yield 6, "synthetic three-lens 38 × 26 R3", candidate(synthetic, camera=replace(rounded, corner_radius=3.))
    yield 7, "synthetic three-lens 38 × 26 R5.5", candidate(synthetic, camera=replace(rounded, corner_radius=5.5))
    yield 8, "nominal wall 0.76", candidate(real, offsets=replace(real[5], wall=.76))
    yield 9, "groove depth 0.35", candidate(real, frame=groove(depth=.35))
    yield 10, "groove depth 0.40", candidate(real, frame=groove(depth=.40))
    yield 11, "leather 0.70", with_body(**{"v64.LEATHER": .70})
    yield 12, "TPU 1.10", with_body(**{"fusion.backThickness": 1.10})
    yield 13, "axial 0.07", candidate(real, frame=groove(axial_clearance=.07))
    yield 14, "manual width 1.64", candidate(real, frame=groove(mode="manual", width=1.64))
    yield 15, "inner flange 0.20; outer land 0.205", candidate(real, frame=groove(
        inner_flange_thickness=.20, outer_flange_thickness=.205))
    yield 16, "maximum crest 1.83 above skin", candidate(real, frame=replace(defaults, height=replace(height_policy, maximum=1.83)))
    yield 17, "minimum flash crest 0.28 above skin", candidate(real, frame=replace(defaults, height=replace(height_policy, minimum=.28)))
    yield 18, "bevel 12 degrees from Z", candidate(real, frame=replace(defaults, bevel=BevelInputs(
        width=None, angle_degrees=12.)))
    yield 19, "bevel off", candidate(real, frame=replace(defaults, bevel=BevelInputs(enabled=False)))
    yield 20, "leather and exterior adhesive off", with_body(**{"v64.LEATHER": 0., "preview.outerAdhesive": 0.})
    yield 21, "lining and interior adhesive off", with_body(**{"v64.LINING": 0., "preview.innerAdhesive": 0.})
    yield 22, "frame off", candidate(real, frame=FrameInputs(enabled=False))
    yield 23, "1.50 bevel consumes groove web", candidate(real, frame=replace(defaults, bevel=BevelInputs(width=1.50)))
    yield 24, "manual width 1.50", candidate(real, frame=groove(mode="manual", width=1.50))
    yield 25, "7.00 offset breaks the normal strip", candidate(real, camera=CameraInputs(additional_sections=(
        SectionRequest("unsupportedLargeRing", -1.4, 7.0),)))
    yield 26, "leather 0.60", with_body(**{"v64.LEATHER": .60})
    yield 27, "manual width 1.64; minimum crest 0.25 above skin", candidate(real, frame=replace(
        groove(mode="manual", width=1.64), height=replace(height_policy, minimum=.25)))


def witness(index, name, result):
    row = {"index": index, "inputs": name, "ok": result.ok}
    if not result.ok:
        return row | {"diagnostics": [{"code": error.code, "message": error.message} for error in result.errors]}
    plan = result.plan
    sweep, thickness = plan.frame, plan.thickness
    dims = plan.camera.aperture.bounds().size.coords
    row |= {
        "strategy": plan.camera.strategy, "aperture_xy_mm": dims, "keepout2": plan.keepout2,
        "leather_cut_mm": plan.openings.leather.offset if plan.openings.leather else None,
        "liner_cut_mm": plan.openings.lining.offset if plan.openings.lining else None,
        "seat_offset_mm": plan.openings.tpu_inner.offset,
        "sidewall_mm": next(check.margin_mm for check in plan.checks if check.id == "sidewall"),
        "magsafe_mm": next((check.margin_mm for check in plan.checks if check.id == "magsafe.ring"), None),
        "has_frame": sweep is not None,
    }
    if sweep:
        g = sweep.groove
        frame_projection = max((plan.camera.section("upperFlangeFootprint"),
                                plan.camera.section("frameOuterRimEnvelope")), key=lambda section: section.offset)
        row |= {
            "frame_envelope_xy_mm": frame_projection.bounds.size.coords,
            "width_mm": g.width_mm, "depth_mm": g.depth_mm, "retained_mm": g.retained_stack_mm,
            "glass_gap_mm": g.glass_gap_mm, "axial_mm": g.axial_clearance_mm, "radial_fit_mm": g.radial_clearance_mm,
            "capture_lower_mm": next(check.margin_mm for check in plan.checks if check.id == "capture"),
            "radial_web_lower_mm": thickness.bevel_root_web_lower_mm,
            "normal_samples_min_mm": thickness.sampled_normal_mm,
            "top_wall_max_mm": thickness.top_wall_max_mm,
            "lower_flange_mm": thickness.lower_flange_axial_mm, "upper_flange_mm": thickness.upper_flange_axial_lower_mm,
            "crest_depth_mm": (sweep.height.minimum_depth, sweep.height.maximum_depth),
            "bevel_width_max_mm": sweep.bevel.maximum_width_mm,
        }
    return row


if __name__ == "__main__":
    for index, label, case in scenarios():
        print(json.dumps(witness(index, label, case)), flush=True)
