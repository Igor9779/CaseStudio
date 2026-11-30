"""Independent nominal V6.4 reconstruction and exact archive replay witnesses."""

from dataclasses import asdict, dataclass
import json
import math
import runpy
import sys

from frame_fixtures import ROOT, archived_plan, inputs, read
from camera_fixtures import calculate as calculate_footprint
from camera_geometry import CameraInputs
from camera_geometry.frame_sections import FrameSweep, design_bevel
from camera_geometry.height_profile import make_height
from camera_geometry.frame_validation import certify_frame
from camera_geometry import BevelInputs, GrooveInputs, HeightInputs


@dataclass(frozen=True)
class Comparison:
    name: str
    count: int
    maximum: float
    reference: float
    actual: float
    tolerance: float
    unit: str
    passed: bool


def _compare(name, pairs, unit="mm", tolerance=1e-10):
    values = tuple(pairs)
    reference, actual = max(values, key=lambda pair: abs(pair[1] - pair[0]))
    error = abs(reference - actual)
    return Comparison(name, len(values), error, reference, actual, tolerance, unit, error <= tolerance)


def reconstruct_nominal_crest(phone, stations, groove, dims):
    """Legacy candidate law from V6/V6.4, used only as an archive parity witness."""
    platform = phone["cameraPlatforms"][0]
    light = platform["flashes"][0]
    flash_x, flash_y = light["center"]["x"], light["center"]["y"]
    envelope = next(row for row in phone["opticalEnvelopes"] if row["featureId"] == light["id"])
    lens_top = max(row["glassProtrusion"] for row in platform["lenses"])
    physical_radius = light["diameter"] / 2
    # Legacy optimization inputs, not limits on future geometries.
    flash_margin, candidate_padding, solver_reserve = .05, .24, .020
    low = groove.upper_contact_depth_mm + dims["minimum_upper_flange"] + .012
    high = lens_top + dims["lens_standoff"]
    result = []
    for station in stations:
        dx, dy = flash_x - station.anchor.x, flash_y - station.anchor.y
        nx, ny = station.normal.x, station.normal.y
        projection = max(0., min(groove.flange_offset_mm, dx*nx + dy*ny))
        radius = math.hypot(dx - projection*nx, dy - projection*ny) - flash_margin - candidate_padding
        if radius < physical_radius:
            raise ValueError("Unexpected nominal flash clearance.")
        ceilings = []
        for meridian in envelope["meridians"]:
            inner, outer = meridian["stages"]
            inner_slope, outer_slope = (math.tan(math.radians(row["fullAngle"] / 2)) for row in (inner, outer))
            rise = radius - meridian["baseRadius"]
            start = min(outer["startDepth"], rise / inner_slope)
            reach = start + max(0., rise - start * inner_slope) / outer_slope
            ceilings.append(reach - (phone["body"]["dimensions"]["thickness"] - meridian["baseOffset"]))
        depth = min(ceilings) - dims["validated_shift"] - solver_reserve
        result.append(min(high, max(low, depth)))
    return tuple(result)


def _bezier(poles, t):
    u = 1 - t
    return tuple(a*u**3 + 3*b*u*u*t + 3*c*u*t*t + d*t**3 for a, b, c, d in zip(*poles))


