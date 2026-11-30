"""V6.1 tangencies and G2 shoulders, with the V6.3 C2 flash-lobe map."""

from bisect import bisect_right
from dataclasses import dataclass, replace
import math

from geometry_core import (
    CircularArc, Contour, GeometryError, LineSegment, PeriodicCubicSpline,
    Point2D, TolerancePolicy, Vector2D,
)
from geometry_core.units import finite

from .models import ManualOpening


def _angle(a, b):
    vector = b-a
    return math.atan2(vector.y, vector.x)


def _upper(camera, flash, c, f, r, tol):
    """Solve the two tangent circles, or a tangent to the vertical capsule flank."""
    dx, dy = flash.x-camera.x, flash.y-camera.y
    x = camera.x+c+r
    horizontal = flash.x-x
    radicand = (f+r)**2-horizontal**2
    y = flash.y-math.sqrt(radicand) if radicand > 0 else -math.inf
    start = -math.pi/2
    if y >= camera.y:
        join = Point2D(x,y)
        open_segments = [CircularArc(camera,c,start,-start)]
        if y-camera.y > tol.geometric_mm:
            open_segments.append(LineSegment(Point2D(camera.x+c,camera.y),Point2D(camera.x+c,y)))
        first = math.pi
    else:
        separation = math.hypot(dx,dy)
        a,b = c+r,f+r
        along = (a*a-b*b+separation*separation)/(2*separation)
        height2 = a*a-along*along
        if height2 <= 0:
            raise GeometryError("camera.shoulder", "Flash lobe cannot form tangent concave shoulders.")
        height = math.sqrt(height2)
        join = Point2D(camera.x+(along*dx+height*dy)/separation,camera.y+(along*dy-height*dx)/separation)
        cap_end = _angle(camera,join)
        if not start < cap_end < 0:
            raise GeometryError("camera.shoulder", "Tangent shoulder would consume the exposed camera cap.")
        open_segments = [CircularArc(camera,c,start,cap_end-start)]
        first = cap_end+math.pi
    to_flash = _angle(join,flash)
    if not 0 < to_flash < first:
        raise GeometryError("camera.shoulder", "The exposed flash arc has no supported orientation.")
    return (*open_segments, CircularArc(join,r,first,to_flash-first),
            CircularArc(flash,f,to_flash-math.pi,math.pi-to_flash))


def _reflected_reversed(segment, y):
    def reflect(point):
        return Point2D(point.x,2*y-point.y)
    if isinstance(segment, CircularArc):
        return CircularArc(reflect(segment.center),segment.radius,
                           -segment.start_rad-segment.sweep_rad,segment.sweep_rad)
    return LineSegment(reflect(segment.end),reflect(segment.start))


def tangent_skeleton(first, second, flash, camera_radius, flash_radius, shoulder_radius, tolerance):
    top = _upper(first,flash,camera_radius,flash_radius,shoulder_radius,tolerance)
    reflected = Point2D(second.x,2*flash.y-second.y)
    bottom = _upper(reflected,flash,camera_radius,flash_radius,shoulder_radius,tolerance)
    lower = tuple(_reflected_reversed(piece,flash.y) for piece in reversed(bottom))
    c = camera_radius
    return Contour((*top,*lower,
                    CircularArc(second,c,math.pi/2,math.pi/2),
                    LineSegment(Point2D(second.x-c,second.y),Point2D(first.x-c,first.y)),
                    CircularArc(first,c,math.pi,math.pi/2)), tolerance)


def _trim(curve, start_distance, end_distance, tolerance):
    length = curve.approx_length().value
    if start_distance+end_distance >= length-tolerance.geometric_mm:
        raise GeometryError("camera.transitionLength", "G2 transition consumes a supporting segment.")
    if isinstance(curve, CircularArc):
        return CircularArc(curve.center,curve.radius,curve.start_rad+curve.sweep_rad*start_distance/length,
                           curve.sweep_rad*(1-(start_distance+end_distance)/length))
    return LineSegment(curve.point(start_distance/length),curve.point(1-end_distance/length))


def shoulder_controls(a, b, length, tolerance):
    """Quintic Hermite transition with matching tangent and curvature at both ends."""
    start,end = a.end,b.start
    first,second = a.tangent(1,tolerance), b.tangent(0,tolerance)
    curvature0 = a.curvature_vector(1,tolerance)
    curvature1 = b.curvature_vector(0,tolerance)
    one,four = start+first*(length/5),end-second*(length/5)
    return (start,one,one+(one-start)+curvature0*(length*length/20),
            four+(four-end)+curvature1*(length*length/20),four,end)


def _bernstein(rows, t):
    n=len(rows)-1
    weights=tuple(math.comb(n,k)*(1-t)**(n-k)*t**k for k in range(n+1))
    return tuple(math.fsum(w*value for w,value in zip(weights,axis)) for axis in zip(*rows))


