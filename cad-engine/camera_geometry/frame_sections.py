"""A closed meridional profile swept by the same offsets as the camera opening."""

from dataclasses import dataclass
import math

from geometry_core import (
    CircumferentialLaw, GeometryError, Point2D, Point3D, SpatialProfile,
    Vector2D, normal_offset_section,
)
from geometry_core.units import finite

from .height_profile import ContourPath, HeightLaw, evaluate_cubic
from .models import CameraPlan
from .offsets import periodic_controls
from .retention_groove import GroovePlan


@dataclass(frozen=True, slots=True)
class BevelInputs:
    enabled: bool = True
    width: float | None = .16
    angle_degrees: float | None = None
    start_above_skin: float = 0.
    maximum_local_width: float | None = None
    outer_rim_extra: float = .045


@dataclass(frozen=True, slots=True)
class BevelLaw:
    mode: str
    start_depth_mm: float
    slope: float
    constant_width_mm: float
    maximum_width_mm: float
    outside_rim_offset_mm: float

    def width_at(self, crest_depth: float) -> float:
        return self.constant_width_mm + self.slope * (crest_depth - self.start_depth_mm)


def design_bevel(body, height, wall, options: BevelInputs, tolerance):
    skin = -body.materials.outside_surface_z
    start = skin + finite(options.start_above_skin, "bevel start above skin")
    extra = finite(options.outer_rim_extra, "outer rim stock")
    low, high = height
    constant = slope = 0.
    if type(options.enabled) is not bool or start < skin or extra < 0:
        raise GeometryError("frame.bevelInputs", "Bevel start, outside rim stock or enable flag is invalid.")
    if start >= low - tolerance.geometric_mm:
        raise GeometryError("frame.bevelHeight", "The crest must be above the start of the inner edge.")
    if not options.enabled:
        mode = "disabled"
    elif options.width is not None and options.angle_degrees is None:
        mode = "width"
        constant = finite(options.width, "bevel width")
        if constant <= tolerance.geometric_mm:
            raise GeometryError("frame.bevelWidth", "A disabled bevel uses the explicit enable flag.")
    elif options.width is None and options.angle_degrees is not None:
        mode = "angle"
        angle = finite(options.angle_degrees, "bevel angle from Z")
        if not 0 < angle < 90:
            raise GeometryError("frame.bevelAngle", "Bevel angle from the axial direction must be between 0 and 90 degrees.")
        slope = math.tan(math.radians(angle))
    else:
        raise GeometryError("frame.bevelInputs", "Choose one bevel input, width or angle from the Z axis.")
    maximum = constant + slope * (high - start)
    if options.maximum_local_width is not None:
        limit = finite(options.maximum_local_width, "maximum local bevel width")
        if limit < 0 or maximum > limit + tolerance.geometric_mm:
            raise GeometryError("frame.bevelLimit", "The local bevel width exceeds the specified limit.")
    return BevelLaw(mode, start, slope, constant, maximum, wall + maximum + extra)


@dataclass(frozen=True, slots=True)
class FrameSection:
    span: int
    t: float
    length_mm: float
    anchor: Point2D
    tangent: Vector2D
    normal: Vector2D
    displacement: Vector2D
    crest_depth_mm: float
    bevel_width_mm: float
    bevel_height_mm: float
    bevel_angle_degrees: float
    groove_web_mm: float
    crest_wall_mm: float
    vertices: tuple[Point3D, ...]