def collect():
    data = inputs()
    phone, _, config, body, limits, _, _, _ = data
    raw = read(config["reference"]["geometryProfile"]["path"])
    audit = read(config["reference"]["engineeringAudit"]["path"])
    dims = audit["frame_dimensions_mm"]
    measured = audit["measured"]
    archive = archived_plan(data)
    assert archive.ok, archive.errors
    archive = archive.plan
    archived_sweep = archive.frame
    independent = calculate_footprint(data, CameraInputs())
    assert independent.ok, independent.errors
    footprint = independent.plan
    groove = archived_sweep.groove
    crowns = reconstruct_nominal_crest(phone, footprint.spatial.stations, groove, dims)
    old = runpy.run_path(str(ROOT / "FusionIPhone16CaseV64/specs.py"))
    old_rings = old["frame_rings"](raw["base"], raw["normals"], raw["crest"],
                                   body.materials.air, body.body.back_thickness)
    height = make_height(phone, footprint.aperture, archived_sweep.path, (min(crowns), max(crowns)),
                         HeightInputs(), periodic=True, archived=crowns)
    bevel = design_bevel(body, (min(crowns), max(crowns)), groove.root_offset_mm, BevelInputs(),
                         footprint.aperture.tolerance)
    sweep = FrameSweep.from_plan(footprint, archived_sweep.path, groove, height, bevel)
    radial, _ = certify_frame(sweep, body, limits, GrooveInputs())
    station_values, normals = [], []
    for old_xy, old_n, station in zip(raw["base"], raw["normals"], footprint.spatial.stations, strict=True):
        station_values.extend(zip(old_xy, station.anchor.coords[:2]))
        normals.extend(zip(old_n, station.normal.coords[:2]))
    results = [
        _compare("XY-stations", station_values),
        _compare("normal-components", normals, "ratio"),
        _compare("independent-crest-controls", zip(raw["crest"], crowns)),
    ]
    independent_rings = sweep.periodic_control_rings()
    pinned_rings = archived_sweep.periodic_control_rings()
    continuous, poles, archived_poles, bevel_values = [], [], [], []
    skin = -body.materials.outside_surface_z
    for j, (old_ring, actual, pinned) in enumerate(zip(old_rings, independent_rings.sections,
                                                               pinned_rings.sections, strict=True)):
        for i, ((x, y, depth), point, refpoint) in enumerate(zip(old_ring, actual.points, pinned.points, strict=True)):
            poles.extend(zip((x, y, -depth), point.coords))
            archived_poles.extend(zip((x, y, -depth), refpoint.coords))
            expected_poles = old["periodic_span"](old_ring, i)
            for t in (0., .33, .67, 1.):
                ox, oy, od = _bezier(expected_poles, t)
                actual_at = sweep.section_at(i, t)
                continuous.extend(zip((ox, oy, -od), actual_at.vertices[j].coords))
                if j == 2:
                    bevel_values.append((od - skin, actual_at.bevel_height_mm))
                    bevel_values.append((dims["bevel"], actual_at.bevel_width_mm))
    results.extend((
        _compare("independent-3D-control-rings", poles),
        _compare("independent-ruled-rail-points", continuous),
        _compare("independent-bevel-width-and-rise", bevel_values),
        _compare("groove-axial-radial-and-flange", (
            (measured["groove_axial_mm"], groove.width_mm),
            (measured["groove_radial_mm"], groove.depth_mm),
            (measured["retained_axial_mm"], groove.retained_stack_mm),
            (measured["lower_flange_mm"], radial[4]),
            (measured["minimum_upper_flange_mm"], radial[5]),
            (measured["minimum_glass_to_frame_mm"], groove.glass_gap_mm),
        )),
        _compare("crest-and-radial-thickness", (
            (measured["minimum_crown_mm"], min(crowns)),
            (measured["maximum_crown_mm"], max(crowns)),
            (measured["minimum_radial_wall_mm"], radial[1]),
            (measured["maximum_radial_wall_top_mm"], radial[3]),
        )),
    ))
    cuts = []
    for role, legacy_offset, depth in (
        ("tpuCutInner", old["SEAT"], body.materials.air),
        ("tpuCutOuter", old["SEAT"], body.materials.air + body.body.back_thickness),
        ("leatherOpening", old["SEAT"], -body.materials.outside_surface_z),
        ("linerOpening", old["LINER_CUT"], -body.materials.inside_surface_z),
    ):
        reference = old["section_ring"](raw["base"], raw["normals"], legacy_offset, depth)
        for (x, y, z), point in zip(reference, footprint.spatial.section(role).points, strict=True):
            cuts.extend(zip((x, y, -z), point.coords))
    results.append(_compare("independent-TPU-leather-lining", cuts))
    return tuple(results), _compare("exact-archive-replay-3D-poles", archived_poles)


if __name__ == "__main__":
    independent, archive = collect()
    print(json.dumps({"independent": [asdict(row) for row in independent], "archive": asdict(archive)}, indent=2))
    sys.exit(0 if all(row.passed for row in (*independent, archive)) else 1)
