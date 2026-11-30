"""Conservative Max-envelope body, cavity, rear face and retaining rim."""

from dataclasses import dataclass, fields

from geometry_core import (
    BoundingBox2D, BoundingBox3D, CircularArc, Contour, CubicBezier, GeometryError,
    LineSegment, Orientation, Point2D, Point3D, TolerancePolicy,
)
from geometry_core.units import finite
from geometry_core.contours import Curve2D

from .parallel import ConvexProfile, ParallelContour
from .parameters import BodyParameters, EngineeringConstraints


def curve(row, tolerance):
    kind = row["kind"]
    if kind == "line":
        return LineSegment(Point2D(**row["start"]), Point2D(**row["end"]))
    if kind == "arc":
        return CircularArc.through(*(Point2D(**row[key]) for key in ("start", "mid", "end")), tolerance)
    if kind == "cubicBezier":
        return CubicBezier(*(Point2D(**point) for point in row["controlPoints"]))
    raise GeometryError("profile.curve", f"Unsupported curve {kind}.")


@dataclass(frozen=True, slots=True)
class FactorySection:
    id: str
    plane: str
    offset: float
    segments: tuple[Curve2D, ...]
    evidence: str


@dataclass(frozen=True, slots=True)
class FactoryOutline:
    outline: ConvexProfile
    width: float
    height: float
    thickness: float
    corner_profiles: tuple[tuple[Curve2D, ...], ...]
    sections: tuple[FactorySection, ...]
    evidence: tuple[str, ...]

    def straight_range(self, side: str) -> tuple[float, float]:
        if side not in ("left", "right"):
            raise GeometryError("body.side", "The straight side strategy supports left and right.")
        contour = self.outline.source
        x = 0. if side == "left" else self.width
        eps = contour.tolerance.geometric_mm
        limits = sorted(
            sorted((segment.start.y, segment.end.y))
            for segment in contour.segments
            if isinstance(segment, LineSegment) and
            abs(segment.start.x-x) <= eps and abs(segment.end.x-x) <= eps
        )
        if not limits or any(b[0]-a[1] > eps for a, b in zip(limits, limits[1:])):
            raise GeometryError("body.side", f"No continuous straight span on {side}.")
        return limits[0][0], limits[-1][1]


def read_outline(profile, tolerance: TolerancePolicy) -> FactoryOutline:
    coordinate = profile["coordinateFrame"]
    canonical = {
        "originRef": "rearGlassAtPlanTopLeft", "x": "rearViewRight", "y": "rearViewDown",
        "z": "towardFrontGlass", "depthFromRearGlass": "negativeZ", "lengthUnit": "mm", "angleUnit": "deg",
    }
    if any(coordinate.get(key) != value for key, value in canonical.items()):
        raise GeometryError("profile.datum", "A canonical millimeter PhoneProfile is required.")
    body = profile["body"]
    bounds = body["dimensions"]
    width, height, thickness = (finite(bounds[key], key) for key in ("width", "height", "thickness"))
    raw = body.get("outline")
    if not raw or raw.get("closed") is not True:
        raise GeometryError("profile.outline", "A closed factory outline is required.")
    c = Contour(tuple(curve(row, tolerance) for row in raw["segments"]), tolerance)
    # The contract uses the rear drawing's downwards Y for its winding label.
    orientation = "clockwise" if c.orientation() is Orientation.COUNTERCLOCKWISE else "counterclockwise"
    if raw.get("winding") != orientation:
        raise GeometryError("profile.winding", "Factory winding does not match the rear-view contour.")
    box = c.bounds()
    if min(width, height, thickness) <= 0 or any(
        abs(actual-expected) > tolerance.geometric_mm for actual, expected in
        zip((*box.minimum.coords, *box.maximum.coords), (0., 0., width, height))
    ):
        raise GeometryError("profile.bounds", "Factory outline disagrees with the declared extents.")
    corners = tuple(tuple(curve(row, tolerance) for row in item["segments"])
                    for item in body.get("cornerProfiles", ()))
    sections = tuple(FactorySection(item["id"], item["plane"], item["offset"],
                                   tuple(curve(row, tolerance) for row in item["segments"]),
                                   item["evidenceRef"]) for item in body.get("sections", ()))
    evidence = (bounds["evidenceRef"], raw["evidenceRef"], *(item.evidence for item in sections),
                *(item["evidenceRef"] for item in body.get("cornerProfiles", ())))
    return FactoryOutline(ConvexProfile.certify(c), width, height, thickness, corners, sections, evidence)