@dataclass(frozen=True, slots=True)
class FrameSweep:
    camera: CameraPlan
    path: ContourPath
    groove: GroovePlan
    height: HeightLaw
    bevel: BevelLaw
    roles: tuple[str, ...]
    normal_spans: tuple[tuple[Vector2D, Vector2D, Vector2D, Vector2D], ...] = ()

    @classmethod
    def from_plan(cls, camera, path, groove, height, bevel):
        roles = ("innerBottom", "bevelRoot", "innerCrest", "outerCrest")
        if groove.outer_shoulder_depth_mm is not None:
            roles += ("upperFlangeShoulder",)
        roles += ("upperFlangeContact", "grooveUpperRoot", "grooveLowerRoot", "lowerFlangeContact", "outerBottom")
        spans = ()
        if camera.spatial.circumferential_law is CircumferentialLaw.PERIODIC_UNIFORM_CUBIC:
            normals = tuple(Vector2D(station.normal.x, station.normal.y) for station in camera.spatial.stations)
            spans = tuple(periodic_controls(normals, i) for i in range(len(normals)))
        return cls(camera, path, groove, height, bevel, roles, spans)

    def radial_profile(self, crest_depth: float) -> tuple[tuple[float, float], ...]:
        """(Radial offset, outward depth) of the closed meridional polygon."""
        groove, bevel = self.groove, self.bevel
        points = (
            (0., groove.inner_bottom_depth_mm),
            (0., bevel.start_depth_mm),
            (bevel.width_at(crest_depth), crest_depth),
            (bevel.outside_rim_offset_mm, crest_depth),
        )
        if groove.outer_shoulder_depth_mm is not None:
            points += ((groove.flange_offset_mm, groove.outer_shoulder_depth_mm),)
        return points + (
            (groove.flange_offset_mm, groove.upper_contact_depth_mm),
            (groove.root_offset_mm, groove.upper_contact_depth_mm),
            (groove.root_offset_mm, groove.lower_contact_depth_mm),
            (groove.flange_offset_mm, groove.lower_contact_depth_mm),
            (groove.flange_offset_mm, groove.inner_bottom_depth_mm),
        )

    def section_at(self, span: int, t: float) -> FrameSection:
        if type(span) is not int or not 0 <= span < len(self.camera.aperture.segments) or not 0 <= finite(t) <= 1:
            raise GeometryError("frame.station", "Expected a contour span and a parameter from zero to one.")
        piece = self.camera.aperture.segments[span]
        anchor = piece.point(t)
        tangent = piece.tangent(t, self.camera.aperture.tolerance)
        normal = -tangent.left_normal()
        displacement = normal
        if self.normal_spans:
            displacement = evaluate_cubic(self.normal_spans[span], t)
        crest = self.height.depth(self.path, span, t)
        profile = self.radial_profile(crest)
        vertices = tuple(Point3D(*(anchor + displacement * offset).coords, -depth) for offset, depth in profile)
        axial = crest - self.bevel.start_depth_mm
        width = profile[2][0]
        fraction = max(0., (self.groove.upper_contact_depth_mm - self.bevel.start_depth_mm) / axial)
        web = self.groove.root_offset_mm - width * fraction
        rim = self.bevel.outside_rim_offset_mm - width
        return FrameSection(span, t, self.path.at(span, t), anchor, tangent, normal, displacement,
                            crest, width, axial, math.degrees(math.atan2(width, axial)),
                            web * displacement.length, rim * displacement.length, vertices)

    def surface_point(self, face: int, span: int, t: float, across: float) -> Point3D:
        if type(face) is not int or not 0 <= face < len(self.roles) or not 0 <= finite(across) <= 1:
            raise GeometryError("frame.face", "Expected a face index and a ruling parameter from zero to one.")
        section = self.section_at(span, t)
        a, b = section.vertices[face], section.vertices[(face + 1) % len(self.roles)]
        return a.lerp(b, across)

    def periodic_control_rings(self) -> SpatialProfile:
        """Exact ruled cubic representation when radial vertex offsets are constant."""
        if not self.normal_spans or self.bevel.mode == "angle":
            raise GeometryError("frame.controlRings", "This sweep has no corresponding uniform cubic control rings.")
        stations = self.camera.spatial.stations
        controls = self.height.controls
        by_height = tuple(self.radial_profile(crown) for crown in controls)
        sections = tuple(
            normal_offset_section(stations, role, tuple(points[i][0] for points in by_height),
                                  anchor_z_mm=tuple(-points[i][1] for points in by_height))
            for i, role in enumerate(self.roles)
        )
        return SpatialProfile(stations, sections, circumferential_law=CircumferentialLaw.PERIODIC_UNIFORM_CUBIC)
