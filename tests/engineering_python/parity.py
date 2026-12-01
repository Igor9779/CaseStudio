"""Independent V6.4 sectional witnesses, with a separate binary archive replay."""

from base64 import b64decode
import json
import math
import zlib

from witnesses_engineering import inputs, read
from camera_fixtures import calculate
from frame_parity import reconstruct_nominal_crest
from camera_geometry import CameraInputs, GrooveInputs
from camera_geometry.retention_groove import design_groove
from camera_engineering.mechanics import _hull, _hull_clearance
from camera_engineering.optics import read_meridians
from geometry_core import PeriodicCubicSpline, Point2D, Point3D


def _pieces(spline):
    for index in range(len(spline.poles)):
        pieces = (spline.span(index),)
        for _ in range(4):
            pieces = tuple(child for piece in pieces for child in piece.split())
        yield from pieces


def _mean(points):
    return Point2D(sum(p.x for p in points)/4,sum(p.y for p in points)/4)


def _row(id_, reference, actual, unit="mm", tolerance=1e-10):
    error = abs(reference-actual)
    return {"id": id_, "reference": reference, "actual": actual, "absoluteError": error,
            "tolerance": tolerance, "unit": unit, "passed": error <= tolerance}


def compare():
    data = inputs()
    phone, _, configuration, body, _, offsets, _, _ = data
    audit = read(configuration["reference"]["engineeringAudit"]["path"])
    measured, dims = audit["measured"], audit["frame_dimensions_mm"]
    evaluation = calculate(data, CameraInputs())
    assert evaluation.ok, evaluation.errors
    plan = evaluation.plan
    stations = plan.spatial.stations
    groove,_ = design_groove(body, offsets, GrooveInputs(), plan.aperture.tolerance)
    crowns = reconstruct_nominal_crest(phone, stations, groove, dims)
    platform = phone["cameraPlatforms"][0]
    light = platform["flashes"][0]
    center = Point2D(light["center"]["x"],light["center"]["y"])
    meridians, _ = read_meridians(phone, light["id"])

    def radius(depth):
        return max(light["diameter"]/2, *(m.radius(depth) for m in meridians))

    inner = PeriodicCubicSpline(tuple(Point3D(s.anchor.x,s.anchor.y,h) for s,h in zip(stations,crowns,strict=True)))
    outer = PeriodicCubicSpline(tuple(Point2D(s.anchor.x+groove.flange_offset_mm*s.normal.x,
                                             s.anchor.y+groove.flange_offset_mm*s.normal.y) for s in stations))
    shelf = []
    contacts = []
    greatest = max(crowns)
    for inner_piece, outer_piece in zip(_pieces(inner),_pieces(outer),strict=True):
        aa,bb = _mean(inner_piece.control_points),_mean(outer_piece.control_points)
        leg = bb-aa
        t = max(0.,min(1.,(center-aa).dot(leg)/leg.dot(leg)))
        axis = (aa+leg*t-center).normalized()
        xy = tuple(Point2D(p.x,p.y) for p in (*inner_piece.control_points,*outer_piece.control_points))
        support = min((p-center).dot(axis) for p in xy)
        high = max(p.z for p in inner_piece.control_points)+dims["validated_shift"]+dims["section_tolerance"]
        shelf.append((support-radius(high)-.05,(*((aa+leg*t).coords),-high)))
        if abs(inner_piece.start.z-greatest) <= 1e-10:
            contacts.append(Point2D(inner_piece.start.x,inner_piece.start.y).lerp(outer_piece.start,.5))
    margin, critical = min(shelf)
    hull = _hull(contacts)
    protection = min(_hull_clearance(hull,Point2D(l["center"]["x"],l["center"]["y"]),l["diameter"]/2)
                     for l in platform["lenses"])
    keepout = audit["keepout_2"]
    central = keepout["verified_central_section"]
    f = keepout["glass_footprint"]
    depth = central["depth_mm"]
    rf_left = f["center_xy_mm"][0]-f["size_xy_mm"][0]/2-depth*math.tan(math.pi/3)
    optical_right = center.x+math.sqrt((radius(depth)+.05)**2-(f["center_xy_mm"][1]-center.y)**2)
    independent = [
        _row("legacy-flash-support", measured["flash_full_azimuth_lower_bound_mm"],margin),
        _row("legacy-lens-support", measured["lens_projection_margin_inside_support_hull_mm"],protection),
        _row("legacy-lens-height", measured["crest_support_over_lens_mm"], greatest-max(l["glassProtrusion"] for l in platform["lenses"])),
        _row("legacy-glass-gap", measured["minimum_glass_to_frame_mm"],groove.glass_gap_mm),
        _row("legacy-groove-axial", measured["groove_axial_mm"],groove.width_mm),
        _row("legacy-groove-radial", measured["groove_radial_mm"],groove.depth_mm),
        _row("legacy-central-rf-left", central["rf_left_x_mm"],rf_left),
        _row("legacy-central-optical-right", central["optical_right_x_mm"],optical_right),
        _row("legacy-central-optical-to-rf", central["optical_to_rf_gap_mm"],rf_left-optical_right),
    ]
    step = math.prod(keepout["voxel_step_mm"])
    source_replay = []
    nz, ny, nx = keepout["grid"]["shape_dyx"]
    origins = keepout["grid"]["point_zero_xyz_mm"]
    spacings = keepout["voxel_step_mm"]
    for id_, region in keepout["changes"].items():
        bits = zlib.decompress(b64decode(region["voxel_occupancy_zlib_base64"]))
        volume = sum(byte.bit_count() for byte in bits)*step
        source_replay.append(_row(id_,region["volume_mm3"],volume,"mm3"))
        occupied = [[], [], []]
        for byte_index, value in enumerate(bits):
            if value:
                for bit in range(8):
                    index = byte_index*8 + bit
                    if index < nz*ny*nx and value & (0x80 >> bit):
                        z, plane = divmod(index,ny*nx)
                        y, x = divmod(plane,nx)
                        for axis, position in zip(occupied, (x,y,z)):
                            axis.append(position)
        for axis, origin, spacing, limits, indices in zip("xyd",origins,spacings,region["bounds_mm"],occupied,strict=True):
            source_replay.append(_row(f"{id_}.{axis}-min",limits[0],origin+(min(indices)-.5)*spacing))
            source_replay.append(_row(f"{id_}.{axis}-max",limits[1],origin+(max(indices)+.5)*spacing))
    return {"independent": independent, "archiveReplay": source_replay, "legacyFlashSupportProbeXYZmm": critical}


if __name__ == "__main__":
    data = compare()
    print(json.dumps(data,indent=2))
    raise SystemExit(0 if all(row["passed"] for group in ("independent","archiveReplay") for row in data[group]) else 1)
