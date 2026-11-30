"""Restricted parallel contour offsets with explicit failure on unsupported curves."""

import math

from .contours import Contour, Orientation
from .curves import CircularArc, LineSegment
from .diagnostics import GeometryError
from .tolerance import DEFAULT_TOLERANCE
from .units import finite
from .vectors import Point2D, Vector2D


def offset_point(point: Point2D, normal: Vector2D, distance_mm: float) -> Point2D:
    """Displace one point along a supplied unit normal, without inferring a surface."""
    if not isinstance(point, Point2D) or not isinstance(normal, Vector2D):
        raise GeometryError("offset.dimension", "Expected a 2D point and unit normal.")
    if abs(normal.length - 1) > DEFAULT_TOLERANCE.floating_relative:
        raise GeometryError("offset.normal", "A unit normal is required.")
    return point + normal * finite(distance_mm, "distance in mm")


def offset_contour(contour: Contour, distance_mm: float) -> Contour:
    """Positive distance grows the boundary. Convex polygon corners are mitered."""
    distance = finite(distance_mm, "distance in mm")
    segments = contour.segments
    tolerance = contour.tolerance
    if len(segments) == 1 and isinstance(segments[0], CircularArc) and segments[0].is_circle:
        circle = segments[0]
        resolution = tolerance.roundoff_mm(*circle.center.coords, circle.radius)
        if 0 < abs(distance) < resolution:
            raise GeometryError("offset.resolution", "Offset is below coordinate resolution.")
        radius = circle.radius + distance
        if radius <= max(tolerance.geometric_mm, resolution):
            raise GeometryError("offset.collapsed", "Offset consumes the circle.")
        return Contour((CircularArc(circle.center, radius, circle.start_rad, circle.sweep_rad),), tolerance)

    if len(segments) < 3 or any(not isinstance(segment, LineSegment) for segment in segments):
        raise GeometryError("offset.unsupported", "Only full circles and strictly convex polygons are supported.")
    if contour.self_intersections().hits:
        raise GeometryError("offset.selfIntersection", "The source polygon intersects itself.")
    if any(segment.end != segments[(i + 1) % len(segments)].start
           for i, segment in enumerate(segments)):
        raise GeometryError("offset.unsupported", "Exact polygon vertices must be shared.")

    sign = 1 if contour.orientation() is Orientation.COUNTERCLOCKWISE else -1
    resolution = tolerance.roundoff_mm(*(coordinate for edge in segments for coordinate in edge.start.coords))
    if 0 < abs(distance) < resolution:
        raise GeometryError("offset.resolution", "Offset is below coordinate resolution.")
    directions = [segment.tangent(0, tolerance) for segment in segments]
    normals = [direction.left_normal() * -sign for direction in directions]
    if any(sign * previous.cross(current) <= math.sin(tolerance.angular_rad)
           for previous, current in zip(directions[-1:] + directions[:-1], directions)):
        raise GeometryError("offset.unsupported", "Polygon must be strictly convex with resolved corners.")

    # At each vertex, intersect the two displaced support lines. Computing
    # locally removes dependence on the global coordinate origin.
    vertices = []
    for i, edge in enumerate(segments):
        current, previous = directions[i], directions[i - 1]
        a, b = normals[i - 1] * distance, normals[i] * distance
        step = (b - a).cross(current) / previous.cross(current)
        vertices.append(edge.start + a + previous * step)

    for i, (start, direction, normal) in enumerate(zip(vertices, directions, normals)):
        end = vertices[(i + 1) % len(vertices)]
        allowed = max(tolerance.geometric_mm, tolerance.roundoff_mm(*start.coords, *end.coords))
        if (end - start).dot(direction) <= allowed:
            raise GeometryError("offset.collapsed", "Offset consumes or reverses an edge.", (i,))
        if any((point - start).dot(normal) > allowed for point in vertices):
            raise GeometryError("offset.collapsed", "Offset violates a displaced polygon half-plane.", (i,))

    output = Contour(tuple(
        LineSegment(start, end) for start, end in zip(vertices, vertices[1:] + vertices[:1])
    ), tolerance)
    if output.self_intersections().hits or output.orientation() is not contour.orientation():
        raise GeometryError("offset.invalid", "Result loses polygon topology.")
    return output
