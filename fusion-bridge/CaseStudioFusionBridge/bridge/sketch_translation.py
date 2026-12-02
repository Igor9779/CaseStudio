"""Compile GeometryPlan curves with the existing core in the project Python."""

from math import pi, sin

from case_geometry.parallel import ConvexProfile
from geometry_core import CircularArc, Contour, CubicBezier, LineSegment, Point2D
from geometry_core.offsets import offset_point

from .native_plan import SKETCH_TRANSFER_MM
from .operations import GraphError


def primitive(data):
    def point(p):
        return Point2D(p["x"], p["y"])

    if data["kind"] == "line":
        return LineSegment(point(data["start"]), point(data["end"]))
    if data["kind"] == "arc":
        return CircularArc(point(data["center"]), data["radiusMm"], data["startRad"], data["sweepRad"])
    if data["kind"] == "cubicBezier":
        return CubicBezier(*(point(p) for p in data["controlPoints"]))
    raise GraphError(f"Unsupported base-body planar curve {data['kind']}.")


def translate(segment):
    if isinstance(segment, LineSegment):
        return {"kind": "line", "points": [segment.start.coords, segment.end.coords]}
    if isinstance(segment, CircularArc):
        return {"kind": "arc", "points": [segment.point(t).coords for t in (0., .5, 1.)]}
    return {"kind": "cubicBezier", "points": [p.coords for p in segment.control_points]}


def cubic_offset(span, d):
    def end(t):
        point = offset_point(span.point(t), -span.left_normal(t), d)
        velocity = span.derivative(t) * (1 + d * span.curvature(t))
        return point, velocity / 3

    a, da = end(0)
    b, db = end(1)
    return CubicBezier(a, a + da, b - db, b)


def chord_distance(point, a, b):
    chord = b - a
    t = max(0., min(1., (point - a).dot(chord) / chord.dot(chord)))
    return point.distance_to(a + chord * t)


def chord_bound(source, approx, d, budget, depth=0):
    """Certify both paths via their chords and the convex tangent cone."""
    ta, tb = source.tangent(0), source.tangent(1)
    turn = abs(ta.angle_to(tb))
    control = source.control_points
    upper = sum(a.distance_to(b) for a, b in zip(control, control[1:])) + abs(d) * turn
    source_error = upper * sin(min(turn, pi / 2)) / 2
    a = offset_point(source.start, -ta.left_normal(), d)
    b = offset_point(source.end, -tb.left_normal(), d)
    gap = max(a.distance_to(approx.start), b.distance_to(approx.end))
    if gap > budget:
        return float("inf")
    error = source_error + gap + max(
        chord_distance(p, approx.start, approx.end) for p in approx.control_points[1:3]
    )
    if error <= budget or depth == 7:
        return error
    return max(chord_bound(s, c, d, budget, depth + 1) for s, c in zip(source.split(), approx.split()))


def corresponding_cubics(span, distances, budget, depth=0):
    candidates = [span if d == 0 else cubic_offset(span, d) for d in distances]
    bounds = [0. if d == 0 else chord_bound(span, c, d, budget) for d, c in zip(distances, candidates)]
    if max(bounds) <= budget:
        return [([candidate], bound) for candidate, bound in zip(candidates, bounds)]
    if depth >= 8:
        raise GraphError("Cannot certify a cubic normal offset within the sketch approximation budget.")
    left, right = [corresponding_cubics(s, distances, budget, depth + 1) for s in span.split()]
    return [(a + b, max(e1, e2)) for (a, e1), (b, e2) in zip(left, right)]


def prepare_sketches(spec):
    contour = spec["outline"]
    if not contour["closed"]:
        raise GraphError("Phone outline must be closed.")
    profile = ConvexProfile.certify(Contour(tuple(primitive(row) for row in contour["segments"])))
    source_bounds = profile.source.bounds()
    spec["phoneBounds"] = [p.coords for p in (source_bounds.minimum, source_bounds.maximum)]
    distances = tuple(dict.fromkeys(row["offset"] for row in spec["slices"].values()))
    parallels = [profile.offset(d) for d in distances]
    budget = profile.source.tolerance.approximation_mm - SKETCH_TRANSFER_MM
    segments = [[] for _ in distances]
    errors = [0. for _ in distances]
    for i, span in enumerate(profile.source.segments):
        if isinstance(span, CubicBezier):
            for j, (pieces, bound) in enumerate(corresponding_cubics(span, distances, budget)):
                segments[j].extend(pieces)
                errors[j] = max(errors[j], bound)
        else:
            for j, (d, parallel) in enumerate(zip(distances, parallels)):
                result = (LineSegment(parallel.point(i, 0), parallel.point(i, 1))
                          if isinstance(span, LineSegment) else
                          CircularArc(span.center, span.radius + d, span.start_rad, span.sweep_rad))
                segments[j].append(result)

    profiles = {}
    for d, pieces, error in zip(distances, segments, errors):
        path = Contour(tuple(pieces))
        area = path.signed_area()
        if area <= 0 or path.self_intersections().hits:
            raise GraphError("Translated section changed orientation or intersects itself.")
        profiles[d] = {"curves": [translate(piece) for piece in pieces],
                       "area": area, "offsetBoundMm": error}

    for section in spec["slices"].values():
        section.update(profiles[section["offset"]])
    del spec["outline"]
    return spec