@dataclass(frozen=True, slots=True)
class BodyPlan:
    factory: FactoryOutline
    cavity: ParallelContour
    outer: ParallelContour
    rear_face: ParallelContour
    cavity_floor: ParallelContour
    screen_opening: ParallelContour
    bbox: BoundingBox3D
    wall_top_z: float
    rim_top_z: float
    rear_z: float
    floor_z: float
    wall_height: float
    supports: tuple[tuple[str, BoundingBox3D], ...]
    fit_x: float
    fit_y: float
    back_thickness: float
    wall_thickness: float
    screen_lip_radius: float
    inner_transition_radius: float
    outer_transition_radius: float


def build_body(factory: FactoryOutline, p: BodyParameters, limits: EngineeringConstraints) -> BodyPlan:
    for field in fields(p):
        value = getattr(p, field.name)
        if field.name == "wall_height" and value is None:
            continue
        if finite(value, field.name) < 0:
            raise GeometryError("body.dimension", f"{field.name} must be nonnegative.")
    tol = factory.outline.source.tolerance
    if p.fit_x != p.fit_y:
        raise GeometryError("offset.anisotropic", "The current body strategy requires equal X/Y clearances.")
    fit = p.fit_x
    if min(p.wall, p.back) < limits.minimum_web-limits.legacy_coordinate_mm:
        raise GeometryError("body.thickness", "Wall or rear panel is below the minimum web.")
    if min(p.inner_radius, p.outer_radius, p.rim_height, p.rim_radius) <= 2*limits.probe_inset:
        raise GeometryError("body.radius", "Missing usable wall or rim transition.")
    if p.inner_radius >= p.rear_air-tol.geometric_mm or p.outer_radius >= min(p.back, fit+p.wall) or (
        p.rim_radius >= min(p.rim_height, p.wall+p.rim_inset)
    ):
        raise GeometryError("body.fillet", "Transition consumes adjacent material or reaches the phone.")
    if not 0 < p.support_inset or not 0 <= p.support_start < p.support_end <= factory.height:
        raise GeometryError("body.support", "Support-pad dimensions are invalid.")
    for side in ("left","right"):
        low, high = factory.straight_range(side)
        if not low-tol.geometric_mm <= p.support_start < p.support_end <= high+tol.geometric_mm:
            raise GeometryError("body.support", "Support pad reaches an unaudited plan corner.")
    for section in factory.sections:
        if section.plane == "xz":
            witnesses = (point for curve in section.segments for point in (curve.start,curve.end))
            if any(0 <= point.x < p.support_inset-tol.geometric_mm and
                   0 < point.y < p.support_top-tol.geometric_mm for point in witnesses):
                raise GeometryError("body.supportPhone", "Support pad crosses an observed housing section.")

    floor, rear = -p.rear_air, -p.rear_air-p.back
    minimum_top = factory.thickness + p.front_clearance
    wall_top = minimum_top if p.wall_height is None else floor + p.wall_height
    if wall_top < minimum_top-tol.geometric_mm:
        raise GeometryError("body.phone", "The screen lip would violate the front clearance.")
    rim = wall_top + p.rim_height
    make = factory.outline.offset
    cavity, exterior = make(fit), make(fit+p.wall)
    rear_face, floor_face, screen = make(fit+p.wall-p.outer_radius), make(fit-p.inner_radius), make(fit-p.rim_inset)
    bounds = exterior.bounds()
    bbox = BoundingBox3D(Point3D(*bounds.minimum.coords, rear), Point3D(*bounds.maximum.coords, rim))
    # The supports contact the rounded inner housing deliberately. Their
    # phone/glass separation remains a BRep check for the true 3D shape.
    sx = fit+p.wall/2
    pads = (
        ("left", BoundingBox3D(Point3D(-sx, p.support_start, floor),
                               Point3D(p.support_inset, p.support_end, p.support_top))),
        ("right", BoundingBox3D(Point3D(factory.width-p.support_inset, p.support_start, floor),
                                Point3D(factory.width+sx, p.support_end, p.support_top))),
    )
    return BodyPlan(factory,cavity,exterior,rear_face,floor_face,screen,bbox,wall_top,rim,rear,floor,
                    wall_top-floor,pads,fit,fit,p.back,p.wall,p.rim_radius,p.inner_radius,p.outer_radius)
