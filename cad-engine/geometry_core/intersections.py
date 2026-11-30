"""Planar segment intersections and proximity within a length tolerance."""

from dataclasses import dataclass
from enum import Enum

from .curves import LineSegment
from .diagnostics import GeometryError
from .tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from .vectors import Point2D


class IntersectionKind(Enum):
    NONE = "none"
    CROSSING = "crossing"
    TOUCH = "touch"
    OVERLAP = "overlap"


@dataclass(frozen=True, slots=True)
class SegmentIntersection:
    kind: IntersectionKind
    points: tuple[Point2D, ...] = ()


_NONE = SegmentIntersection(IntersectionKind.NONE)


def intersect_segments(first: LineSegment[Point2D], second: LineSegment[Point2D],
                       tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> SegmentIntersection:
    if not isinstance(first.start, Point2D) or not isinstance(second.start, Point2D):
        raise GeometryError("intersection.dimension", "Segment intersection requires a 2D plane.")
    a, b, c, d = first.start, first.end, second.start, second.end
    ab, cd = b - a, d - c
    length_a, length_b = ab.length, cd.length
    u, v = ab.normalized(tolerance), cd.normalized(tolerance)
    eps = tolerance.intersection_mm
    q = c - a
    determinant = u.cross(v)

    if abs(determinant) <= tolerance.floating_relative and max(
        abs(u.cross(q)), abs(u.cross(d - a)), abs(v.cross(a - c)), abs(v.cross(b - c))
    ) <= eps:
        left, right = sorted((u.dot(q), u.dot(d - a)))
        lo, hi = max(0.0, left), min(length_a, right)
        if lo > hi + eps:
            return _NONE
        lo = min(length_a, lo)
        if hi - lo <= eps:
            t = min(length_a, max(0, (lo + hi) / 2))
            return SegmentIntersection(IntersectionKind.TOUCH, (a + u * t,))
        return SegmentIntersection(IntersectionKind.OVERLAP, (a + u * lo, a + u * hi))

    if determinant:
        s, t = q.cross(v) / determinant, q.cross(u) / determinant
        if -eps <= s <= length_a + eps and -eps <= t <= length_b + eps:
            crossing = eps < s < length_a - eps and eps < t < length_b - eps
            return SegmentIntersection(
                IntersectionKind.CROSSING if crossing else IntersectionKind.TOUCH,
                (a + u * min(length_a, max(0.0, s)),),
            )

    # Disjoint supporting segments can approach within tolerance only at
    # an endpoint of at least one of the two segments.
    for p, other in ((a, second), (b, second), (c, first), (d, first)):
        if p.distance_to(other.nearest_point(p, tolerance)) <= eps:
            return SegmentIntersection(IntersectionKind.TOUCH, (p,))
    return _NONE
