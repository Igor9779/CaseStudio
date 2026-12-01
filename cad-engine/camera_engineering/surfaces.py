"""Continuous parameter bounds over the Phase 2C.3B ruled surfaces."""

from collections.abc import Callable
from dataclasses import dataclass
from functools import cache
import math

from geometry_core import CircularArc, Contour, CubicBezier, Point3D


@dataclass(frozen=True, slots=True)
class Layer:
    role: str
    low: float
    high: float
    aperture: Contour


def stack_intervals(body, stack):
    """Positive outward-depth intervals, shared by validation and serialization."""
    floor, rear = -body.floor_z, -body.rear_z
    m = stack.nominal
    intervals = {"tpu":(floor,rear)}
    if m.outer_adhesive:
        intervals["outer-adhesive"] = (rear,rear + m.outer_adhesive)
    if m.leather:
        low = rear + m.outer_adhesive
        intervals["leather"] = (low,low + m.leather)
    if m.inner_adhesive:
        intervals["inner-adhesive"] = (floor - m.inner_adhesive,floor)
    if m.lining:
        high = floor - m.inner_adhesive
        intervals["lining"] = (high - m.lining,high)
    return intervals


def material_layers(plan, body):
    openings = plan.openings
    sections = {"tpu":openings.tpu_inner,"outer-adhesive":openings.outer_adhesive,
                "leather":openings.leather,"inner-adhesive":openings.lining,"lining":openings.lining}
    return tuple(Layer(role,low,high,sections[role].contour)
                 for role,(low,high) in stack_intervals(body.body,body.materials).items())


def _point_speed(piece):
    if isinstance(piece, CubicBezier):
        return 3 * max(a.distance_to(b) for a, b in zip(piece.control_points, piece.control_points[1:]))
    return piece.approx_length().value


@dataclass(frozen=True, slots=True)
class Face:
    role: str
    material: str
    interval: tuple[float, float]
    point_pair: Callable[[float], tuple[Point3D, Point3D]]
    xy_speed: tuple[float, float]
    axial_speed: tuple[float, float]
    span: int | None = None
    # Positive depth is outward, while actual Point3D vertices use canonical Z.

    def rails(self, t):
        return self.point_pair(t)


def _frame_bounds(sweep, i, piece):
    dp = _point_speed(piece)
    if sweep.normal_spans:
        normals = sweep.normal_spans[i]
        dn = 3 * max((a-b).length for a, b in zip(normals, normals[1:]))
        norm = max(n.length for n in normals)
        heights = sweep.height.bezier[i]
        dh = 3 * max(abs(a-b) for a, b in zip(heights, heights[1:]))
    else:
        dn, norm = (abs(piece.sweep_rad) if isinstance(piece, CircularArc) else 0.), 1.
        law = sweep.height
        # Quintic smoothstep derivative <= 15/8, and all product factors <= 1.
        dh = (1.875 * len(law.flash_stations_mm) * (law.maximum_depth-law.minimum_depth)
              * dp / law.transition_length)
    high = sweep.radial_profile(sweep.height.maximum_depth)
    low = sweep.radial_profile(sweep.height.minimum_depth)
    moving_z = {"innerCrest", "outerCrest"}
    return tuple(
        (dp + max(abs(a[0]), abs(b[0]))*dn + (sweep.bevel.slope*dh*norm if role == "innerCrest" else 0.),
         dh if role in moving_z else 0.)
        for role, a, b in zip(sweep.roles, high, low, strict=True)
    )


def optical_faces(plan, layers):
    for layer in layers:
        for i, piece in enumerate(layer.aperture.segments):
            speed = _point_speed(piece)

            def at(t, piece=piece, layer=layer):
                xy = piece.point(t).coords
                return Point3D(*xy, -layer.low), Point3D(*xy, -layer.high)

            yield Face(layer.role, layer.role, (layer.low, layer.high), at, (speed, speed), (0., 0.), i)
    if plan.frame:
        sweep = plan.frame
        g = sweep.groove
        low, high = g.inner_bottom_depth_mm, sweep.height.maximum_depth
        for i, piece in enumerate(plan.camera.aperture.segments):
            bounds = _frame_bounds(sweep, i, piece)

            @cache
            def section(t, i=i):
                return sweep.section_at(i, t).vertices

            for j, role in enumerate(sweep.roles):
                k = (j+1) % len(sweep.roles)

                def at(t, section=section, j=j, k=k):
                    row = section(t)
                    return row[j], row[k]

                yield Face(role, "camera-frame", (low, high), at,
                           (bounds[j][0], bounds[k][0]), (bounds[j][1], bounds[k][1]), i)


def clamp(number, a=0., b=1.):
    return min(b, max(a, number))


def xy_projection(a, b, x, y):
    dx, dy = b.x-a.x, b.y-a.y
    length2 = dx*dx+dy*dy
    return clamp(((x-a.x)*dx+(y-a.y)*dy)/length2) if length2 else 0.
