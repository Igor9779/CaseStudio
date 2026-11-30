"""Independent scalar comparisons with read-only legacy inputs.

Run as a script to print the reproducible data behind the parity report.
"""

import ast
from dataclasses import asdict, dataclass
from fractions import Fraction
import json
import math
from pathlib import Path
import runpy
import sys
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad-engine"))

from geometry_core import (
    BoundingBox2D, CircularArc, Contour, CubicBezier, LineSegment, PeriodicCubicSpline,
    Point2D, Unit, continuity_at_join, convert_coordinates,
    normal_offset_section, offset_point,
)
from legacy_v64_geometry import read_v64_sweep


V51 = ROOT / "FusionIPhone16Case"
V64 = ROOT / "FusionIPhone16CaseV64"


@dataclass(frozen=True)
class Comparison:
    name: str
    unit: str
    count: int
    maximum: float
    tolerance: float
    reference: float
    actual: float

    @property
    def passed(self):
        return self.maximum <= self.tolerance


def compare(name, unit, pairs, tolerance):
    rows = list(pairs)
    expected, actual = max(rows, key=lambda row: abs(row[0] - row[1]))
    assert all(math.isfinite(a) and math.isfinite(b) for a, b in rows)
    return Comparison(name, unit, len(rows), abs(expected - actual), tolerance, expected, actual)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def extract(path, names, **globals_):
    """Compile only named functions/classes. Legacy module imports are skipped."""
    syntax = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    definitions = [
        node for node in syntax.body
        if isinstance(node, (ast.FunctionDef, ast.ClassDef)) and node.name in names
    ]
    assert {node.name for node in definitions} == set(names)
    namespace = {"__name__": __name__, "math": math, "dataclass": dataclass, **globals_}
    exec(compile(ast.Module(body=definitions, type_ignores=[]), str(path), "exec"), namespace)
    return namespace


def cubic_reference(poles, t):
    # Legacy bottom_outline_station, independent Bernstein evaluation in mm.
    u = 1 - t
    weights = u**3, 3*t*u*u, 3*t*t*u, t**3
    values = tuple(sum(w*x for w, x in zip(weights, axis)) for axis in zip(*poles))
    d1 = tuple(3 * sum(w*(b - a) for w, a, b in zip((u*u, 2*u*t, t*t), axis, axis[1:]))
               for axis in zip(*poles))
    d2 = tuple(6 * (u*(a - 2*b + c) + t*(b - 2*c + d)) for a, b, c, d in zip(*poles))
    return values, d1, d2


def distance_reference(point, start, end):
    # tools/analyze_pdf.py: scalar version of the clipped projection.
    dx, dy = end[0] - start[0], end[1] - start[1]
    px, py = point[0] - start[0], point[1] - start[1]
    q = min(1, max(0, (px*dx + py*dy)/(dx*dx + dy*dy)))
    return math.hypot(px - q*dx, py - q*dy)


def compare_drawing(drawing):
    location, first, second, point_offsets = [], [], [], []
    for poles in drawing["bezier_segments_mm"]:
        curve = CubicBezier(*(Point2D(*point) for point in poles))
        for i in range(65):
            t = i / 64
            expected, d1, d2 = cubic_reference(poles, t)
            location.extend(zip(expected, curve.point(t).coords))
            first.extend(zip(d1, curve.derivative(t).coords))
            second.extend(zip(d2, curve.second_derivative(t).coords))
            norm = math.hypot(*d1)
            for distance in (.3, 1.3, -.4):
                displaced = (expected[0] - distance*d1[1]/norm, expected[1] + distance*d1[0]/norm)
                actual = offset_point(curve.point(t), curve.left_normal(t), distance)
                point_offsets.extend(zip(displaced, actual.coords))
    raw_lines = list(zip(drawing["pdf_trace_mm"], drawing["pdf_trace_mm"][1:]))
    lines = [LineSegment(Point2D(*a), Point2D(*b)) for a, b in raw_lines]
    distances = []
    for a in drawing["anchors_mm"]:
        p = Point2D(*a)
        closest_expected = min(distance_reference(a, x, y) for x, y in raw_lines)
        closest_actual = min(p.distance_to(chord.nearest_point(p)) for chord in lines)
        distances.append((closest_expected, closest_actual))
    return (
        compare("bezier-position", "mm", location, 1e-12),
        compare("bezier-first-derivative", "mm", first, 1e-12),
        compare("bezier-second-derivative", "mm", second, 1e-12),
        compare("normal-displacement", "mm", point_offsets, 1e-12),
        compare("nearest-point-distance", "mm", distances, 1e-12),
    )


