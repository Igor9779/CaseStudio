"""Closed planar paths built from lines, circular arcs and cubic curves."""

from dataclasses import dataclass
from enum import Enum
import math

from .bounds import BoundingBox2D
from .curves import CircularArc, CubicBezier, LengthEstimate, LineSegment, _error_limit
from .diagnostics import GeometryError
from .intersections import IntersectionKind, SegmentIntersection, intersect_segments
from .tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from .vectors import Point2D, Vector2D


Curve2D = LineSegment[Point2D] | CircularArc | CubicBezier[Point2D]


class Orientation(Enum):
    COUNTERCLOCKWISE = "counterclockwise"
    CLOCKWISE = "clockwise"


@dataclass(frozen=True, slots=True)
class ContourIntersection:
    segment_indices: tuple[int, int]
    hit: SegmentIntersection
    approximated: bool


@dataclass(frozen=True, slots=True)
class ContourIntersectionScreen:
    hits: tuple[ContourIntersection, ...]
    approximation_mm: float | None


_HALF_ROOT = 0.5 * math.sqrt(3 / 5)
_GAUSS = ((0.5 - _HALF_ROOT, 5 / 18), (0.5, 4 / 9), (0.5 + _HALF_ROOT, 5 / 18))


def _arc_sector_remainder(theta: float) -> float:
    if abs(theta) < 1e-3:
        square = theta * theta
        return theta * square * (1 / 6 - square / 120 + square * square / 5040)
    return theta - math.sin(theta)


def _signed_area_twice(segment: Curve2D, origin: Point2D) -> float:
    a, b = segment.start - origin, segment.end - origin
    if isinstance(segment, LineSegment):
        return a.cross(b)
    if isinstance(segment, CircularArc):
        remainder = segment.radius * _arc_sector_remainder(segment.sweep_rad) * segment.radius
        return a.cross(b) + remainder
    # Translation before integration limits cancellation at a distant datum.
    cubic = CubicBezier(*(Point2D(*(point - origin).coords) for point in segment.control_points))
    zero = Point2D(0, 0)
    return math.fsum(
        weight * (cubic.point(t) - zero).cross(cubic.derivative(t))
        for t, weight in _GAUSS
    )


