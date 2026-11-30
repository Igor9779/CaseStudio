"""Fusion-independent mathematics for Case Studio, using the standard library."""

from .bounds import BoundingBox2D, BoundingBox3D
from .contours import Contour, ContourIntersection, ContourIntersectionScreen, Orientation
from .curves import CircularArc, Continuity, CubicBezier, LengthEstimate, LineSegment, continuity_at_join
from .diagnostics import GeometryDiagnostic, GeometryError
from .intersections import IntersectionKind, SegmentIntersection, intersect_segments
from .offsets import offset_contour, offset_point
from .sections import (
    CircumferentialLaw,
    SpatialProfile,
    SpatialSection,
    SpatialStation,
    normal_offset_section,
)
from .splines import PeriodicCubicSpline, SplinePatch
from .tolerance import DEFAULT_TOLERANCE, EngineeringTolerances, TolerancePolicy
from .transforms import CoordinateTransform, REAR_DEPTH_TO_PHONE, convert_coordinates
from .units import Unit, convert
from .vectors import Point2D, Point3D, Vector2D, Vector3D

__all__ = [
    "BoundingBox2D", "BoundingBox3D", "CircularArc", "CircumferentialLaw",
    "Continuity", "Contour", "ContourIntersection", "ContourIntersectionScreen",
    "CoordinateTransform", "CubicBezier",
    "DEFAULT_TOLERANCE", "EngineeringTolerances", "GeometryDiagnostic", "GeometryError",
    "IntersectionKind", "LengthEstimate", "LineSegment", "Orientation", "PeriodicCubicSpline",
    "Point2D", "Point3D", "REAR_DEPTH_TO_PHONE", "SegmentIntersection", "SpatialProfile",
    "SpatialSection", "SpatialStation", "SplinePatch", "TolerancePolicy", "Unit", "Vector2D",
    "Vector3D", "continuity_at_join", "convert", "convert_coordinates", "intersect_segments",
    "normal_offset_section", "offset_contour", "offset_point",
]
