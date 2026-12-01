"""A finite diagnostic ray through a sampled, closed frame shell."""

from dataclasses import dataclass
import math

from camera_geometry.frame_validation import _Triangle
from geometry_core import GeometryError, Point3D, Vector3D


@dataclass(frozen=True, slots=True)
class RayTrace:
    status: str
    intervals: tuple[tuple[Point3D, Point3D], ...]
    contacts: tuple[Point3D, ...] = ()


def trace_shell_ray(sections, origin, direction, limit, tolerance=1e-8):
    """Trace from free space through triangulated rulings, preserving entry/exit orientation."""
    rows = tuple(sections)
    if len(rows) < 3 or len(rows[0]) < 3 or limit <= 0 or direction.length == 0:
        raise GeometryError("optics.rayInput", "A closed shell and a nonzero finite ray are required.")
    if any(len(row) != len(rows[0]) for row in rows):
        raise GeometryError("optics.rayStations", "Shell rows must share the same ordered vertices.")
    events = []
    for row, following in zip(rows, rows[1:]+rows[:1]):
        for j, a in enumerate(row):
            k = (j+1) % len(row)
            for b, c in ((following[j],following[k]),(following[k],row[k])):
                triangle = _Triangle(a,b-a,c-a)
                di = triangle.hit(origin,direction,tolerance)
                if not math.isfinite(di) or di > limit:
                    continue
                side = triangle.edge_a.cross(triangle.edge_b).dot(direction)
                events.append((di, side))
    grouped = []
    for d,sense in sorted(events):
        if grouped and abs(d-grouped[-1][0]) <= tolerance*4:
            grouped[-1][1].add(sense > 0)
        else:
            grouped.append((d,{sense > 0}))
    contacts = tuple(origin+direction*d for d,_ in grouped)
    # A same-sign seam is one crossing. A grazing double sign does not
    # determine solid membership at this tessellation and stays unresolved.
    if any(len(sides) != 1 for _,sides in grouped):
        return RayTrace("inconclusive",(),contacts)
    signs = tuple(next(iter(sides)) for _,sides in grouped)
    if signs != (False,True)*(len(signs)//2):
        return RayTrace("inconclusive",(),contacts)
    return RayTrace("sampledIntersections" if grouped else "sampledClear",
                    tuple(zip(contacts[::2],contacts[1::2])),contacts)


def trace_flash_witness(frame, center, meridian, contact):
    """Select a non-grazing ray through the documented meridian near a contact."""
    if contact.span is None or contact.surface_parameters is None or contact.material != "camera-frame":
        raise GeometryError("optics.rayWitness", "Expected a located camera-frame contact.")
    shift = contact.axial_shift
    tolerance = frame.camera.aperture.tolerance.geometric_mm
    near = meridian.origin
    low, high = frame.groove.inner_bottom_depth_mm+shift, frame.height.maximum_depth+shift
    if near >= low:
        raise GeometryError("optics.rayOrigin", "The ray origin must precede the shell.")
    angle = math.radians(contact.azimuth)
    # The documented plane is unsigned. Use the contact to choose its direction.
    axis_angle = meridian.azimuth
    if math.cos(angle-axis_angle) < 0:
        axis_angle += math.pi
    dx,dy = math.cos(axis_angle), math.sin(axis_angle)
    sector = frame.section_at(contact.span,contact.surface_parameters[0])
    a,b = sector.vertices[2:4]
    crest = sector.crest_depth_mm+shift
    near_crest_depth = crest-.01
    local = tuple((p.x-center[0])*dx+(p.y-center[1])*dy for p in (a,b))
    gradient = (sum(local)/2)/(near_crest_depth-near)
    checkpoints = (near, high, *(near+start for start,_ in meridian.stages if near < near+start < high))
    if gradient <= 0 or any(gradient*(d-near) > meridian.radius(d)+tolerance for d in checkpoints):
        raise GeometryError("optics.rayOutsideMeridian", "The selected finite ray leaves the documented meridian envelope.")
    origin = Point3D(*center,-near)
    direction = Vector3D(gradient*dx,gradient*dy,-1.)
    steps = frame.path.stations
    rows = tuple(tuple(Point3D(p.x,p.y,p.z-shift) for p in frame.section_at(s.span,s.t).vertices) for s in steps)
    trace = trace_shell_ray(rows,origin,direction,high-near+10*tolerance,tolerance)
    return {
        "status":trace.status, "method":"finiteTriangleRayWitness", "diagnosticOnly":True,
        "originXYZmm":origin.coords, "directionXYZPerMmOutward":direction.coords,
        "lastDepthMm":high, "rayAzimuthDeg":math.degrees(axis_angle)%360,
        "localStation":contact.span, "localParameter":contact.surface_parameters[0],
        "localContourXYmm":sector.anchor.coords, "localOutwardNormalXY":sector.normal.coords,
        "localCrestMm":sector.crest_depth_mm, "localBevelMm":sector.bevel_width_mm,
        "localBevelRiseMm":sector.bevel_height_mm, "samples":len(steps),
        "intervals":[{"entryXYZmm":p.coords,"exitXYZmm":q.coords,"lengthMm":p.distance_to(q)}
                     for p,q in trace.intervals],
        "contactsXYZmm":[p.coords for p in trace.contacts],
    }
