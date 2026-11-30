"""Longitudinal G2 shoulders and independent transverse tool sections."""

from dataclasses import dataclass
import math

from geometry_core import Contour, CubicBezier, GeometryError, LineSegment, Point2D, continuity_at_join

_SHOULDER = (
    ((0, 0), (1/12, 0), (1/6, 0), (1/4, 1/12)),
    ((1/4, 1/12), (5/12, 1/4), (7/12, 3/4), (3/4, 11/12)),
    ((3/4, 11/12), (5/6, 1), (11/12, 1), (1, 1)),
)
_K = 4/3*math.tan(math.pi/8)


def shoulder(boundary, length, top, lip, direction):
    """Use the three non-uniform cubics of the audited open cutout."""
    return tuple(CubicBezier(*(Point2D(boundary+direction*(u-1)*length,
                                       (1-v)*top+v*lip) for u, v in segment)) for segment in _SHOULDER)


def bend(outward_end, lower_z, radial, vertical):
    """Quarter ellipse in the local outward/Z frame, with the legacy cubic."""
    return CubicBezier(
        Point2D(outward_end-radial, lower_z),
        Point2D(outward_end-(1-_K)*radial, lower_z),
        Point2D(outward_end, lower_z+(1-_K)*vertical),
        Point2D(outward_end, lower_z+vertical),
    )


def _radii_bound():
    unit = bend(1., -1., 1., 1.)
    spans = (unit,)
    for _ in range(4):
        spans = tuple(part for segment in spans for part in segment.split())
    coefficients = []
    for segment in spans:
        p = segment.control_points
        for k in range(7):
            coefficients.append(math.fsum(
                math.comb(3, i)*math.comb(3, k-i)/math.comb(6, k) *
                (p[i].x*p[k-i].x + p[i].y*p[k-i].y)
                for i in range(max(0, k-3), min(3, k)+1)
            ))
    return math.sqrt(min(coefficients)), math.sqrt(max(coefficients))


_UNIT_RADII = _radii_bound()


def transverse_material_lower(inner_radius, wall, back):
    """Reverse triangle bound for the two concentric quarter cubics."""
    low, high = _UNIT_RADII
    return low*(inner_radius+min(wall, back))-high*inner_radius


@dataclass(frozen=True, slots=True)
class BendSection:
    station: float
    radial_radius: float
    vertical_radius: float
    curve: CubicBezier
    tool_profile: Contour


@dataclass(frozen=True, slots=True)
class OpeningTransitions:
    approach: tuple[CubicBezier, ...]
    plateau: LineSegment
    departure: tuple[CubicBezier, ...]
    upper_tool: Contour
    inner: CubicBezier
    exterior_sections: tuple[BendSection, ...]
    support_tool: Contour | None
    transverse_material_lower: float


def _close(curve, *points, tolerance):
    chain = (curve.end, *points, curve.start)
    contour = Contour((curve, *(LineSegment(a,b) for a,b in zip(chain, chain[1:]) if a != b)), tolerance)
    if contour.self_intersections().hits:
        raise GeometryError("access.tool", "A transverse tool profile intersects itself.")
    return contour


def build_transitions(body, b, p, section, support_clearance):
    low, high, start, end, lip, _ = section
    tolerance = body.factory.outline.source.tolerance
    top = body.rim_top_z
    approach = shoulder(low, p.transition, top, lip, 1)
    departure = tuple(curve.reversed() for curve in reversed(shoulder(high, p.transition, top, lip, -1)))
    plateau = LineSegment(approach[-1].end, departure[0].start)
    chain = (*approach, plateau, *departure)
    tangents = (LineSegment(Point2D(start-1,top), chain[0].start),
                *chain, LineSegment(chain[-1].end, Point2D(end+1,top)))
    if not all(continuity_at_join(a, c, tolerance).g2 for a,c in zip(tangents,tangents[1:])):
        raise GeometryError("access.g2", "Longitudinal transition lost G2 continuity.")
    cap1, cap2 = Point2D(end,top+p.overrun), Point2D(start,top+p.overrun)
    upper = Contour((*chain, LineSegment(chain[-1].end,cap1), LineSegment(cap1,cap2),
                     LineSegment(cap2,chain[0].start)), tolerance)

    inside = bend(b.fit_x, body.floor_z, b.inner_radius, b.inner_radius)
    exterior = b.fit_x+b.wall
    sections = []
    for at, rx, rz in ((start,b.outer_radius,b.outer_radius),
                       (low,b.inner_radius+b.wall,b.inner_radius+b.back),
                       (high,b.inner_radius+b.wall,b.inner_radius+b.back),
                       (end,b.outer_radius,b.outer_radius)):
        arc = bend(exterior, body.rear_z, rx, rz)
        out = exterior+p.overrun
        bottom = body.rear_z-p.overrun
        closed = _close(arc, Point2D(out,arc.end.y), Point2D(out,bottom),
                        Point2D(arc.start.x,bottom), tolerance=tolerance)
        sections.append(BendSection(at, rx, rz, arc, closed))
    if support_clearance:
        far = -b.support_inset-p.overrun
        tool = _close(inside, Point2D(b.fit_x,top+p.overrun), Point2D(far,top+p.overrun),
                      Point2D(far,body.floor_z), tolerance=tolerance)
    else:
        tool = None
    return OpeningTransitions(approach,plateau,departure,upper,inside,tuple(sections),tool,
                              transverse_material_lower(b.inner_radius,b.wall,b.back))
