"""Exact cubic Bézier spans and clamped patches of a uniform periodic spline."""

from dataclasses import dataclass
from typing import Generic

from .curves import CubicBezier, P
from .diagnostics import GeometryError
from .vectors import Point2D, Point3D


@dataclass(frozen=True, slots=True)
class SplinePatch(Generic[P]):
    control_points: tuple[P, ...]
    knots: tuple[float, ...]


@dataclass(frozen=True, slots=True)
class PeriodicCubicSpline(Generic[P]):
    poles: tuple[P, ...]

    def __post_init__(self):
        poles = tuple(self.poles)
        if len(poles) < 4:
            raise GeometryError("spline.poleCount", "A periodic cubic needs at least four control points.")
        if not isinstance(poles[0], (Point2D, Point3D)) or any(type(p) is not type(poles[0]) for p in poles):
            raise GeometryError("spline.dimension", "Spline poles must share one dimension.")
        object.__setattr__(self, "poles", poles)

    def span(self, index: int) -> CubicBezier[P]:
        if type(index) is not int:
            raise GeometryError("spline.index", "Cubic span index must be an integer.")
        a, b, c, d = (self.poles[i % len(self.poles)] for i in range(index - 1, index + 3))
        return CubicBezier(
            b.lerp(a, 1 / 5).lerp(c, 1 / 6),
            b.lerp(c, 1 / 3),
            b.lerp(c, 2 / 3),
            c.lerp(b, 1 / 5).lerp(d, 1 / 6),
        )

    def patches(self, spans_per_patch: int) -> tuple[SplinePatch[P], ...]:
        if type(spans_per_patch) is not int or spans_per_patch <= 0:
            raise GeometryError("spline.patchSize", "Patch size must be a positive integer.")
        patches = []
        for start in range(0, len(self.poles), spans_per_patch):
            stop = min(start + spans_per_patch, len(self.poles))
            count = stop - start
            poles = list(self.span(start).control_points)
            for i in range(start + 1, stop):
                poles.extend(self.span(i).control_points[1:])
            knots = (0.0,) * 4 + tuple(float(i) for i in range(1, count) for _ in range(3)) + (float(count),) * 4
            patches.append(SplinePatch(tuple(poles), knots))
        return tuple(patches)
