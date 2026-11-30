"""Analytic rounded rectangles and parallel curves of unchanged topology."""

from dataclasses import dataclass
import math

from geometry_core import CircularArc, Contour, GeometryError, LineSegment, Point2D, TolerancePolicy
from geometry_core.units import finite


@dataclass(frozen=True, slots=True)
class RoundedRectangle:
    center: Point2D
    width: float
    height: float
    radius: float
    tolerance: TolerancePolicy

    def __post_init__(self):
        w,h,r=map(finite,(self.width,self.height,self.radius))
        if not isinstance(self.center,Point2D) or min(w,h,r) <= self.tolerance.geometric_mm or r>min(w,h)/2:
            raise GeometryError("camera.cornerRadius", "Radius must be positive and at most half the smaller dimension.")

    def offset(self, distance):
        d=finite(distance,"offset")
        if self.radius+d <= self.tolerance.geometric_mm:
            raise GeometryError("camera.offsetCollapse", "Inward rounded-rectangle offset consumes the corner radius.")
        return RoundedRectangle(self.center,self.width+2*d,self.height+2*d,self.radius+d,self.tolerance)

    def contour(self, distance=0.) -> Contour:
        shape=self if distance==0 else self.offset(distance)
        x,y=shape.center.coords
        u,v=shape.width/2-shape.radius,shape.height/2-shape.radius
        centers=(Point2D(x+u,y-v),Point2D(x+u,y+v),Point2D(x-u,y+v),Point2D(x-u,y-v))
        arcs=tuple(CircularArc(point,shape.radius,(i-1)*math.pi/2,math.pi/2) for i,point in enumerate(centers))
        curves=[]
        for arc,next_arc in zip(arcs,arcs[1:]+arcs[:1]):
            curves.append(arc)
            if arc.end.distance_to(next_arc.start)>self.tolerance.geometric_mm:
                curves.append(LineSegment(arc.end,next_arc.start))
        return Contour(tuple(curves),self.tolerance)