def g2_seed(skeleton, length):
    tolerance = skeleton.tolerance
    pieces=skeleton.segments
    joins = tuple(min(a.curvature(1,tolerance),b.curvature(0,tolerance)) < -tolerance.curvature_per_mm
                  for a,b in zip(pieces,pieces[1:]+pieces[:1]))
    trimmed = tuple(_trim(piece,length if joins[i-1] else 0.,length if joins[i] else 0.,tolerance)
                    for i,piece in enumerate(pieces))
    for i,piece in enumerate(trimmed):
        count = max(1,math.ceil(abs(piece.sweep_rad)/.025)) if isinstance(piece,CircularArc) else 1
        for step in range(count):
            t = step/count
            yield piece.point(t),-piece.left_normal(t,tolerance)
        if joins[i]:
            poles = shoulder_controls(piece,trimmed[(i+1)%len(trimmed)],2*length,tolerance)
            diffs = tuple((b-a).coords for a,b in zip(poles,poles[1:]))
            xy = tuple(point.coords for point in poles)
            for step in range(80):
                t = step/80
                yield Point2D(*_bernstein(xy,t)),-Vector2D(*_bernstein(diffs,t)).normalized(tolerance).left_normal()


def extend_lobe(point, normal, flash_x, radius, extension, tolerance):
    u = min(1.,max(0.,(point.x-flash_x)/radius))
    smooth = u**3*(10+u*(-15+6*u))
    jacobian = 1+extension/radius*30*u*u*(1-u)**2
    return Point2D(point.x+extension*smooth,point.y),Vector2D(normal.x/jacobian,normal.y).normalized(tolerance)


def resample(rows, count, tolerance):
    closed=(*rows,rows[0])
    lengths=[0.]
    for a,b in zip(closed,closed[1:]):
        edge = a[0].distance_to(b[0])
        if edge <= tolerance.geometric_mm:
            raise GeometryError("camera.station", "Asymmetric seed contains an unresolved chord.")
        lengths.append(lengths[-1]+edge)
    points,normals=[],[]
    for index in range(count):
        distance=index*lengths[-1]/count
        j=bisect_right(lengths,distance)-1
        a,n=closed[j]
        b,m=closed[j+1]
        fraction=(distance-lengths[j])/(lengths[j+1]-lengths[j])
        points.append(a.lerp(b,fraction))
        normals.append((n+(m-n)*fraction).normalized(tolerance))
    return tuple(points),tuple(normals)


@dataclass(frozen=True, slots=True)
class AsymmetricDimensions:
    camera_radius: float
    camera_span: float
    flash_radius: float
    flash_extension: float
    flash_shift: Point2D
    shoulder_radius: float
    transition_length: float
    stations: int


@dataclass(frozen=True, slots=True)
class AsymmetricContour:
    poles: tuple[Point2D, ...]
    directions: tuple[Vector2D, ...]
    tolerance: TolerancePolicy
    dimensions: AsymmetricDimensions | None = None

    def contour(self, distance=0.) -> Contour:
        spline=PeriodicCubicSpline(tuple(p+n*distance for p,n in zip(self.poles,self.directions,strict=True)))
        return Contour(tuple(spline.span(i) for i in range(len(self.poles))),self.tolerance)


def generate(axis, flash, dimensions, tolerance):
    d=dimensions
    c,span,f,extension,r,trim=(finite(value) for value in (
        d.camera_radius,d.camera_span,d.flash_radius,d.flash_extension,d.shoulder_radius,d.transition_length))
    if min(c,span,f,r,trim) <= tolerance.geometric_mm or extension < 0 or (
        type(d.stations) is not int or not 48 <= d.stations <= 512
    ):
        raise GeometryError("camera.asymmetricDimensions", "Asymmetric radii, span or station count are outside the supported family.")
    a,b=axis
    if abs(a.x-b.x)>tolerance.geometric_mm or not a.y < b.y or not isinstance(d.flash_shift,Point2D):
        raise GeometryError("camera.asymmetricLayout", "The strategy needs two aligned vertical lens centers.")
    x,y=a.x,(a.y+b.y)/2
    first,second=Point2D(x,y-span/2),Point2D(x,y+span/2)
    lobe=flash+Vector2D(*d.flash_shift.coords)
    if lobe.x <= x or not first.y < lobe.y < second.y:
        raise GeometryError("camera.asymmetricLayout", "Flash must lie alongside the vertical capsule between its caps.")
    skeleton=tangent_skeleton(first,second,lobe,c,f,r,tolerance)
    rows=tuple(extend_lobe(p,n,lobe.x,f,extension,tolerance) for p,n in g2_seed(skeleton,trim))
    poles,normals=resample(rows,d.stations,tolerance)
    return AsymmetricContour(poles,normals,tolerance,d)


def fit_manual(axis, flash, dimensions, manual: ManualOpening, tolerance):
    if manual.height <= 2*dimensions.camera_radius:
        raise GeometryError("camera.dimensions", "Target height must leave a vertical camera span.")
    # Width is fitted with lobe travel; height uses capsule span. Neither
    # axis of the completed outline is scaled. Small coupling is caused by
    # periodic resampling. Every trial rebuilds the tangent construction.
    size_tolerance=max(1e-5,tolerance.geometric_mm)
    d=dimensions
    for _ in range(12):
        candidate=generate(axis,flash,d,tolerance)
        bounds=candidate.contour().bounds()
        dx,dy=manual.width-bounds.size.x,manual.height-bounds.size.y
        if max(abs(dx),abs(dy)) <= size_tolerance:
            return replace(candidate,poles=tuple(p+(manual.center-bounds.minimum.lerp(bounds.maximum,.5))
                                                  for p in candidate.poles))
        extension=d.flash_extension+dx
        if extension < -size_tolerance:
            raise GeometryError("camera.dimensions", "Target width would require a negative flash extension.")
        d=replace(d,flash_extension=max(0.,extension),camera_span=d.camera_span+dy)
    raise GeometryError("camera.dimensions", "Target dimensions did not converge within the construction family.")
