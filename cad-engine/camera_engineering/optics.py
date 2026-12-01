"""Documented meridians, conditional circular envelopes and bounded surface probes."""

from dataclasses import dataclass
import heapq
from itertools import count
import math

from camera_geometry.clearance import Boundary
from geometry_core import Point2D

from .report import Finding
from .surfaces import optical_faces, xy_projection


@dataclass(frozen=True, slots=True)
class Meridian:
    azimuth: float
    origin: float
    base_radius: float
    stages: tuple[tuple[float, float], ...]

    def radius(self, depth):
        length = max(0., depth-self.origin)
        return self.base_radius + sum(
            max(0., min(length, self.stages[i+1][0] if i+1 < len(self.stages) else length)-start)*slope
            for i, (start, slope) in enumerate(self.stages)
        )


def read_meridians(phone, feature_id):
    source = next((row for row in phone.get("opticalEnvelopes", ()) if row["featureId"] == feature_id), None)
    if source is None or source.get("datum") not in ("frontGlass", "rearGlass"):
        return (), ()
    datum = phone["body"]["dimensions"]["thickness"] if source["datum"] == "frontGlass" else 0.
    meridians = []
    for row in source.get("meridians", ()):
        stages = tuple((stage["startDepth"], math.tan(math.radians(stage["fullAngle"]/2)))
                       for stage in row["stages"] if 0. < stage["fullAngle"] < 180.)
        if (len(stages) != len(row["stages"]) or not stages or stages[0][0] != 0 or
                any(a[0] >= b[0] for a, b in zip(stages, stages[1:]))):
            return (), ()
        azimuth = math.radians(row["azimuth"])
        meridians.append(Meridian(azimuth, row["baseOffset"]-datum, row["baseRadius"], stages))
    return tuple(meridians), (source["evidenceRef"],)


def documented_features(phone):
    """Enumerate recorded rear features. Absence of an ID is never evidence of a clear sensor."""
    seen = set()
    groups = []
    for platform in phone.get("cameraPlatforms", ()):
        groups.extend((kind, row) for kind, field in (
            ("lens", "lenses"), ("flash", "flashes"), ("microphone", "microphones"), ("sensor", "sensors"),
        ) for row in platform.get(field, ()))
    groups.extend((kind, row) for kind, field in (("microphone", "microphones"), ("sensor", "sensors"))
                  for row in phone.get(field, ()) if row.get("face") == "rear")
    for kind, row in groups:
        if row["id"] not in seen:
            seen.add(row["id"])
            yield kind, row


@dataclass(frozen=True, slots=True)
class Contact:
    clearance: float
    xyz: tuple[float, float, float]
    material: str
    face: str
    azimuth: float
    model: str

    def details(self):
        return {"clearanceMm": self.clearance, "xyzMm": self.xyz, "outwardDepthMm": -self.xyz[2],
                "material": self.material, "surface": self.face, "azimuthDeg": self.azimuth,
                "penetrationMm": max(0., -self.clearance), "envelope": self.model}


def _axis_crossing(pt, x, y, angle):
    return (pt.y-y)*math.cos(angle)-(pt.x-x)*math.sin(angle)


def _meridian_witness(face, t0, t1, u0, u1, meridian, x, y, shift, min_depth):
    """Actual points on the surface intersecting a documented meridian plane."""
    points = []

    def p(t, u):
        a, b = face.rails(t)
        return a.lerp(b, u)

    for t in (t0, (t0+t1)/2, t1):
        a, b = p(t, u0), p(t, u1)
        ka, kb = (_axis_crossing(q, x, y, meridian.azimuth) for q in (a, b))
        if ka*kb < 0:
            points.append(a.lerp(b, ka/(ka-kb)))
        if abs(ka) < 1e-10:
            points.append(a)
        if abs(kb) < 1e-10:
            points.append(b)
    for u in (u0, (u0+u1)/2, u1):
        a, b = t0, t1
        aa, bb = (_axis_crossing(p(t, u), x, y, meridian.azimuth) for t in (a, b))
        if aa*bb >= 0:
            continue
        for _ in range(31):
            mid = (a+b)/2
            value = _axis_crossing(p(mid, u), x, y, meridian.azimuth)
            if aa*value <= 0:
                b = mid
            else:
                a, aa = mid, value
        points.append(p((a+b)/2, u))
    return tuple(_contact(q, face, x, y, meridian.radius(-q.z+shift), shift, "documentedMeridian")
                 for q in points if -q.z+shift >= max(meridian.origin, min_depth))


def _contact(point, face, x, y, radius, shift, model):
    dx, dy = point.x-x, point.y-y
    return Contact(math.hypot(dx, dy)-radius, (point.x, point.y, point.z-shift),
                   face.material, face.role, math.degrees(math.atan2(dy, dx)) % 360, model)


