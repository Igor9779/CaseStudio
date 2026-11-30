"""Spatial sections with explicit station correspondence and interpolation policy."""

from collections.abc import Sequence
from dataclasses import dataclass
from enum import Enum

from .bounds import BoundingBox3D
from .diagnostics import GeometryError
from .splines import PeriodicCubicSpline
from .tolerance import DEFAULT_TOLERANCE
from .units import finite
from .vectors import Point3D, Vector3D


class CircumferentialLaw(Enum):
    UNDEFINED = "undefined"
    PERIODIC_UNIFORM_CUBIC = "periodicUniformCubic"


@dataclass(frozen=True, slots=True)
class SpatialStation:
    anchor: Point3D
    normal: Vector3D

    def __post_init__(self):
        if not isinstance(self.anchor, Point3D) or not isinstance(self.normal, Vector3D):
            raise GeometryError("section.dimension", "Stations require a 3D point and a 3D normal.")
        if abs(self.normal.length - 1) > DEFAULT_TOLERANCE.floating_relative:
            raise GeometryError("section.normal", "The supplied station normal must be unit length.")


@dataclass(frozen=True, slots=True)
class SpatialSection:
    role: str
    points: tuple[Point3D, ...]

    def __post_init__(self):
        if not isinstance(self.role, str) or not self.role.strip():
            raise GeometryError("section.role", "A spatial section requires a role.")
        points = tuple(self.points)
        if not points or any(not isinstance(point, Point3D) for point in points):
            raise GeometryError("section.dimension", "Sections require 3D points.")
        object.__setattr__(self, "points", points)

    def bounds(self) -> BoundingBox3D:
        """Bounds of the stored samples or poles."""
        return BoundingBox3D.from_points(self.points)


@dataclass(frozen=True, slots=True)
class SpatialProfile:
    stations: tuple[SpatialStation, ...]
    sections: tuple[SpatialSection, ...]
    closed: bool = True
    circumferential_law: CircumferentialLaw = CircumferentialLaw.UNDEFINED

    def __post_init__(self):
        stations, sections = tuple(self.stations), tuple(self.sections)
        if len(stations) < (3 if self.closed else 2) or any(not isinstance(s, SpatialStation) for s in stations):
            raise GeometryError("section.stationCount", "The profile lacks usable stations.")
        if not sections or any(not isinstance(s, SpatialSection) or len(s.points) != len(stations) for s in sections):
            raise GeometryError("section.correspondence", "Each section must have one point per station.")
        if len({section.role for section in sections}) != len(sections):
            raise GeometryError("section.role", "Section roles must be unique.")
        if type(self.closed) is not bool or not isinstance(self.circumferential_law, CircumferentialLaw):
            raise GeometryError("section.law", "Expected an explicit profile encoding.")
        if self.circumferential_law is CircumferentialLaw.PERIODIC_UNIFORM_CUBIC and (
            not self.closed or len(stations) < 4
        ):
            raise GeometryError("section.law", "Periodic cubic sections need a closed profile and four stations.")
        object.__setattr__(self, "stations", stations)
        object.__setattr__(self, "sections", sections)

    def section(self, role: str) -> SpatialSection:
        for section in self.sections:
            if section.role == role:
                return section
        raise GeometryError("section.role", f"No section with role {role!r}.")

    def periodic_spline(self, role: str) -> PeriodicCubicSpline[Point3D]:
        if self.circumferential_law is not CircumferentialLaw.PERIODIC_UNIFORM_CUBIC:
            raise GeometryError("section.law", "No circumferential spline law has been supplied.")
        return PeriodicCubicSpline(self.section(role).points)


def _per_station(values: float | Sequence[float], count: int, label: str) -> tuple[float, ...]:
    if isinstance(values, Sequence) and not isinstance(values, (str, bytes)):
        if len(values) != count:
            raise GeometryError("section.correspondence", f"{label} must match the station count.")
        return tuple(finite(value, label) for value in values)
    return (finite(values, label),) * count


def normal_offset_section(
    stations: Sequence[SpatialStation], role: str, distances_mm: float | Sequence[float],
    *, anchor_z_mm: float | Sequence[float] | None = None,
) -> SpatialSection:
    """Displace supplied stations; optional anchor Z is applied before the 3D offset.

    This samples caller-supplied normals. It makes no claim about offset
    regularity or the volume between sections.
    """
    count = len(stations)
    if any(not isinstance(station, SpatialStation) for station in stations):
        raise GeometryError("section.dimension", "Expected spatial stations.")
    distances = _per_station(distances_mm, count, "normal distance")
    elevations = (
        tuple(station.anchor.z for station in stations) if anchor_z_mm is None
        else _per_station(anchor_z_mm, count, "anchor Z")
    )
    return SpatialSection(role, tuple(
        Point3D(station.anchor.x, station.anchor.y, z) + station.normal * distance
        for station, z, distance in zip(stations, elevations, distances)
    ))