@dataclass(frozen=True, slots=True)
class Contour:
    segments: tuple[Curve2D, ...]
    tolerance: TolerancePolicy = DEFAULT_TOLERANCE

    def __post_init__(self):
        path = tuple(self.segments)
        if not path:
            raise GeometryError("contour.empty", "A closed contour requires at least one segment.")
        object.__setattr__(self, "segments", path)
        for index, segment in enumerate(path):
            if not isinstance(segment, (LineSegment, CircularArc, CubicBezier)) or not isinstance(
                segment.start, Point2D
            ):
                raise GeometryError("contour.dimension", "Expected a supported planar segment.", (index,))
            threshold = self.tolerance.geometric_mm
            if isinstance(segment, CircularArc):
                extent = min(segment.radius, segment.radius * abs(segment.sweep_rad))
            elif isinstance(segment, CubicBezier):
                extent = max(segment.start.distance_to(point) for point in segment.control_points[1:])
            else:
                extent = segment.start.distance_to(segment.end)
            if extent <= threshold:
                raise GeometryError("contour.degenerate", "A segment is below geometric resolution.", (index,))
        for i, first in enumerate(path):
            j = (i + 1) % len(path)
            if first.end.distance_to(path[j].start) > self.tolerance.geometric_mm:
                raise GeometryError("contour.open", "Segment endpoints do not form a closed path.", (i, j))

    def reversed(self) -> "Contour":
        return Contour(tuple(segment.reversed() for segment in reversed(self.segments)), self.tolerance)

    def bounds(self) -> BoundingBox2D:
        return BoundingBox2D.from_points(
            point for segment in self.segments
            for box in (segment.bounds(),) for point in (box.minimum, box.maximum)
        )

    def signed_area(self) -> float:
        origin = self.segments[0].start
        pieces = []
        for i, segment in enumerate(self.segments):
            next_start = self.segments[(i + 1) % len(self.segments)].start
            pieces.append(_signed_area_twice(segment, origin))
            if segment.end != next_start:
                pieces.append((segment.end - origin).cross(next_start - origin))
        return math.fsum(pieces) / 2

    def orientation(self) -> Orientation:
        area = self.signed_area()
        size = self.bounds().size
        if abs(area) <= self.tolerance.geometric_mm * max(size.x, size.y):
            raise GeometryError("contour.degenerateArea", "Contour has no resolvable signed area.")
        return Orientation.COUNTERCLOCKWISE if area > 0 else Orientation.CLOCKWISE

    def outward_normal(self, segment_index: int, t: float) -> Vector2D:
        if not 0 <= segment_index < len(self.segments):
            raise GeometryError("contour.index", "Contour segment index is out of range.")
        normal = self.segments[segment_index].left_normal(t, self.tolerance)
        return -normal if self.orientation() is Orientation.COUNTERCLOCKWISE else normal

    def perimeter(self, max_error: float | None = None) -> LengthEstimate:
        budget = _error_limit(self.tolerance.approximation_mm if max_error is None else max_error)
        cubics = sum(isinstance(segment, CubicBezier) for segment in self.segments)
        estimate = [segment.approx_length(budget / max(1, cubics)) for segment in self.segments]
        stitches = [
            segment.end.distance_to(self.segments[(i + 1) % len(self.segments)].start)
            for i, segment in enumerate(self.segments)
        ]
        return LengthEstimate(
            math.fsum([estimate.value for estimate in estimate] + stitches),
            math.fsum(part.error_bound for part in estimate),
        )

    def _sample_segments(self, max_error: float | None):
        bound = _error_limit(self.tolerance.approximation_mm if max_error is None else max_error)
        return tuple(segment.discretize(bound) for segment in self.segments)

    def discretize(self, max_error: float | None = None) -> tuple[Point2D, ...]:
        """Closed polyline, including explicit stitches at accepted numerical gaps."""
        samples = self._sample_segments(max_error)
        points = [samples[0][0]]
        for chunk in samples:
            if points[-1] != chunk[0]:
                points.append(chunk[0])
            points.extend(chunk[1:])
        if points[-1] != points[0]:
            points.append(points[0])
        return tuple(points)

    def self_intersections(self, max_error: float | None = None) -> ContourIntersectionScreen:
        """Screen the discretization and retain the approximation status even with no hits."""
        bound = self.tolerance.approximation_mm if max_error is None else max_error
        samples = self._sample_segments(bound)
        edges = []
        for i, chunk in enumerate(samples):
            for a, b in zip(chunk, chunk[1:]):
                if a.distance_to(b) <= self.tolerance.geometric_mm:
                    raise GeometryError("contour.unresolvedEdge", "A sampled chord is too short.", (i,))
                edges.append((i, LineSegment(a, b)))
        # Broad phase on X. A shared endpoint is normal only for consecutive
        # chords. Collinear backtracking by consecutive chords is still a hit.
        sweep = sorted((min(edge.start.x, edge.end.x), index, max(edge.start.x, edge.end.x))
                       for index, (_, edge) in enumerate(edges))
        active = []
        hits = []
        eps = self.tolerance.intersection_mm
        for lo, i, hi in sweep:
            active = [(end, j) for end, j in active if end + eps >= lo]
            source_i, current = edges[i]
            for _, j in active:
                source_j, prior = edges[j]
                ymin = max(min(current.start.y, current.end.y), min(prior.start.y, prior.end.y))
                ymax = min(max(current.start.y, current.end.y), max(prior.start.y, prior.end.y))
                if ymin > ymax + eps:
                    continue
                hit = intersect_segments(current, prior, self.tolerance)
                cyclic_distance = abs(i - j)
                if hit.kind is IntersectionKind.NONE:
                    continue
                if hit.kind is IntersectionKind.TOUCH and cyclic_distance in (1, len(edges) - 1):
                    earlier, later = (edges[min(i, j)][1], edges[max(i, j)][1])
                    if cyclic_distance != 1:
                        earlier, later = later, earlier
                    if any(earlier.end.distance_to(point) <= eps + self.tolerance.geometric_mm
                           and later.start.distance_to(point) <= eps + self.tolerance.geometric_mm
                           for point in hit.points):
                        continue
                key = tuple(sorted((source_i, source_j)))
                approx = any(not isinstance(self.segments[k], LineSegment) for k in key)
                hits.append(ContourIntersection(key, hit, approx))
            active.append((hi, i))
        approximate = any(not isinstance(segment, LineSegment) for segment in self.segments)
        return ContourIntersectionScreen(tuple(hits), bound if approximate else None)