def scan_surfaces(faces, center, radius, start, meridians=(), axial_shift=0., *, budget=420):
    """Bound the signed radial margin across continuous two-parameter patches.

    Each bound uses the XY segment at the centre parameter, the derivative
    bounds of its rails, and the greatest possible outward depth. Subdivide
    both directions where the bound cannot resolve the observed minimum.
    """
    x, y = center
    heap, serial = [], count()
    measured = meridian_contact = None
    components = {}

    def patch(face, t0, t1, u0, u1, split_depth):
        nonlocal measured, meridian_contact
        mid = (t0+t1)/2
        left, right = face.rails(mid)
        a, b = left.lerp(right, u0), left.lerp(right, u1)
        dx = max(face.xy_speed)*(t1-t0)/2
        dz = max(face.axial_speed)*(t1-t0)/2
        shift = axial_shift if face.material == "camera-frame" else 0.
        lo, hi = face.interval
        depth_hi = min(hi, -min(a.z, b.z)+dz) + shift
        if depth_hi < start:
            return
        nearest = a.lerp(b, xy_projection(a, b, x, y))
        lower = math.hypot(nearest.x-x, nearest.y-y)-dx-radius(depth_hi)
        for point in (a, nearest, b):
            depth = -point.z+shift
            if depth >= start:
                value = _contact(point, face, x, y, radius(depth), shift, "outerEnvelope")
                part = (face.material, face.role)
                if part not in components or value.clearance < components[part].clearance:
                    components[part] = value
                if measured is None or value.clearance < measured.clearance:
                    measured = value
        if meridians and (lower <= .07 or meridian_contact is None) and (split_depth == 0 or lower <= 0.):
            for meridian in meridians:
                # Cheap support test excludes planes which cannot cross this patch.
                da, db = (_axis_crossing(p, x, y, meridian.azimuth) for p in (a, b))
                if min(da, db) > dx or max(da, db) < -dx:
                    continue
                for contact in _meridian_witness(face, t0, t1, u0, u1, meridian, x, y, shift, start):
                    if meridian_contact is None or contact.clearance < meridian_contact.clearance:
                        meridian_contact = contact
        heapq.heappush(heap, (lower, next(serial), face, t0, t1, u0, u1, split_depth))

    for face in faces:
        patch(face, 0., 1., 0., 1., 0)
    for _ in range(budget):
        if not heap or measured is None or measured.clearance-heap[0][0] <= .02:
            break
        lower, serial_id, face, t0, t1, u0, u1, level = heapq.heappop(heap)
        if level >= 16:
            heapq.heappush(heap, (lower, serial_id, face, t0, t1, u0, u1, level))
            break
        if level % 2 == 0:
            mid = (t0+t1)/2
            patch(face, t0, mid, u0, u1, level+1)
            patch(face, mid, t1, u0, u1, level+1)
        else:
            mid = (u0+u1)/2
            patch(face, t0, t1, u0, mid, level+1)
            patch(face, t0, t1, mid, u1, level+1)
    return (heap[0][0] if heap else None, measured, meridian_contact,
            {f"{part}.{face}": row.details() for (part, face), row in components.items()})


