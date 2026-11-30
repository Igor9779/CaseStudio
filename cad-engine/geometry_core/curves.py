"""Continuous straight, circular and cubic curves with parameter t in [0, 1]."""

from dataclasses import dataclass
import math
from typing import Generic, Self, TypeVar

from .bounds import BoundingBox2D, BoundingBox3D
from .diagnostics import GeometryError
from .tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from .units import finite
from .vectors import Point2D, Point3D, Vector2D, Vector3D

P = TypeVar("P", Point2D, Point3D)
V = Vector2D | Vector3D
_MAX_SEGMENTS = 32_768


def _parameter(value: float) -> float:
    t = finite(value, "curve parameter")
    if not 0 <= t <= 1:
        raise GeometryError("geometry.parameter", "Curve parameter must be in [0, 1].")
    return t


def _error_limit(value: float) -> float:
    error = finite(value, "approximation bound")
    if error <= 0:
        raise GeometryError("curve.approximation", "Approximation bound must be positive.")
    return error


@dataclass(frozen=True, slots=True)
class LengthEstimate:
    value: float
    error_bound: float


class _DifferentialGeometry:
    __slots__ = ()

    def tangent(self, t: float, tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> V:
        return self.derivative(t).normalized(tolerance)

    def left_normal(self, t: float, tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> Vector2D:
        tangent = self.tangent(t, tolerance)
        if not isinstance(tangent, Vector2D):
            raise GeometryError("curve.normalPlane", "Left normal requires a planar curve.")
        return tangent.left_normal()

    def curvature_vector(self, t: float, tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> V:
        velocity = self.derivative(t)
        speed = velocity.length
        tangent = velocity.normalized(tolerance)
        acceleration = self.second_derivative(t)
        if isinstance(tangent, Vector2D):
            normal = tangent.left_normal()
            return normal * ((normal.dot(acceleration) / speed) / speed)
        return ((acceleration - tangent * tangent.dot(acceleration)) / speed) / speed

    def curvature(self, t: float, tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> float:
        """Signed curvature in 2D, magnitude in 3D."""
        vector = self.curvature_vector(t, tolerance)
        if isinstance(vector, Vector2D):
            return vector.dot(self.left_normal(t, tolerance))
        return vector.length

    def principal_normal(self, t: float, tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> V:
        vector = self.curvature_vector(t, tolerance)
        magnitude = vector.length
        if magnitude <= tolerance.curvature_per_mm:
            raise GeometryError("curve.normalUndefined", "Principal normal requires nonzero curvature.")
        return vector / magnitude


@dataclass(frozen=True, slots=True)
class LineSegment(_DifferentialGeometry, Generic[P]):
    start: P
    end: P

    def __post_init__(self):
        if not isinstance(self.start, (Point2D, Point3D)) or type(self.start) is not type(self.end):
            raise GeometryError("curve.dimension", "Line endpoints must share a point dimension.")
        if self.start == self.end:
            raise GeometryError("curve.degenerate", "Line endpoints must differ.")

    def point(self, t: float) -> P:
        return self.start.lerp(self.end, t)

    def derivative(self, t: float) -> V:
        _parameter(t)
        return self.end - self.start

    def second_derivative(self, t: float) -> V:
        return self.derivative(t) * 0

    def reversed(self) -> Self:
        return type(self)(self.end, self.start)

    def approx_length(self, max_error: float = DEFAULT_TOLERANCE.approximation_mm) -> LengthEstimate:
        _error_limit(max_error)
        return LengthEstimate(self.start.distance_to(self.end), 0.0)

    def discretize(self, max_error: float = DEFAULT_TOLERANCE.approximation_mm) -> tuple[P, ...]:
        _error_limit(max_error)
        return self.start, self.end

    def bounds(self) -> BoundingBox2D | BoundingBox3D:
        kind = BoundingBox2D if isinstance(self.start, Point2D) else BoundingBox3D
        return kind.from_points((self.start, self.end))

    def nearest_point(self, point: P, tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> P:
        if type(point) is not type(self.start):
            raise GeometryError("curve.dimension", "Projection requires the same dimension as the line.")
        direction = self.end - self.start
        length = direction.length
        axis = direction.normalized(tolerance)
        projection = (point - self.start).dot(axis)
        return self.point(min(1, max(0, projection / length)))


@dataclass(frozen=True, slots=True)
class CircularArc(_DifferentialGeometry):
    center: Point2D
    radius: float
    start_rad: float
    sweep_rad: float

    def __post_init__(self):
        if not isinstance(self.center, Point2D):
            raise GeometryError("curve.dimension", "Circular arcs require a 2D center.")
        radius, start, sweep = (
            finite(value, name) for value, name in
            ((self.radius, "radius"), (self.start_rad, "angle"), (self.sweep_rad, "sweep"))
        )
        if radius <= 0 or not 0 < abs(sweep) <= math.tau:
            raise GeometryError("curve.degenerate", "Arc needs a positive radius and a nonzero sweep up to one turn.")
        object.__setattr__(self, "radius", radius)
        object.__setattr__(self, "start_rad", start % math.tau)
        object.__setattr__(self, "sweep_rad", sweep)

    @classmethod
    def through(cls, start: Point2D, middle: Point2D, end: Point2D,
                tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> Self:
        if any(not isinstance(point, Point2D) for point in (start, middle, end)):
            raise GeometryError("curve.dimension", "Circular arc points must lie in a 2D plane.")
        u, v = middle - start, end - start
        scale = max(u.length, v.length)
        if scale <= tolerance.geometric_mm:
            raise GeometryError("curve.degenerate", "Circular arc points are coincident.")
        a, b = u / scale, v / scale
        cross = a.cross(b)
        if abs(cross) * scale <= tolerance.geometric_mm:
            raise GeometryError("curve.degenerate", "Circular arc points are collinear or coincident.")
        center = start + (a.left_normal() * b.dot(b) - b.left_normal() * a.dot(a)) * (scale / (2 * cross))

        def angle(point):
            delta = point - center
            return math.atan2(delta.y, delta.x)

        start_angle = angle(start)
        sweep = (angle(end) - start_angle) % math.tau
        if (angle(middle) - start_angle) % math.tau > sweep:
            sweep -= math.tau
        return cls(center, center.distance_to(start), start_angle, sweep)

    def _radial(self, t: float) -> Vector2D:
        t = _parameter(t)
        angle = self.start_rad if t == 1 and self.is_circle else self.start_rad + self.sweep_rad * t
        return Vector2D(math.cos(angle), math.sin(angle))

    @property
    def is_circle(self) -> bool:
        return abs(self.sweep_rad) == math.tau

    @property
    def start(self) -> Point2D:
        return self.point(0)

    @property
    def end(self) -> Point2D:
        return self.point(1)

    def point(self, t: float) -> Point2D:
        return self.center + self._radial(t) * self.radius

    def derivative(self, t: float) -> Vector2D:
        return self._radial(t).left_normal() * (self.radius * self.sweep_rad)

    def second_derivative(self, t: float) -> Vector2D:
        return self._radial(t) * (-self.radius * self.sweep_rad**2)

    def reversed(self) -> Self:
        start = self.start_rad if self.is_circle else self.start_rad + self.sweep_rad
        return type(self)(self.center, self.radius, start, -self.sweep_rad)

    def approx_length(self, max_error: float = DEFAULT_TOLERANCE.approximation_mm) -> LengthEstimate:
        _error_limit(max_error)
        return LengthEstimate(finite(self.radius * abs(self.sweep_rad), "arc length"), 0.0)

    def discretize(self, max_error: float = DEFAULT_TOLERANCE.approximation_mm) -> tuple[Point2D, ...]:
        error = _error_limit(max_error)
        if error < DEFAULT_TOLERANCE.roundoff_mm(*self.center.coords, self.radius):
            raise GeometryError("curve.approximationLimit", "Requested error is below coordinate resolution.")
        step = 4 * math.asin(math.sqrt(min(0.5, (error / self.radius) / 2)))
        if not step or abs(self.sweep_rad) > step * _MAX_SEGMENTS:
            raise GeometryError("curve.approximationLimit", "Arc discretization exceeds the segment limit.")
        count = max(4 if self.is_circle else 1, math.ceil(abs(self.sweep_rad) / step))
        return tuple(self.point(i / count) for i in range(count + 1))

    def bounds(self) -> BoundingBox2D:
        points = [self.start, self.end]
        sign = 1 if self.sweep_rad > 0 else -1
        for i, radial in enumerate((Vector2D(1, 0), Vector2D(0, 1), Vector2D(-1, 0), Vector2D(0, -1))):
            angle = i * (math.pi / 2)
            if self.is_circle or (sign * (angle - self.start_rad)) % math.tau <= abs(self.sweep_rad):
                points.append(self.center + radial * self.radius)
        return BoundingBox2D.from_points(points)


def _extrema(a: float, b: float, c: float) -> tuple[float, ...]:
    # Roots of the quadratic derivative with Bernstein coefficients a, b, c.
    scale = max(abs(a), abs(b), abs(c))
    if scale == 0:
        return ()
    a, b, c = a / scale, b / scale, c / scale
    qa, qb, qc = (a - b) + (c - b), 2 * (b - a), a
    if qa == 0:
        return (-qc / qb,) if qb else ()
    discriminant = qb * qb - 4 * qa * qc
    if discriminant < 0:
        return ()
    difference = -0.5 * (qb + math.copysign(math.sqrt(discriminant), qb))
    if difference == 0:
        return (0.0,)
    return difference / qa, qc / difference


@dataclass(frozen=True, slots=True)
class CubicBezier(_DifferentialGeometry, Generic[P]):
    start: P
    control1: P
    control2: P
    end: P

    def __post_init__(self):
        if not isinstance(self.start, (Point2D, Point3D)) or any(
            type(point) is not type(self.start) for point in self.control_points
        ):
            raise GeometryError("curve.dimension", "Bézier poles must share a point dimension.")
        if all(point == self.start for point in self.control_points):
            raise GeometryError("curve.degenerate", "A constant Bézier has no geometric extent.")

    @property
    def control_points(self) -> tuple[P, P, P, P]:
        return self.start, self.control1, self.control2, self.end

    def _triangle(self, t):
        a, b, c, d = self.control_points
        left, middle, right = a.lerp(b, t), b.lerp(c, t), c.lerp(d, t)
        lower, upper = left.lerp(middle, t), middle.lerp(right, t)
        return left, right, lower, upper, lower.lerp(upper, t)

    def point(self, t: float) -> P:
        return self._triangle(_parameter(t))[-1]

    def _polygon_edges(self) -> tuple[V, V, V]:
        a, b, c, d = self.control_points
        return b - a, c - b, d - c

    def derivative(self, t: float) -> V:
        t = _parameter(t)
        a, b, c = self._polygon_edges()
        u = 1 - t
        return (a * (u * u) + b * (2 * u * t) + c * (t * t)) * 3

    def second_derivative(self, t: float) -> V:
        t = _parameter(t)
        a, b, c = self._polygon_edges()
        return ((b - a) * (1 - t) + (c - b) * t) * 6

    def split(self, t: float = 0.5) -> tuple[Self, Self]:
        t = _parameter(t)
        if t in (0, 1):
            raise GeometryError("geometry.parameter", "A split requires an interior parameter.")
        left, right, lower, upper, midpoint = self._triangle(t)
        return type(self)(self.start, left, lower, midpoint), type(self)(midpoint, upper, right, self.end)

    def reversed(self) -> Self:
        return type(self)(*reversed(self.control_points))

    def bounds(self) -> BoundingBox2D | BoundingBox3D:
        points = [self.start, self.end]
        for coefficients in zip(*(value.coords for value in self._polygon_edges())):
            points.extend(self.point(root) for root in _extrema(*coefficients) if 0 < root < 1)
        kind = BoundingBox2D if isinstance(self.start, Point2D) else BoundingBox3D
        return kind.from_points(points)

    def _halves(self):
        try:
            return self.split()
        except GeometryError as error:
            if error.diagnostic.code != "curve.degenerate":
                raise
            raise GeometryError("curve.approximationLimit", "Subdivision exhausted coordinate resolution.") from error

    def discretize(self, max_error: float = DEFAULT_TOLERANCE.approximation_mm) -> tuple[P, ...]:
        limit = _error_limit(max_error)
        if limit < DEFAULT_TOLERANCE.roundoff_mm(*(c for p in self.control_points for c in p.coords)):
            raise GeometryError("curve.approximationLimit", "Requested error is below coordinate resolution.")
        output = [self.start]
        pending = [self]
        while pending:
            segment = pending.pop()
            a, b, c, d = segment.control_points
            # Represent the chord in the same cubic basis. The control
            # differences bound distance at every matching parameter.
            if max(b.distance_to(a.lerp(d, 1 / 3)), c.distance_to(a.lerp(d, 2 / 3))) <= limit:
                output.append(d)
            elif len(output) + len(pending) >= _MAX_SEGMENTS:
                raise GeometryError("curve.approximationLimit", "Bézier discretization exceeds the segment limit.")
            else:
                left, right = segment._halves()
                pending.extend((right, left))
        return tuple(output)

    def approx_length(self, max_error: float = DEFAULT_TOLERANCE.approximation_mm) -> LengthEstimate:
        limit = _error_limit(max_error)
        # Work relative to the first pole so splitting consumes the precision
        # of the shape, rather than that of a distant coordinate origin.
        local = type(self)(*(type(point)(*(point - self.start).coords) for point in self.control_points))
        if limit < DEFAULT_TOLERANCE.roundoff_mm(*(c for p in local.control_points for c in p.coords)):
            raise GeometryError("curve.approximationLimit", "Requested length error is below resolution.")
        pending = [(local, limit)]
        lengths, errors = [], []
        while pending:
            segment, budget = pending.pop()
            a, b, c, d = segment.control_points
            chord = a.distance_to(d)
            polygon = math.fsum((a.distance_to(b), b.distance_to(c), c.distance_to(d)))
            gap = max(0.0, polygon - chord)
            if gap / 2 <= budget:
                lengths.append(chord + gap / 2)
                errors.append(gap / 2)
            elif len(lengths) + len(pending) >= _MAX_SEGMENTS - 1:
                raise GeometryError("curve.approximationLimit", "Bézier length exceeds the subdivision limit.")
            else:
                left, right = segment._halves()
                pending.extend(((right, budget / 2), (left, budget / 2)))
        return LengthEstimate(math.fsum(lengths), math.fsum(errors))


@dataclass(frozen=True, slots=True)
class Continuity:
    gap_mm: float
    angle_rad: float | None
    curvature_gap_per_mm: float | None
    g0: bool
    g1: bool
    g2: bool


def continuity_at_join(previous: LineSegment | CircularArc | CubicBezier,
                       following: LineSegment | CircularArc | CubicBezier,
                       tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> Continuity:
    gap = previous.end.distance_to(following.start)
    g0 = gap <= tolerance.geometric_mm
    try:
        a, b = previous.tangent(1, tolerance), following.tangent(0, tolerance)
    except GeometryError as error:
        if error.diagnostic.code != "geometry.zeroVector":
            raise
        return Continuity(gap, None, None, g0, False, False)
    angle = abs(a.angle_to(b, tolerance))
    bend = (previous.curvature_vector(1, tolerance) - following.curvature_vector(0, tolerance)).length
    g1 = g0 and angle <= tolerance.angular_rad
    return Continuity(gap, angle, bend, g0, g1, g1 and bend <= tolerance.curvature_per_mm)
