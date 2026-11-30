"""Exact round-rectangle offsets and guarded V6.4 station-spline displacements."""

import math

from geometry_core import GeometryError, PeriodicCubicSpline

from .asymmetric import AsymmetricContour
from .clearance import Boundary
from .models import CameraCheck


def periodic_controls(values, index):
    a,b,c,d=(values[i%len(values)] for i in range(index-1,index+3))
    return (a/6+b*(2/3)+c/6,(2*b+c)/3,(b+2*c)/3,b/6+c*(2/3)+d/6)


def _split(rows):
    a,b,c,d=rows
    e,f,g=(a+b)/2,(b+c)/2,(c+d)/2
    h,i=(e+f)/2,(f+g)/2
    j=(h+i)/2
    return (a,e,h,j),(j,i,g,d)


def validate_normal_strip(shape, low, high):
    """Bound the Jacobian over each full cubic station strip and its offsets.

    The signed determinant is affine in offset. Derivative and normal lie
    within independent Bernstein hulls on each subinterval.
    """
    spline=PeriodicCubicSpline(shape.poles)
    minimum=math.inf
    eps=shape.tolerance.geometric_mm
    for index in range(len(shape.poles)):
        points=spline.span(index).control_points
        origin=points[0]
        p=tuple(point-origin for point in points)
        todo=[(p,periodic_controls(shape.directions,index),0)]
        while todo:
            rows,normals,depth=todo.pop()
            deltas=tuple(b-a for a,b in zip(rows,rows[1:]))
            normal_deltas=tuple(b-a for a,b in zip(normals,normals[1:]))
            bound=min(-((base+change*d).cross(normal)) for d in (low,high)
                      for base,change in zip(deltas,normal_deltas,strict=True) for normal in normals)
            if bound>eps:
                minimum=min(minimum,bound)
                continue
            if depth==8:
                raise GeometryError("camera.offsetJacobian", "Asymmetric station offsets can fold at this distance.",(index,))
            todo.extend((row,normal,depth+1) for row,normal in zip(_split(rows),_split(normals),strict=True))
    return minimum


def build_offsets(shape, requests, web, tolerance, wall):
    distances = {0., *(request.offset for request in requests)}
    if wall is not None:
        distances.add(wall)
    distances = sorted(distances)
    if isinstance(shape,AsymmetricContour):
        validate_normal_strip(shape,distances[0],distances[-1])
    contours={distance:shape.contour(distance) for distance in distances}
    boundaries={distance:Boundary.from_contour(contour) for distance,contour in contours.items()}
    checks=[]
    for a,b in zip(distances,distances[1:]):
        inner,outer=boundaries[a],boundaries[b]
        if not outer.contains(inner.points[0]):
            raise GeometryError("camera.offsetNesting", "Successive contours are not nested.")
        # Analytic for rounded rectangles. The station-spline law needs an
        # independently measured lower bound between complete boundaries.
        if isinstance(shape,AsymmetricContour):
            error=inner.error+outer.error
            gap=outer.lower_separation(inner.edges,tolerance,error+tolerance.geometric_mm)-error
            if gap<=0:
                raise GeometryError("camera.offsetNesting", "Station offsets are not separable at the specified resolution.")
    if wall is None:
        return contours, boundaries, ()
    if isinstance(shape,AsymmetricContour):
        free,out=boundaries[0.],boundaries[wall]
        gap=out.lower_separation(free.edges,tolerance)-out.error-free.error
        method="stationSplineBoundaryLowerBound"
    else:
        gap=wall
        method="analyticNormalOffset"
    if gap<web:
        raise GeometryError("camera.wallThickness", f"Planar web lower bound {gap:.6g} mm < {web:.6g} mm.")
    checks.append(CameraCheck("minimumPlanarWall",gap,web,method))
    return contours,boundaries,tuple(checks)
