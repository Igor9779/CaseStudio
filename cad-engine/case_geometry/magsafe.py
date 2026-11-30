"""Magnet insert envelopes and blind pocket geometry, without magnetic claims."""

from dataclasses import dataclass, fields, replace
import math

from geometry_core import BoundingBox2D, CircularArc, Contour, GeometryError, LineSegment, Point2D
from geometry_core.units import finite

from .functional import box_gap
from .stack import Layers


@dataclass(frozen=True, slots=True)
class Pocket:
    outline: Contour
    core: BoundingBox2D
    radius: float
    inner: Contour | None = None

    def clearance_to_box(self, box):
        return box_gap(box,self.core)-self.radius


@dataclass(frozen=True, slots=True)
class MagSafePlan:
    ring: Pocket
    alignment: Pocket
    center: Point2D
    alignment_center: Point2D
    center_status: str
    pocket_face_z: float
    pocket_floor_z: float
    depth: float
    rear_skin: float
    edge_gap: float
    ring_width: float
    insert_thickness: float
    insert_protrusion: float
    protrusion_with_adhesive: float
    glass_gap_without_finish: float
    glass_gap_with_finish: float
    maximum_glue_before_contact: float
    remaining_glue_allowance: float
    housing_clearance_lower: float
    camera_clearance_lower: float | None
    functional_clearance_lower: float | None
    local_stack: Layers

    @property
    def local_material_total(self) -> float:
        return self.local_stack.finish_stack_total+self.insert_thickness+self.local_stack.magnet_adhesive


def _circle(point, radius, tolerance, clockwise=False):
    return Contour((CircularArc(point,radius,0,-math.tau if clockwise else math.tau),),tolerance)


def _alignment(center, width, length, radius, tolerance):
    u, v = width/2-radius,length/2-radius
    centers = (Point2D(center.x+u,center.y-v),Point2D(center.x+u,center.y+v),
               Point2D(center.x-u,center.y+v),Point2D(center.x-u,center.y-v))
    arcs = [CircularArc(point,radius,(i-1)*math.pi/2,math.pi/2) for i,point in enumerate(centers)]
    pieces = []
    for arc, following in zip(arcs,arcs[1:]+arcs[:1]):
        pieces.append(arc)
        if arc.end.distance_to(following.start) > tolerance.geometric_mm:
            pieces.append(LineSegment(arc.end,following.start))
    outline = Contour(tuple(pieces),tolerance)
    if outline.self_intersections().hits:
        raise GeometryError("magsafe.alignment", "Alignment pocket outline intersects itself.")
    return Pocket(outline,BoundingBox2D.from_points(centers),radius)


def plan_magsafe(body, p, stack, openings, protection, limits):
    if type(p.enabled) is not bool:
        raise GeometryError("magsafe.enabled", "MagSafe enablement must be Boolean.")
    if not p.enabled:
        return None
    for field in fields(p):
        value = getattr(p,field.name)
        if field.name in ("enabled","center","alignment_center") or (field.name=="alignment_radius" and value is None):
            continue
        if finite(value,field.name) < 0:
            raise GeometryError("magsafe.dimension", f"{field.name} must be nonnegative.")
    tol = body.factory.outline.source.tolerance
    if any(point is not None and not isinstance(point,Point2D) for point in (p.center,p.alignment_center)):
        raise GeometryError("magsafe.center", "Explicit insert location must be a 2D point.")
    radial = p.alignment_width/2 if p.alignment_radius is None else p.alignment_radius
    if not 0 < p.ring_id < p.ring_od or p.alignment_length <= p.alignment_width or (
        min(p.depth,p.insert,radial,p.gap) <= 2*limits.probe_inset or radial > p.alignment_width/2
        or p.gap < limits.minimum_web-limits.legacy_coordinate_mm
    ):
        raise GeometryError("magsafe.dimension", "Unusable ring, gap or alignment geometry.")
    ro, ri = p.ring_od/2,p.ring_id/2
    if ro-ri <= 2*limits.probe_inset:
        raise GeometryError("magsafe.dimension", "The annular slot is below the usable radial width.")
    center = p.center or Point2D(body.factory.width/2,body.factory.height/2)
    align_center = p.alignment_center or Point2D(center.x,center.y+ro+p.gap+p.alignment_length/2)
    ring = Pocket(_circle(center,ro,tol),BoundingBox2D(center,center),ro,_circle(center,ri,tol,True))
    align = _alignment(align_center,p.alignment_width,p.alignment_length,radial,tol)
    edge_gap = align.clearance_to_box(ring.core)-ro
    if edge_gap < p.gap-limits.legacy_coordinate_mm:
        raise GeometryError("magsafe.alignmentGap", "Alignment placement violates the specified edge gap.")
    pockets = (ring,align)
    skin = body.back_thickness-p.depth
    if skin < limits.minimum_magnet_skin-limits.legacy_coordinate_mm:
        raise GeometryError("magsafe.skin", "Pocket would leave insufficient rear TPU.")
    protrusion = p.insert-p.depth
    with_glue = protrusion+p.adhesive
    bare = stack.air-max(0.,with_glue)
    local = stack.bare_glass_gap-max(0.,with_glue)
    budget = stack.bare_glass_gap-protrusion
    if local <= limits.legacy_coordinate_mm:
        raise GeometryError("magsafe.glass", "Insert, finish or adhesive consumes the rear glass gap.")

    # Inscribed chords of the certified convex rear face provide conservative
    # distances. A metric follows from supporting half-planes of that polygon.
    perimeter = body.rear_face.discretize()
    pairs = [(point, (end-point).normalized(tol).left_normal())
             for point,end in zip(perimeter,perimeter[1:])]
    support = min(
        min((Point2D(x,y)-a).dot(normal) for a,normal in pairs
            for x in (pocket.core.minimum.x,pocket.core.maximum.x)
            for y in (pocket.core.minimum.y,pocket.core.maximum.y))-pocket.radius
        for pocket in pockets
    )
    if support < limits.minimum_web-limits.legacy_coordinate_mm:
        raise GeometryError("magsafe.housing", "Pocket reaches the rear face boundary.")
    camera = min((pocket.clearance_to_box(guard) for pocket in pockets for guard in protection),default=None)
    if camera is not None and camera < limits.minimum_web-limits.legacy_coordinate_mm:
        raise GeometryError("magsafe.camera", "Pocket conflicts with a frozen camera guard.")
    footprints = [box for opening in openings
                  for box in (opening.bend_footprint,opening.support_footprint) if box is not None]
    access = min((pocket.clearance_to_box(box) for pocket in pockets for box in footprints),default=None)
    if access is not None and access < limits.minimum_web-limits.legacy_coordinate_mm:
        raise GeometryError("magsafe.access", "Pocket conflicts with an opening or support clearing.")
    return MagSafePlan(
        ring,align,center,align_center,"explicitExperimental" if p.center else "provisionalProductCenter",
        body.floor_z,body.floor_z-p.depth,p.depth,skin,edge_gap,ro-ri,p.insert,protrusion,with_glue,bare,local,
        budget,budget-p.adhesive,support,camera,access,
        replace(stack.nominal,tpu=skin,magnet_adhesive=p.adhesive),
    )
