"""Conservative 2D screening using Geometry Core's bounded curve tessellation."""

from dataclasses import dataclass
import math

from geometry_core import (
    BoundingBox2D, GeometryError, IntersectionKind, LineSegment, Point2D, intersect_segments,
)
from case_geometry.body import curve

from .models import CameraCheck, Feature, PlatformEnvelope


def corners(box):
    a,b=box.minimum,box.maximum
    return a,Point2D(b.x,a.y),b,Point2D(a.x,b.y)


def box_edges(box):
    points=tuple(dict.fromkeys(corners(box)))
    return tuple(LineSegment(a,b) for a,b in zip(points,points[1:]+points[:1]) if a!=b)


def platform_and_features(phone, tolerance, plateau_radius=None):
    platforms=phone.get("cameraPlatforms",())
    if len(platforms)!=1:
        raise GeometryError("camera.platform", "One explicitly described rear platform is required.")
    source=platforms[0]
    raw=source.get("outerTransitionBounds")
    if raw:
        box=BoundingBox2D(Point2D(raw["minX"],raw["minY"]),Point2D(raw["maxX"],raw["maxY"]))
    elif source.get("outline",{}).get("segments"):
        edges=(curve(row,tolerance).bounds() for row in source["outline"]["segments"])
        box=BoundingBox2D.from_points(p for edge in edges for p in (edge.minimum,edge.maximum))
    else:
        raise GeometryError("camera.platform", "The rear platform needs an envelope or an outline.")

    features=[]
    groups=(("lens",source.get("lenses",())),("flash",source.get("flashes",())),
            ("microphone",(*source.get("microphones",()),*(row for row in phone.get("microphones",())
                                                           if row.get("face")=="rear"))))
    ids=set()
    for kind,rows in groups:
        for row in rows:
            if row["id"] in ids:
                continue
            if "diameter" not in row or "center" not in row or row["diameter"]<=0:
                raise GeometryError("camera.feature", f"Missing physical footprint of {row['id']}.")
            center=row["center"]
            features.append(Feature(row["id"],kind,Point2D(center["x"],center["y"]),row["diameter"]/2,
                                    row["evidenceRef"]))
            ids.add(row["id"])
    lenses=sorted((item for item in features if item.kind=="lens"),key=lambda i:i.center.y)
    if not lenses:
        raise GeometryError("camera.feature", "The platform has no documented lens footprint.")
    if plateau_radius is not None:
        if len(lenses)!=2 or plateau_radius<=0:
            raise GeometryError("camera.platform", "Cannot apply the archived two-center plateau envelope.")
        envelope=PlatformEnvelope("archivedSectionCapsule",box,source["evidenceRef"],
                                  (lenses[0].center,lenses[1].center),plateau_radius)
    else:
        envelope=PlatformEnvelope("boundingRectangle",box,source["evidenceRef"])
    return envelope,tuple(features)


def _distance_to_line(point, edge):
    a,b=edge.start,edge.end
    vx,vy=b.x-a.x,b.y-a.y
    x,y=point.x-a.x,point.y-a.y
    t=min(1.,max(0.,(x*vx+y*vy)/(vx*vx+vy*vy)))
    return math.hypot(x-t*vx,y-t*vy)


@dataclass(frozen=True, slots=True)
class Boundary:
    points: tuple[Point2D,...]
    edges: tuple[LineSegment,...]
    edge_bounds: tuple[tuple[float,float,float,float],...]
    error: float

    @classmethod
    def from_contour(cls, contour):
        tol=contour.tolerance
        screen=contour.self_intersections()
        if screen.hits or contour.signed_area()<=0:
            raise GeometryError("camera.topology", "Camera footprint must be simple and forward-oriented.")
        points=contour.discretize()
        # CAD contour endpoints can differ only by geometric tolerance.
        edges=tuple(LineSegment(a,b) for a,b in zip(points,points[1:])
                    if a.distance_to(b)>tol.geometric_mm)
        return cls(points,edges,tuple(_edge_bounds(edge) for edge in edges),
                   (screen.approximation_mm or 0.)+tol.geometric_mm)

    def contains(self, p):
        return bool(sum(
            p.x < a.x+(p.y-a.y)*(b.x-a.x)/(b.y-a.y)
            for a,b in zip(self.points,self.points[1:]) if (a.y>p.y)!=(b.y>p.y)
        ) % 2)

    def point_distance(self, point):
        return min(_distance_to_line(point,edge) for edge in self.edges)

    def lower_separation(self, other_edges, tolerance, ceiling=math.inf):
        best=ceiling
        squared=ceiling*ceiling
        for other in other_edges:
            x0,y0,x1,y1=_edge_bounds(other)
            for line,(a,b,c,d) in zip(self.edges,self.edge_bounds,strict=True):
                dx,dy=max(0.,a-x1,x0-c),max(0.,b-y1,y0-d)
                if dx*dx+dy*dy>=squared:
                    continue
                if intersect_segments(line,other,tolerance).kind is not IntersectionKind.NONE:
                    return 0.
                best=min(best,_distance_to_line(other.start,line),_distance_to_line(other.end,line),
                         _distance_to_line(line.start,other),_distance_to_line(line.end,other))
                squared=best*best
        return best

    def box_separation(self, box, tolerance):
        if any(self.contains(p) for p in corners(box)) or any(box.contains(p) for p in self.points):
            return 0.
        edges=box_edges(box)
        return self.lower_separation(edges,tolerance) if edges else self.point_distance(box.minimum)


