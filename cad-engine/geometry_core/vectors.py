"""Immutable points and vectors. Arithmetic distinguishes positions from directions."""

from dataclasses import dataclass, fields
import math
from typing import Self

from .diagnostics import GeometryError
from .tolerance import DEFAULT_TOLERANCE, TolerancePolicy
from .units import finite


class _Coordinates:
    __slots__ = ()

    def __post_init__(self):
        for field in fields(self):
            object.__setattr__(self, field.name, finite(getattr(self, field.name), field.name))

    @property
    def coords(self) -> tuple[float, ...]:
        return tuple(getattr(self, field.name) for field in fields(self))


class _Vector(_Coordinates):
    __slots__ = ()

    def __add__(self, other: Self) -> Self:
        if type(other) is not type(self):
            return NotImplemented
        return type(self)(*(a + b for a, b in zip(self.coords, other.coords)))

    def __sub__(self, other: Self) -> Self:
        if type(other) is not type(self):
            return NotImplemented
        return type(self)(*(a - b for a, b in zip(self.coords, other.coords)))

    def __mul__(self, scalar: float) -> Self:
        factor = finite(scalar, "scale")
        return type(self)(*(value * factor for value in self.coords))

    __rmul__ = __mul__

    def __truediv__(self, scalar: float) -> Self:
        divisor = finite(scalar, "divisor")
        if divisor == 0:
            raise GeometryError("number.zeroDivisor", "Cannot divide a vector by zero.")
        return type(self)(*(value / divisor for value in self.coords))

    def __neg__(self) -> Self:
        return self * -1

    def dot(self, other: Self) -> float:
        if type(other) is not type(self):
            raise GeometryError("geometry.dimension", "Dot product requires matching dimensions.")
        try:
            result = math.fsum(a * b for a, b in zip(self.coords, other.coords))
        except (ValueError, OverflowError) as error:
            raise GeometryError("number.nonFinite", "Dot product exceeds binary64.") from error
        return finite(result, "dot product")

    @property
    def length(self) -> float:
        return finite(math.hypot(*self.coords), "vector length")

    def normalized(self, tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> Self:
        length = self.length
        if length <= tolerance.geometric_mm:
            raise GeometryError("geometry.zeroVector", "Direction is undefined for a short vector.")
        return self / length


class _Point(_Coordinates):
    __slots__ = ()
    _vector_type: type[_Vector]

    def __add__(self, vector: _Vector) -> Self:
        if type(vector) is not self._vector_type:
            return NotImplemented
        return type(self)(*(a + b for a, b in zip(self.coords, vector.coords)))

    def __sub__(self, other):
        if type(other) is type(self):
            return self._vector_type(*(a - b for a, b in zip(self.coords, other.coords)))
        if type(other) is self._vector_type:
            return self + -other
        return NotImplemented

    def distance_to(self, other: Self) -> float:
        if type(other) is not type(self):
            raise GeometryError("geometry.dimension", "Distance requires matching dimensions.")
        return finite(math.dist(self.coords, other.coords), "distance")

    def lerp(self, other: Self, fraction: float) -> Self:
        if type(other) is not type(self):
            raise GeometryError("geometry.dimension", "Interpolation requires matching dimensions.")
        t = finite(fraction, "fraction")
        if not 0 <= t <= 1:
            raise GeometryError("geometry.parameter", "Interpolation fraction must be in [0, 1].")
        if t in (0, 1):
            return self if t == 0 else other
        # Subtract first near a common origin. The weighted form also handles
        # opposite signs when their difference overflows.
        return type(self)(*(_lerp(a, b, t) for a, b in zip(self.coords, other.coords)))


def _lerp(a: float, b: float, t: float) -> float:
    if (a < 0) == (b < 0):
        return a + t * (b - a)
    return (1 - t) * a + t * b


@dataclass(frozen=True, slots=True)
class Vector2D(_Vector):
    x: float
    y: float

    def cross(self, other: "Vector2D") -> float:
        if not isinstance(other, Vector2D):
            raise GeometryError("geometry.dimension", "2D cross product requires two 2D vectors.")
        return finite(self.x * other.y - self.y * other.x, "cross product")

    def left_normal(self) -> "Vector2D":
        return Vector2D(-self.y, self.x)

    def angle_to(self, other: "Vector2D", tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> float:
        a, b = self.normalized(tolerance), other.normalized(tolerance)
        return math.atan2(a.cross(b), a.dot(b))


@dataclass(frozen=True, slots=True)
class Vector3D(_Vector):
    x: float
    y: float
    z: float

    def cross(self, other: "Vector3D") -> "Vector3D":
        if not isinstance(other, Vector3D):
            raise GeometryError("geometry.dimension", "3D cross product requires two 3D vectors.")
        return Vector3D(
            self.y * other.z - self.z * other.y,
            self.z * other.x - self.x * other.z,
            self.x * other.y - self.y * other.x,
        )

    def angle_to(self, other: "Vector3D", tolerance: TolerancePolicy = DEFAULT_TOLERANCE) -> float:
        a, b = self.normalized(tolerance), other.normalized(tolerance)
        return math.atan2(a.cross(b).length, a.dot(b))


@dataclass(frozen=True, slots=True)
class Point2D(_Point):
    x: float
    y: float
    _vector_type = Vector2D


@dataclass(frozen=True, slots=True)
class Point3D(_Point):
    x: float
    y: float
    z: float
    _vector_type = Vector3D