def check_optics(phone, plan, layers, options):
    faces = tuple(optical_faces(plan, layers))
    openings = {layer.role: Boundary.from_contour(layer.aperture) for layer in layers}
    stock = plan.body.body.rear_face.discretize()
    results, details = [], {}
    shift = max(plan.frame.groove.axial_clearance_mm/2, options.axial_shift_reserve) if plan.frame else 0.
    features = tuple(documented_features(phone))
    for kind, feature in features:
        id_ = feature["id"]
        key = f"optics.{kind}.{id_}"
        center_info = feature.get("center") or {}
        evidence = (feature["evidenceRef"],) if feature.get("evidenceRef") else ()
        if not all(field in center_info for field in ("x", "y")) or not feature.get("diameter", 0.) > 0:
            results.append(Finding(key, "opticalClearance", "inconclusive", "sourceCoverage", "unknown",
                                   "The documented feature lacks its centre or physical diameter.", sources=evidence))
            continue
        center = (center_info["x"], center_info["y"])
        point = Point2D(*center)
        inside_stock = sum(
            (a.y > point.y) != (b.y > point.y) and
            point.x < a.x + (point.y-a.y)*(b.x-a.x)/(b.y-a.y)
            for a,b in zip(stock,stock[1:])
        ) % 2
        axis_blockers = [layer for layer in layers if inside_stock and
                         not openings[layer.role].contains(point) and
                         openings[layer.role].point_distance(point) > openings[layer.role].error]
        axis_clear = all(boundary.contains(point) for boundary in openings.values())
        meridians, optical_sources = read_meridians(phone, id_)
        maximum_bore = feature["diameter"]/2
        parts = tuple(layer.role for layer in layers) + (("camera-frame",) if plan.frame else ())
        if kind in ("lens", "microphone", "sensor"):
            lower, seen, _, components = scan_surfaces(faces, center, lambda _: maximum_bore, -math.inf, budget=120)
            geometry_id = f"{key}.physical" if kind == "lens" else key
            status = ("pass" if axis_clear and lower is not None and lower > 0 else
                      "fail" if seen and seen.clearance < 0 else "inconclusive")
            error = None if lower is None else seen.clearance-lower
            reason = "Through-access to the physical footprint. Acoustic or optical performance is separate."
            critical = seen.xyz if seen else None
            for layer in axis_blockers[:1]:
                boundary = openings[layer.role]
                status = "fail"
                critical = (*center, -(layer.low+layer.high)/2)
                lower = -boundary.point_distance(point)
                error = boundary.error
                reason = f"The feature axis is outside the opening of {layer.role}."
            results.append(Finding(geometry_id, "opticalClearance", status, "projectedCylinderAgainstRuledSurfaces",
                                   "engineeringBound", reason,
                                   parts, evidence, lower, 0., error=error,
                                   critical=critical, parameters=("openingPosition", "openingWidth")))
            details[geometry_id] = {"lowerMm": lower, "observed": seen.details() if seen else None,
                                    "surfaces": components, "requiredRadialChangeMm": max(0., -seen.clearance) if seen else None}
            if kind != "lens":
                continue
        if not meridians:
            if axis_blockers:
                layer = axis_blockers[0]
                certificate = openings[layer.role]
                results.append(Finding(key, "opticalClearance", "fail", "blockedOpticalAxis", "engineeringBound",
                                       f"The optical axis enters solid stock in {layer.role}.", parts, evidence,
                                       -certificate.point_distance(point), 0., error=certificate.error,
                                       critical=(*center,-(layer.low+layer.high)/2)))
                continue
            results.append(Finding(key, "opticalClearance", "inconclusive", "sourceCoverage", "unknown",
                                   "No documented optical meridians cover this feature.", parts, evidence,
                                   followup=("Acquire model-specific optical keepout geometry.",)))
            continue
        start = min(row.origin for row in meridians)
        min_depth = max(start, feature.get("glassProtrusion", start)) if kind == "lens" else start
        def bound(depth, meridians=meridians, bore=maximum_bore if kind == "flash" else 0.):
            return max(bore, *(row.radius(depth) for row in meridians))
        lower, measured, collision, components = scan_surfaces(faces, center, bound, min_depth, meridians, shift)
        target = options.flash_margin_mm if kind == "flash" else 0.
        blocked_origin = next((layer for layer in axis_blockers if layer.high > min_depth), None)
        # A positive result for the circular screen is conditional on its azimuth
        # model. A negative screen alone cannot prove intrusion into an actual ray.
        witness_collision = collision and collision.clearance < -1e-7 and -collision.xyz[2] >= min_depth
        status = "fail" if witness_collision or blocked_origin else "inconclusive"
        relevant = collision if witness_collision else measured
        obstruction = openings[blocked_origin.role] if blocked_origin and not witness_collision else None
        reason = ("A documented meridian intersects the surface." if witness_collision else
                  f"The optical axis enters solid stock in {blocked_origin.role}." if blocked_origin else
                  "Continuous engineering screen for the recorded meridians. Full factory azimuth coverage remains open.")
        results.append(Finding(key, "opticalClearance", status, "meridianWitnessAndContinuousOuterScreen",
                               "derivedFromManufacturer",
                               reason,
                               parts, evidence+optical_sources, collision.clearance if witness_collision else
                               -obstruction.point_distance(point) if obstruction else lower,
                               target, error=obstruction.error if obstruction else
                               None if lower is None or measured is None else measured.clearance-lower,
                               critical=(*center,-(max(blocked_origin.low,min_depth)+blocked_origin.high)/2)
                               if blocked_origin and not witness_collision else relevant.xyz if relevant else None,
                               parameters=("openingWidth", "openingPosition", "variableHeightProfile", "bevelWidth"),
                               followup=("Evaluate local opening, bevel or crest changes without losing body and Keepout margins.",
                                         "Validate the full azimuth envelope and test images or flash on hardware.")))
        if lower is not None:
            results.append(Finding(f"{key}.outer-screen", "opticalClearance",
                                   "pass" if axis_clear and lower >= target else "inconclusive", "continuousEngineeringEnvelope",
                                   "engineeringBound", "Clearance against the maximum documented radial law across the modeled solid.",
                                   parts, evidence+optical_sources, lower, target, error=measured.clearance-lower if measured else None,
                                   critical=measured.xyz if measured else None, mandatory=False))
        details[key] = {"lowerMm": lower, "estimatedAboveThresholdMm": None if lower is None else lower-target,
                        "observed": measured.details() if measured else None, "documentedMeridian": collision.details()
                        if collision else None, "surfaces": components,
                        "localRadialChangeMm": max(0., target-relevant.clearance) if relevant else None}
    if not any(kind == "flash" for kind, _ in features):
        results.append(Finding("optics.flash-source", "opticalClearance", "inconclusive", "sourceCoverage", "unknown",
                               "The profile has no documented rear flash status."))
    if not any(kind == "microphone" for kind, _ in features):
        results.append(Finding("optics.microphone-source", "opticalClearance", "inconclusive", "sourceCoverage", "unknown",
                               "The profile has no documented rear microphone status."))
    return tuple(results), details
