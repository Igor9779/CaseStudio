"""Regular parallel curves of a simple convex C1 profile, in millimeters."""

from dataclasses import dataclass
import math

from geometry_core import (
    BoundingBox2D, CircularArc, Contour, CubicBezier, GeometryError,
    LineSegment, Orientation, Point2D, continuity_at_join, offset_point,
)
from geometry_core.units import finite


def _joins(contour):
    return zip(contour.segments, contour.segments[1:] + contour.segments[:1])


def _span_certificate(segment, tolerance):
    """Bound positive curvature by Bernstein coefficients and a speed projection."""
    if isinstance(segment, LineSegment):
        return 0.
    if isinstance(segment, CircularArc):
        if segment.sweep_rad <= 0 or segment.sweep_rad > math.pi/2 + tolerance.angular_rad:
            raise GeometryError("offset.arc", "Convex profile needs positive arcs split at extrema.")
        return 1 / segment.radius
    edges = tuple(b-a for a, b in zip(segment.control_points, segment.control_points[1:]))
    a, b, c = edges
    axis = (segment.end-segment.start).normalized(tolerance)
    speed_lower = min(edge.dot(axis) for edge in edges)
    if speed_lower <= tolerance.geometric_mm:
        raise GeometryError("offset.speed", "Cannot certify nonzero speed on cubic span.")
    coefficients = (2*a.cross(b), a.cross(c), 2*b.cross(c))
    rounding = tolerance.floating_relative * max(edge.length for edge in edges)**2
    if min(coefficients) < -rounding:
        raise GeometryError("offset.convexity", "Cannot certify nonnegative curvature on cubic span.")
    for axis_values in zip(*(edge.coords for edge in edges)):
        if min(axis_values) < -tolerance.geometric_mm and max(axis_values) > tolerance.geometric_mm:
            raise GeometryError("offset.monotonic", "Split the cubic at axis extrema before planning.")
    return max(0., *coefficients)/(3*speed_lower**3)


@dataclass(frozen=True, slots=True)
class ConvexProfile:
    source: Contour
    maximum_curvature: float

    @classmethod
    def certify(cls, contour: Contour):
        tolerance = contour.tolerance
        if contour.orientation() is Orientation.CLOCKWISE:
            contour = contour.reversed()
        if contour.self_intersections().hits:
            raise GeometryError("body.selfIntersection", "Phone outline intersects itself.")
        for a, b in _joins(contour):
            if not continuity_at_join(a, b, tolerance).g1:
                raise GeometryError("offset.continuity", "The body normal offset requires G1 joins.")
        turns = []
        limits = []
        for segment in contour.segments:
            limits.append(_span_certificate(segment, tolerance))
            turn = segment.tangent(0, tolerance).angle_to(segment.tangent(1, tolerance), tolerance)
            if not -tolerance.angular_rad <= turn <= math.pi/2 + tolerance.angular_rad:
                raise GeometryError("offset.turn", "An outline span has unsupported tangent rotation.")
            if isinstance(segment, CircularArc):
                bounds = segment.bounds()
                ends = BoundingBox2D.from_points((segment.start, segment.end))
                if bounds.minimum.distance_to(ends.minimum) > tolerance.geometric_mm or (
                    bounds.maximum.distance_to(ends.maximum) > tolerance.geometric_mm
                ):
                    raise GeometryError("offset.monotonic", "Split the arc at axis extrema before planning.")
            turns.append(turn)
        if abs(math.fsum(turns)-math.tau) > tolerance.angular_rad:
            raise GeometryError("offset.winding", "Expected one complete forward turn of the tangent.")
        return cls(contour, max(limits))

    def offset(self, distance: float):
        distance = finite(distance, "normal distance")
        factor = 1 + min(0., distance)*self.maximum_curvature
        if factor <= self.source.tolerance.floating_relative:
            raise GeometryError("offset.curvature", "Inward offset reaches a certified curvature limit.")
        result = ParallelContour(self, distance, factor)
        if min(result.bounds().size.coords) <= self.source.tolerance.geometric_mm:
            raise GeometryError("offset.collapsed", "Offset has no positive planar extent.")
        return result


@dataclass(frozen=True, slots=True)
class ParallelContour:
    profile: ConvexProfile
    distance: float
    minimum_speed_factor: float

    def point(self, segment_index: int, t: float) -> Point2D:
        segment = self.profile.source.segments[segment_index]
        return offset_point(segment.point(t), -segment.left_normal(t, self.profile.source.tolerance), self.distance)

    def bounds(self):
        bounds = self.profile.source.bounds()
        d = self.distance
        return BoundingBox2D(Point2D(bounds.minimum.x-d, bounds.minimum.y-d),
                             Point2D(bounds.maximum.x+d, bounds.maximum.y+d))

    def lower_edge_y(self, x: float) -> float:
        """Largest Y at X. Each certified offset span is monotone in X."""
        tolerance = self.profile.source.tolerance.geometric_mm
        hits = []
        for i, _ in enumerate(self.profile.source.segments):
            a, b = self.point(i, 0), self.point(i, 1)
            if not min(a.x, b.x)-tolerance <= x <= max(a.x, b.x)+tolerance:
                continue
            if abs(b.x-a.x) <= tolerance:
                hits.extend((a.y, b.y))
                continue
            l, r = 0., 1.
            for _ in range(48):
                mid = (l+r)/2
                if (self.point(i, mid).x < x) == (a.x < b.x):
                    l = mid
                else:
                    r = mid
            hits.append(self.point(i, (l+r)/2).y)
        if not hits:
            raise GeometryError("offset.station", "Station is outside the certified parallel contour.")
        return max(hits)

    def discretize(self, error: float | None = None) -> tuple[Point2D, ...]:
        tolerance = self.profile.source.tolerance
        bound = tolerance.approximation_mm if error is None else finite(error, "offset approximation")
        resolution = tolerance.roundoff_mm(*self.bounds().minimum.coords, *self.bounds().maximum.coords)
        budget = bound - max(tolerance.geometric_mm, resolution)
        if budget <= 0:
            raise GeometryError("offset.approximation", "Approximation is below coordinate resolution.")
        points = [self.point(0, 0)]
        for i, segment in enumerate(self.profile.source.segments):
            if isinstance(segment, LineSegment):
                points.append(self.point(i, 1))
                continue
            if isinstance(segment, CircularArc):
                arc = CircularArc(segment.center, segment.radius+self.distance,
                                  segment.start_rad, segment.sweep_rad)
                points.extend(arc.discretize(budget)[1:])
                continue
            pending = [(segment, 0)]
            while pending:
                current, level = pending.pop()
                tangent0, tangent1 = current.tangent(0, tolerance), current.tangent(1, tolerance)
                turn = abs(tangent0.angle_to(tangent1, tolerance))
                length = math.fsum(a.distance_to(b) for a, b in
                                   zip(current.control_points, current.control_points[1:]))
                upper = length + abs(self.distance)*turn
                # A monotone tangent cone contains the chord direction.
                # Perpendicular deviation is bounded by half the arc length
                # times the sine of the cone width, from the nearer endpoint.
                if upper * math.sin(min(turn, math.pi/2))/2 <= budget:
                    points.append(offset_point(current.end, -tangent1.left_normal(), self.distance))
                elif level >= 20 or len(points) + len(pending) >= 32768:
                    raise GeometryError("offset.approximation", "Cannot resolve offset within the segment budget.")
                else:
                    left, right = current.split()
                    pending.extend(((right, level+1), (left, level+1)))
        return (*points[:-1], points[0])