def compare_shoulders():
    path = V51 / "FusionIPhone16Case.py"
    legacy = ast.parse(path.read_text(encoding="utf-8"))
    method = next(node for node in ast.walk(legacy)
                  if isinstance(node, ast.FunctionDef) and node.name == "wall_opening_profile")
    fractions = next(ast.literal_eval(node.value) for node in method.body
                     if isinstance(node, ast.Assign) and any(t.id == "segments" for t in node.targets))
    specs = runpy.run_path(str(V51 / "specs.py"))
    dimensions = {name: expression for name, expression, _, _ in specs["PARAMETERS"]}

    def size(name):
        return float(dimensions[name].removesuffix(" mm"))

    nominal = specs["DEFAULTS"]
    length = size("openCutoutTransitionLength")
    top = nominal["phoneThickness"] + nominal["frontGlassGap"] + nominal["lipHeight"]
    usb_floor = nominal["phoneThickness"] - 3.91 - (6.60 + 2*nominal["buttonClearance"])/2
    bottom_height = min(size("openCutoutBottomLipHeight"),
                        nominal["rearAirGap"] + usb_floor - size("bottomCutoutExtraClearance") - .02)
    archive = read(ROOT / "analysis/MERGED_OPENINGS_110_validation.json")
    lengths, slopes, curvatures = [], [], []
    for notch, height in zip(archive["cutout_layout_analytic"]["notches"], (
        size("openCutoutButtonLipHeight"), size("openCutoutControlLipHeight"), bottom_height
    ), strict=True):
        lip = height - nominal["rearAirGap"]
        for boundary, sign in ((notch["low_mm"], 1), (notch["high_mm"], -1)):
            poles = [
                [(boundary+sign*(float(Fraction(u))-1)*length,
                  (1-float(Fraction(z)))*top + float(Fraction(z))*lip) for u, z in span]
                for span in fractions
            ]
            curves = [CubicBezier(*(Point2D(*point) for point in span)) for span in poles]
            lengths.append((length, abs(curves[-1].end.x - curves[0].start.x)))
            runs = [(curves[0], 0), (curves[-1], 1)]
            runs.extend((curve, t) for a, b in zip(curves, curves[1:]) for curve, t in ((a, 1), (b, 0)))
            for curve, t in runs:
                x = [point.x for point in curve.control_points]
                y = [point.y for point in curve.control_points]
                a, b, c = (3, 2, 1) if t else (0, 1, 2)
                dx = x[3] - x[0]
                slope = 3 * (-1 if t else 1) * (y[b] - y[a]) / dx
                ddy = 6 * (y[a] - 2*y[b] + y[c]) / dx**2
                tangent = curve.tangent(t)
                slopes.append((slope, tangent.y / tangent.x))
                curvatures.append(((1 if dx > 0 else -1) * ddy / (1 + slope*slope)**1.5, curve.curvature(t)))
            for a, b in zip(curves, curves[1:]):
                assert continuity_at_join(a, b).g2
            assert curves[0].curvature(0) == curves[-1].curvature(1) == 0
    return (
        compare("shoulder-projected-length", "mm", lengths, 1e-12),
        compare("shoulder-slope", "ratio", slopes, 1e-12),
        compare("shoulder-curvature", "1/mm", curvatures, 1e-12),
    )


