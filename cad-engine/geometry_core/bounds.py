"""Axis-aligned, inclusive bounds in canonical coordinates."""

from dataclasses import dataclass
from collections.abc import Iterable
from typing import Self

from .diagnostics import GeometryError
from .vectors import Point2D, Point3D


class _BoundingBox:
    __slots__ = ()
    _point_type: type[Point2D | Point3D]

    def __post_init__(self):
        if not all(isinstance(point, self._point_type) for point in (self.minimum, self.maximum)):
            raise GeometryError("bounds.dimension", "Bounds require points of matching dimensions.")
        if any(a > b for a, b in zip(self.minimum.coords, self.maximum.coords)):
            raise GeometryError("bounds.order", "A lower bound exceeds the upper bound.")

    @classmethod
    def from_points(cls, points: Iterable[Point2D | Point3D]) -> Self:
        iterator = iter(points)
        first = next(iterator, None)
        if first is None:
            raise GeometryError("bounds.empty", "At least one point is required.")
        if not isinstance(first, cls._point_type):
            raise GeometryError("bounds.dimension", "Unexpected point dimension.")
        lows, highs = list(first.coords), list(first.coords)
        for point in iterator:
            if not isinstance(point, cls._point_type):
                raise GeometryError("bounds.dimension", "Unexpected point dimension.")
            for i, value in enumerate(point.coords):
                lows[i], highs[i] = min(lows[i], value), max(highs[i], value)
        return cls(cls._point_type(*lows), cls._point_type(*highs))

    @property
    def size(self):
        return self.maximum - self.minimum

    def contains(self, point: Point2D | Point3D) -> bool:
        return isinstance(point, self._point_type) and all(
            low <= value <= high
            for low, value, high in zip(self.minimum.coords, point.coords, self.maximum.coords)
        )


@dataclass(frozen=True, slots=True)
class BoundingBox2D(_BoundingBox):
    minimum: Point2D
    maximum: Point2D
    _point_type = Point2D


@dataclass(frozen=True, slots=True)
class BoundingBox3D(_BoundingBox):
    minimum: Point3D
    maximum: Point3D
    _point_type = Point3D