def _edge_bounds(edge):
    a,b=edge.start,edge.end
    return min(a.x,b.x),min(a.y,b.y),max(a.x,b.x),max(a.y,b.y)


def feature_radius(feature, inputs):
    return feature.radius+(inputs.flash_clearance if feature.kind=="flash" else inputs.camera_clearance)


def required_box(platform, features, inputs):
    points=list(corners(platform.bounds))
    if platform.axis is not None:
        points=[Point2D(p.x+s*platform.radius,p.y+s*platform.radius) for p in platform.axis for s in (-1,1)]
    for feature in features:
        r=feature_radius(feature,inputs)
        points.extend(Point2D(feature.center.x+s*r,feature.center.y+s*r) for s in (-1,1))
    return BoundingBox2D.from_points(points)


def _checked(id_, margin, minimum, method):
    if margin < minimum:
        raise GeometryError("camera."+id_,f"{id_} margin {margin:.6g} mm is below {minimum:.6g} mm.")
    return CameraCheck(id_,margin,minimum,method)


def screen_opening(boundary, platform, features, inputs, tolerance):
    checks=[]
    for feature in features:
        gap=boundary.point_distance(feature.center)-feature_radius(feature,inputs)-boundary.error
        if not boundary.contains(feature.center):
            gap=-max(abs(gap),tolerance.geometric_mm)
        checks.append(_checked("feature."+feature.id,gap,0.,"projectedPhysicalDisk"))
    if platform.axis is not None:
        a,b=platform.axis
        if not (boundary.contains(a) and boundary.contains(b)):
            gap=-platform.radius
        else:
            gap=boundary.lower_separation((LineSegment(a,b),),tolerance)-platform.radius-boundary.error
    else:
        box=platform.bounds
        gap=boundary.lower_separation(box_edges(box),tolerance)-boundary.error
        if not all(boundary.contains(point) for point in corners(box)):
            gap=-max(abs(gap),tolerance.geometric_mm)
    checks.append(_checked("platform",gap,0.,platform.kind))
    return tuple(checks)


def screen_surroundings(boundary, body, web, tolerance):
    envelope=body.body.rear_face.discretize()
    half_planes=[]
    for a,b in zip(envelope,envelope[1:]):
        dx,dy=b.x-a.x,b.y-a.y
        length=math.hypot(dx,dy)
        if length>tolerance.geometric_mm:
            nx,ny=-dy/length,dx/length
            half_planes.append((nx,ny,nx*a.x+ny*a.y))
    wall=min(nx*p.x+ny*p.y-origin for nx,ny,origin in half_planes for p in boundary.points)
    checks=[_checked("sidewall",wall-boundary.error-tolerance.geometric_mm,web,"inscribedRearFace")]
    if body.magnets:
        for name,pocket in (("ring",body.magnets.ring),("alignment",body.magnets.alignment)):
            gap=boundary.box_separation(pocket.core,tolerance)-pocket.radius-boundary.error
            checks.append(_checked("magsafe."+name,gap,web,"conservativePocketEnvelope"))
    for opening in body.openings:
        gap=boundary.box_separation(opening.bend_footprint,tolerance)-boundary.error
        checks.append(_checked("access."+opening.side,gap,web,"functionalBendEnvelope"))
    return tuple(checks)