def compare_arcs():
    profile = read(ROOT / "phone-profiles/apple.iphone16/1.0.0.json")
    platform = profile["cameraPlatforms"][0]
    first, second = platform["lenses"]
    flash = platform["flashes"][0]
    v51 = SimpleNamespace(CAMERA_X=first["center"]["x"], CAMERA_Y1=first["center"]["y"],
                          CAMERA_Y2=second["center"]["y"], FLASH_X=flash["center"]["x"], FLASH_Y=flash["center"]["y"])
    source = extract(ROOT / "tools/analyze_camera_frame_v61.py", {"Arc", "Line", "angle", "unified_outline"}, v51=v51)
    report = read(ROOT / "analysis/V6_1_unified_camera_geometry.json")["lower_throat_study"]
    radius, coordinates, tangents = [], [], []
    for offset in (0, report["radial_wall_mm"] + report["fit_per_side_mm"]):
        outline = source["unified_outline"](report["camera_cap_radius_mm_without_wall"],
                                           report["flash_lobe_radius_mm_without_wall"],
                                           report["concave_free_r_mm"], offset=offset)
        for arc in (arc for arc in outline if isinstance(arc, source["Arc"])):
            sweep = arc.end - arc.start
            recovered = CircularArc.through(*(Point2D(*arc.point(arc.start + t*sweep)) for t in (0, .5, 1)))
            radius.append((arc.radius, recovered.radius))
            for t in (0, .125, .5, .875, 1):
                angle = arc.start + t*sweep
                coordinates.extend(zip(arc.point(angle), recovered.point(t).coords))
                tangents.extend(zip(arc.tangent(angle), recovered.tangent(t).coords))
    return (
        compare("arc-recovered-radius", "mm", radius, 1e-10),
        compare("arc-position", "mm", coordinates, 1e-10),
        compare("arc-tangent", "ratio", tangents, 1e-10),
    )


def de_casteljau_reference(poles):
    # Exact midpoint construction from tools/analyze_camera_frame_v64.py.
    def mid(a, b):
        return tuple((x+y)/2 for x, y in zip(a, b))

    a, b, c = (mid(p, q) for p, q in zip(poles, poles[1:]))
    d, e = mid(a, b), mid(b, c)
    f = mid(d, e)
    return (poles[0], a, d, f), (f, e, c, poles[-1])


def compare_sweep(raw, profile, report):
    legacy = runpy.run_path(str(V64 / "specs.py"))
    target = extract(V64 / "FusionIPhone16CaseV64.py", {"pt"},
                     core=SimpleNamespace(Point3D=SimpleNamespace(create=lambda *xyz: xyz)))["pt"]
    base, normals, crest = (raw[key] for key in ("base", "normals", "crest"))
    coords = []
    for (x, y), z, point in zip(base, crest, profile.section("crest").points, strict=True):
        coords.extend(zip(target(x, y, z), convert_coordinates(point, Unit.MM, Unit.CM).coords))

    common = runpy.run_path(str(V51 / "specs.py"))["DEFAULTS"]
    air, back = common["rearAirGap"], common["backThickness"]
    geometry = report["frame_dimensions_mm"]
    wall, fit, capture, bevel = (geometry[key] for key in ("wall", "fit", "capture", "bevel"))
    skin = air + back + geometry["adhesive"] + geometry["leather"]
    lower, upper = air - geometry["axial_play"]/2, skin + geometry["axial_play"]/2
    flange, drop = wall + fit + capture, geometry["lower_flange"]
    layout = ((0, lower-drop), (0, skin), (bevel, crest), (bevel+wall+.045, crest),
              (flange, upper), (wall, upper), (wall, lower), (flange, lower), (flange, lower-drop))
    old_rings = legacy["frame_rings"](base, normals, crest, air, back)
    station_checks = []
    for (distance, elevation), expected in zip(layout, old_rings, strict=True):
        z = [-value for value in elevation] if isinstance(elevation, list) else -elevation
        actual = normal_offset_section(profile.stations, "witness", distance, anchor_z_mm=z)
        for (x, y, depth), point in zip(expected, actual.points, strict=True):
            station_checks.extend(zip((x, y, -depth), point.coords))

    spline = profile.periodic_spline("crest")
    legacy_poles = [(x, y, -z) for (x, y), z in zip(base, crest, strict=True)]
    poles, split_poles, patch_poles, knots, joints = [], [], [], [], []
    join_positions, join_angles, join_curvatures = [], [], []
    for index in range(len(legacy_poles)):
        expected = legacy["periodic_span"](legacy_poles, index)
        actual = spline.span(index)
        for px, point in zip(expected, actual.control_points, strict=True):
            poles.extend(zip(px, point.coords))
        direct, new = (expected,), (actual,)
        for _ in range(4):
            direct = tuple(child for span in direct for child in de_casteljau_reference(span))
            new = tuple(child for span in new for child in span.split())
        for legacy_span, span in zip(direct, new, strict=True):
            for coords_old, point in zip(legacy_span, span.control_points, strict=True):
                split_poles.extend(zip(coords_old, point.coords))
        match = continuity_at_join(actual, spline.span(index + 1))
        joints.append((True, match.g2))
        join_positions.append((0.0, match.gap_mm))
        join_angles.append((0.0, match.angle_rad))
        join_curvatures.append((0.0, match.curvature_gap_per_mm))
    for (legacy_controls, legacy_knots), patch in zip(
        legacy["spline_patches"](legacy_poles, 9), spline.patches(9), strict=True
    ):
        for control, point in zip(legacy_controls, patch.control_points, strict=True):
            patch_poles.extend(zip(control, point.coords))
        knots.extend(zip(legacy_knots, patch.knots, strict=True))
    return (
        compare("integration-coordinates", "cm", coords, 1e-12),
        compare("spatial-section-rings", "mm", station_checks, 1e-12),
        compare("periodic-cubic-span", "mm", poles, 1e-12),
        compare("cubic-subdivision", "mm", split_poles, 1e-12),
        compare("clamped-patch-poles", "mm", patch_poles, 1e-12),
        compare("clamped-patch-knots", "ratio", knots, 0),
        compare("periodic-g2-joins", "bool", joints, 0),
        compare("periodic-join-position", "mm", join_positions, 1e-8),
        compare("periodic-join-angle", "rad", join_angles, 1e-7),
        compare("periodic-join-curvature", "1/mm", join_curvatures, 1e-8),
    )


