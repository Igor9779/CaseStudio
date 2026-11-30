"""Rigid coordinate changes. A reflection is explicit and preserves lengths."""

from dataclasses import dataclass
from typing import overload
import math

from .diagnostics import GeometryError
from .tolerance import DEFAULT_TOLERANCE
from .units import Unit, angle_radians, convert, length_unit
from .vectors import Point2D, Point3D, Vector3D


@overload
def convert_coordinates(point: Point2D, source: Unit, target: Unit) -> Point2D: ...
@overload
def convert_coordinates(point: Point3D, source: Unit, target: Unit) -> Point3D: ...


def convert_coordinates(point: Point2D | Point3D, source: Unit, target: Unit) -> Point2D | Point3D:
    if not isinstance(point, (Point2D, Point3D)):
        raise GeometryError("transform.dimension", "Expected a 2D or 3D point.")
    length_unit(source)
    length_unit(target)
    return type(point)(*(convert(value, source, target) for value in point.coords))


_X, _Y, _Z = Vector3D(1, 0, 0), Vector3D(0, 1, 0), Vector3D(0, 0, 1)


@dataclass(frozen=True, slots=True)
class CoordinateTransform:
    x_axis: Vector3D = _X
    y_axis: Vector3D = _Y
    z_axis: Vector3D = _Z
    translation: Vector3D = Vector3D(0, 0, 0)

    def __post_init__(self):
        axes = self.axes
        if any(not isinstance(axis, Vector3D) for axis in (*axes, self.translation)):
            raise GeometryError("transform.dimension", "A rigid transform requires 3D vectors.")
        tol = DEFAULT_TOLERANCE.floating_relative
        for i, axis in enumerate(axes):
            if abs(axis.length - 1) > tol or any(abs(axis.dot(other)) > tol for other in axes[:i]):
                raise GeometryError("transform.basis", "Axes must form an orthonormal basis.")

    @property
    def axes(self) -> tuple[Vector3D, Vector3D, Vector3D]:
        return self.x_axis, self.y_axis, self.z_axis

    @classmethod
    def rotation(cls, axis: Vector3D, angle: float, unit: Unit) -> "CoordinateTransform":
        if not isinstance(axis, Vector3D):
            raise GeometryError("transform.dimension", "A rotation axis must be a 3D vector.")
        axis = axis.normalized()
        theta = angle_radians(angle, unit)
        sine, cosine = math.sin(theta), math.cos(theta)

        def rotate(vector):
            return vector * cosine + axis.cross(vector) * sine + axis * (axis.dot(vector) * (1 - cosine))

        return cls(*(rotate(vector) for vector in (_X, _Y, _Z)))

    def vector(self, vector: Vector3D) -> Vector3D:
        if not isinstance(vector, Vector3D):
            raise GeometryError("transform.dimension", "Expected a 3D vector.")
        return self.x_axis * vector.x + self.y_axis * vector.y + self.z_axis * vector.z

    def point(self, point: Point3D) -> Point3D:
        if not isinstance(point, Point3D):
            raise GeometryError("transform.dimension", "Expected a 3D point.")
        position = self.vector(Vector3D(*point.coords)) + self.translation
        return Point3D(*position.coords)

    def then(self, after: "CoordinateTransform") -> "CoordinateTransform":
        return CoordinateTransform(
            *(after.vector(axis) for axis in self.axes),
            translation=after.vector(self.translation) + after.translation,
        )

    def inverse(self) -> "CoordinateTransform":
        inverse_rotation = CoordinateTransform(
            *(Vector3D(*values) for values in zip(*(axis.coords for axis in self.axes)))
        )
        return CoordinateTransform(*inverse_rotation.axes, -inverse_rotation.vector(self.translation))


# Phase 2B datum: a positive legacy outside depth is a negative canonical Z.
REAR_DEPTH_TO_PHONE = CoordinateTransform(z_axis=Vector3D(0, 0, -1))
