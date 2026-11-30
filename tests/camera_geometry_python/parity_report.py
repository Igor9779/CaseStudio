"""Compare rebuilt planar geometry with the untouched V6.4 archive."""

from dataclasses import asdict
import json
import math
import runpy
import sys

from camera_fixtures import ROOT, inputs, read
from parity_cases import compare

from camera_geometry import CameraInputs
from camera_geometry.planner import _choose, _requests
from camera_geometry.clearance import platform_and_features
from geometry_core import BoundingBox2D, LineSegment, continuity_at_join


def _evaluate(rows,t):
    a,b,c,d=rows
    u=1-t
    point=tuple(u**3*x+3*u*u*t*y+3*u*t*t*z+t**3*w for x,y,z,w in zip(a,b,c,d))
    derivative=tuple(3*(u*u*(y-x)+2*u*t*(z-y)+t*t*(w-z)) for x,y,z,w in zip(a,b,c,d))
    second=tuple(6*(u*(z-2*y+x)+t*(w-2*z+y)) for x,y,z,w in zip(a,b,c,d))
    speed=math.hypot(*derivative)
    tangent=tuple(value/speed for value in derivative)
    curvature=(derivative[0]*second[1]-derivative[1]*second[0])/speed**3
    return point,tangent,curvature


def _pieces(shape, offset):
    result=shape.contour(offset).segments
    for _ in range(4):
        result=tuple(child for piece in result for child in piece.split())
    return result


def _support_distance(chunks, a, b):
    # Scalar form of the archived V6.4 hull-support bound on a vertical axis.
    ax,ay=a
    bx,by=b
    values=[]
    for span in chunks:
        poles=span.control_points
        x,y=(sum(values)/4 for values in zip(*(p.coords for p in poles)))
        projection=min(by,max(ay,y))
        dx,dy=x-ax,y-projection
        n=math.hypot(dx,dy)
        nx,ny=dx/n,dy/n
        support=max(ax*nx+ay*ny,bx*nx+by*ny)
        values.append(min(p.x*nx+p.y*ny for p in poles)-support)
    return min(values)


def _housing_support(body, outer_contour):
    """Reproduce the archived chord support using the versioned factory outline."""
    corners = []
    for piece in body.body.factory.outline.source.segments:
        count = 1 if isinstance(piece, LineSegment) else 64
        corners.extend(piece.point(i / count) for i in range(count))
    poles = [point for span in outer_contour.segments for point in span.control_points]
    limit = math.inf
    for start, end in zip(corners, corners[1:] + corners[:1]):
        direction = (end - start).normalized().left_normal()
        limit = min(limit, min((pole - start).dot(direction) for pole in poles))
    # V6.4 used the archived rear wall allowance for this certificate.
    return limit + .10