def compare_camera_envelopes(profile, report):
    geometry, measures = report["frame_dimensions_mm"], report["measured"]
    wall, fit, bevel = (geometry[key] for key in ("wall", "fit", "bevel"))
    seat = wall + fit
    flange = seat + geometry["capture"]
    bounds, screen = [], []
    for offset in (0, bevel, wall, seat, bevel+wall+.045, flange, flange+geometry["liner_relief"]):
        ring = normal_offset_section(profile.stations, "camera", offset)
        spline = PeriodicCubicSpline(tuple(Point2D(point.x, point.y) for point in ring.points))
        # Match the sampling used by legacy planar_certificates. Exact bounds
        # and analytic simplicity are different questions.
        chords = tuple(spline.span(i).point(t/4) for i in range(len(ring.points)) for t in range(4))
        contour = Contour(tuple(LineSegment(a, b) for a, b in zip(chords, chords[1:] + chords[:1])))
        screen.append((True, not contour.self_intersections().hits))
        if offset in (0, seat):
            dense = (spline.span(i).point(t/16) for i in range(len(ring.points)) for t in range(16))
            box = BoundingBox2D.from_points(dense)
            expected = measures["aperture_envelope" if offset == 0 else "tpu_aperture_envelope"]
            calculated = (box.minimum.x, box.maximum.x, box.minimum.y, box.maximum.y, box.size.x, box.size.y)
            bounds.extend(zip((*expected["x_mm"], *expected["y_mm"], expected["width_mm"], expected["length_mm"]),
                              calculated, strict=True))
    assert measures["ring_offsets_simple"] is True
    return (compare("sampled-camera-envelope", "mm", bounds, 1e-12),
            compare("sampled-ring-simplicity", "bool", screen, 0))


def collect():
    drawing = read(V51 / "drawing_data.json")
    raw = read(V64 / "frame_profile_v64.json")
    audit = read(ROOT / "analysis/V6_4_experimental_geometry.json")
    profile = read_v64_sweep(raw)
    return (*compare_drawing(drawing), *compare_shoulders(), *compare_arcs(),
            *compare_sweep(raw, profile, audit), *compare_camera_envelopes(profile, audit))


if __name__ == "__main__":
    groups = collect()
    print(json.dumps([asdict(case) | {"passed": case.passed} for case in groups], indent=2))
    sys.exit(not all(case.passed for case in groups))
