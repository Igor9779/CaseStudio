"""Axial and radial design constraints for the two-sided retaining groove."""

from dataclasses import dataclass, replace

from geometry_core import GeometryError
from geometry_core.units import finite

from .models import MatingOffsets


@dataclass(frozen=True, slots=True)
class GrooveInputs:
    mode: str = "automatic"
    width: float | None = None
    depth: float | None = None
    axial_clearance: float = .05
    maximum_axial_clearance: float = .15
    inner_flange_thickness: float = .18
    outer_flange_thickness: float | None = None
    minimum_outer_thickness: float = .20
    minimum_radial_capture: float = .19
    minimum_glass_gap: float = .10
    axial_shift_reserve: float = .025


@dataclass(frozen=True, slots=True)
class GroovePlan:
    mode: str
    retained_stack_mm: float
    width_mm: float
    depth_mm: float
    radial_clearance_mm: float
    axial_clearance_mm: float
    root_offset_mm: float
    seat_offset_mm: float
    flange_offset_mm: float
    lower_contact_depth_mm: float
    upper_contact_depth_mm: float
    inner_bottom_depth_mm: float
    outer_shoulder_depth_mm: float | None
    glass_gap_mm: float
    minimum_capture_mm: float


def design_groove(body, offsets: MatingOffsets, options: GrooveInputs, tolerance):
    eps = tolerance.geometric_mm
    stack = body.materials.camera_retained_stack
    axial = finite(options.axial_clearance, "axial fit")
    maximum = finite(options.maximum_axial_clearance, "maximum axial fit")
    inner = finite(options.inner_flange_thickness, "lower flange thickness")
    capture_min = finite(options.minimum_radial_capture, "minimum radial capture")
    glass_min = finite(options.minimum_glass_gap, "minimum glass gap")
    reserve = finite(options.axial_shift_reserve, "axial shift reserve")
    outer_min = finite(options.minimum_outer_thickness, "minimum outer flange thickness")
    if axial < 0 or reserve < 0 or axial > maximum or min(inner, outer_min, capture_min, glass_min) <= eps:
        raise GeometryError("frame.grooveInputs", "Fit, flange, capture or glass clearance policy is invalid.")
    if options.mode == "automatic" and options.width is None:
        width = stack + axial
    elif options.mode == "manual" and options.width is not None:
        width = finite(options.width, "manual groove width")
    else:
        raise GeometryError("frame.grooveMode", "Specify a width only in manual groove mode.")
    actual_axial = width - stack
    if not axial - eps <= actual_axial <= maximum + eps:
        raise GeometryError("frame.grooveWidth", f"Actual axial clearance {actual_axial:.6g} mm is outside [{axial:g}, {maximum:g}] mm.")
    depth = offsets.fit + offsets.flange_overlap if options.depth is None else finite(options.depth, "groove depth")
    overlap = depth - offsets.fit
    outer_allowance = offsets.leather_allowance if body.materials.nominal.outer_finish else 0.
    if overlap - outer_allowance < capture_min - eps:
        raise GeometryError("frame.grooveDepth", "Groove depth leaves insufficient engagement beyond the finish opening.")
    if options.depth is not None:
        offsets = replace(offsets, flange_overlap=overlap)
    flange_offset = offsets.wall + depth
    lower = -body.body.floor_z - actual_axial / 2
    upper = -body.materials.outside_surface_z + actual_axial / 2
    bottom = lower - inner
    gap = bottom - max(reserve, actual_axial / 2)
    if gap < glass_min - eps:
        raise GeometryError("frame.glassGap", f"Axial movement leaves {gap:.6g} mm to the rear glass, below {glass_min:g} mm.")
    if options.outer_flange_thickness is None:
        shoulder = None
    else:
        thickness = finite(options.outer_flange_thickness, "upper flange thickness")
        if thickness < outer_min - eps:
            raise GeometryError("frame.flangeThickness", "Upper flange land is below the minimum thickness.")
        shoulder = upper + thickness
    plan = GroovePlan(options.mode, stack, width, depth, offsets.fit, actual_axial, offsets.wall,
                      offsets.wall + offsets.fit, flange_offset, lower, upper, bottom, shoulder,
                      gap, capture_min)
    return plan, offsets