def collect():
    phone,_,cfg,body,_,offsets,seed,radius=inputs()
    raw=read(cfg["reference"]["geometryProfile"]["path"])
    audit=read(cfg["reference"]["engineeringAudit"]["path"])
    measured=audit["measured"]
    tolerance=body.body.factory.outline.source.tolerance
    options=CameraInputs()
    platform,features=platform_and_features(phone,tolerance,radius)
    strategy,shape=_choose(options,platform,features,tolerance,seed)
    assert strategy=="asymmetric"
    legacy=runpy.run_path(str(ROOT/"FusionIPhone16CaseV64/specs.py"))
    positions=[pair for archived,pole in zip(raw["base"],shape.poles,strict=True)
               for pair in zip(archived,pole.coords)]
    normals=[pair for archived,normal in zip(raw["normals"],shape.directions,strict=True)
             for pair in zip(archived,normal.coords)]
    pole_pairs, points, tangents, curvature, bounds = [], [], [], [], []
    for distance,key in ((0.,"aperture_envelope"),(offsets.wall+offsets.fit,"tpu_aperture_envelope")):
        old=tuple((x+distance*nx,y+distance*ny)
                  for (x,y),(nx,ny) in zip(raw["base"],raw["normals"],strict=True))
        contour=shape.contour(distance)
        for i,actual in enumerate(contour.segments):
            reference=legacy["periodic_span"](old,i)
            for a,b in zip(reference,actual.control_points,strict=True):
                pole_pairs.extend(zip(a,b.coords))
            for t in (0.,.33,.67,1.):
                p,q,k=_evaluate(reference,t)
                points.extend(zip(p,actual.point(t).coords))
                tangents.extend(zip(q,actual.tangent(t).coords))
                curvature.append((k,actual.curvature(t)))
            assert continuity_at_join(actual,contour.segments[(i+1)%len(contour.segments)]).g2
        box=BoundingBox2D.from_points(c.point(i/16) for c in contour.segments for i in range(16))
        prev=measured[key]
        bounds.extend(zip((*prev["x_mm"],*prev["y_mm"],prev["width_mm"],prev["length_mm"]),
                          (box.minimum.x,box.maximum.x,box.minimum.y,box.maximum.y,*box.size.coords)))

    roles={"tpuCutInner":(-.40,.77),"tpuCutOuter":(-1.40,.77),"grooveRoot":(-1.40,.72),
           "upperFlangeFootprint":(-1.95,.97),"leatherOpening":(-1.95,.77),"linerOpening":(-.10,1.07)}
    sections=[]
    for request in _requests(body,offsets,()):
        if request.role in roles:
            z,d=roles[request.role]
            old=legacy["section_ring"](raw["base"],raw["normals"],d,-z)
            new=((p.x+request.offset*n.x,p.y+request.offset*n.y,request.z)
                 for p,n in zip(shape.poles,shape.directions,strict=True))
            for (x,y,depth),point in zip(old,new,strict=True):
                sections.extend(zip((x,y,-depth),point))

    contour_chunks=_pieces(shape,0.)
    axis=tuple(point.coords for point in platform.axis)
    cut_tolerance = audit["frame_dimensions_mm"]["section_tolerance"]
    lens_axis_distance = _support_distance(contour_chunks, *axis)
    capsule = lens_axis_distance - radius - cut_tolerance
    lens = lens_axis_distance - max(item.radius for item in features if item.kind == "lens") - cut_tolerance
    mic=next(item for item in features if item.kind=="microphone")
    center=mic.center.coords
    mic_gap = _support_distance(contour_chunks, center, center) - mic.radius - cut_tolerance
    lining_offset = offsets.wall + offsets.fit + offsets.flange_overlap + offsets.lining_allowance
    sidewall = _housing_support(body, shape.contour(lining_offset)) - cut_tolerance
    outer = _pieces(shape, lining_offset)
    center=body.magnets.center
    def bound(piece):
        b=BoundingBox2D.from_points(piece.control_points)
        return math.hypot(max(b.minimum.x-center.x,center.x-b.maximum.x,0.),
                          max(b.minimum.y-center.y,center.y-b.maximum.y,0.))
    magsafe = min(map(bound, outer)) - body.magnets.ring.radius - cut_tolerance
    return (
        compare("rebuilt-XY-poles",positions),
        compare("rebuilt-unit-normals",normals,unit="ratio"),
        compare("free-and-TPU-Bezier-poles",pole_pairs),
        compare("free-and-TPU-curve-points",points),
        compare("free-and-TPU-tangents",tangents,unit="ratio"),
        compare("free-and-TPU-curvature",curvature,unit="1/mm"),
        compare("two-archived-sampled-envelopes",bounds),
        compare("constant-Z-role-sections",sections),
        compare("legacy-planar-environment-bounds",(
            (measured["plateau_margin_mm"],capsule),
            (measured["lens_physical_margin_mm"],lens),
            (measured["rear_microphone_margin_mm"],mic_gap),
            (measured["lateral_wall_to_largest_contour_mm"],sidewall),
            (measured["magsafe_ring_to_largest_contour_mm"],magsafe),
        )),
    )


if __name__=="__main__":
    rows=collect()
    print(json.dumps([asdict(row)|{"passed":row.passed} for row in rows],indent=2))
    sys.exit(not all(row.passed for row in rows))
