"""Layer occupancy in manufacturer sections and approximate off-axis RF volumes."""

from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass, field
import math

from geometry_core import Point2D
from camera_geometry.clearance import Boundary

from .report import Finding

STEP_Y = .20
STEP_Z = .05


def _intersect(a, b):
    return [(max(x,u), min(y,v)) for x,y in a for u,v in b if min(y,v) > max(x,u)]


def _subtract(a, b):
    for u, v in b:
        next_ = []
        for x, y in a:
            if y <= u or x >= v:
                next_.append((x, y))
            else:
                if x < u:
                    next_.append((x, u))
                if v < y:
                    next_.append((v, y))
        a = next_
    return a


def _merge(intervals):
    result = []
    for a, b in sorted(intervals):
        if result and a <= result[-1][1]:
            result[-1] = result[-1][0], max(b, result[-1][1])
        else:
            result.append((a, b))
    return result


def _scan(points, ys):
    crossings = [[] for _ in ys]
    for (x0, y0), (x1, y1) in zip(points, points[1:]+points[:1]):
        low, high = sorted((y0, y1))
        first, last = bisect_left(ys, low), bisect_left(ys, high)
        for i in range(first, last):
            crossings[i].append(x0+(ys[i]-y0)*(x1-x0)/(y1-y0))
    return tuple(tuple(zip(xs[::2], xs[1::2])) for xs in map(sorted, crossings))


def _frame_radials(sweep, crest, depth):
    g, b = sweep.groove, sweep.bevel
    if not g.inner_bottom_depth_mm <= depth <= crest:
        return None
    inside = b.width_at(crest)*max(0., (depth-b.start_depth_mm)/(crest-b.start_depth_mm))
    outside = g.flange_offset_mm
    if g.lower_contact_depth_mm <= depth < g.upper_contact_depth_mm:
        outside = g.root_offset_mm
    elif depth >= g.upper_contact_depth_mm:
        shoulder = g.outer_shoulder_depth_mm or g.upper_contact_depth_mm
        if depth > shoulder:
            fraction = (depth-shoulder)/(crest-shoulder)
            outside += (b.outside_rim_offset_mm-outside)*fraction
    return inside, outside


def _frame_rows(sweep, sections, ys, depth):
    if not sweep or depth < sweep.groove.inner_bottom_depth_mm or depth > sweep.height.maximum_depth:
        return ((),)*len(ys)
    points = []
    for s in sections:
        radii = _frame_radials(sweep, s.crest_depth_mm, depth)
        points.append(tuple((s.anchor+s.displacement*r).coords for r in radii) if radii else None)
    if all(point is not None for point in points):
        outer = _scan(tuple(p[1] for p in points), ys)
        inner = _scan(tuple(p[0] for p in points), ys)
        return tuple(_subtract(o, i) for o, i in zip(outer,inner,strict=True))
    start = points.index(None)
    groups, run = [], []
    for point in points[start+1:]+points[:start+1]:
        if point is not None:
            run.append(point)
        elif run:
            if len(run) > 1:
                groups.append(tuple(p[1] for p in run)+tuple(p[0] for p in reversed(run)))
            run = []
    rows = [_scan(poly, ys) for poly in groups]
    return tuple(_merge([pair for group in rows for pair in group[i]]) for i in range(len(ys)))


def _round_rect_row(footprint, y, extra):
    c = footprint["center"]
    r0 = footprint.get("cornerRadius", 0.)
    r = r0+extra
    x_core = footprint["width"]/2-r0
    y_core = footprint["height"]/2-r0
    dy = max(0., abs(y-c["y"])-y_core)
    if dy > r:
        return ()
    extent = x_core+math.sqrt(max(0., r*r-dy*dy))
    return ((c["x"]-extent,c["x"]+extent),)


@dataclass(slots=True)
class Region:
    volume: float = 0.
    areas: dict = field(default_factory=lambda: defaultdict(float))
    extents: list = field(default_factory=list)

    def add(self, intervals, y, depth, dz):
        for lo, hi in intervals:
            area = (hi-lo)*STEP_Y
            self.volume += area*dz
            self.areas[depth] += area
            p = (lo,y,depth-dz/2)
            q = (hi,y,depth+dz/2)
            if not self.extents:
                self.extents = [list(p),list(q)]
            else:
                for i in range(3):
                    self.extents[0][i] = min(self.extents[0][i],p[i])
                    self.extents[1][i] = max(self.extents[1][i],q[i])

    def report(self):
        return {"volumeMm3": self.volume, "maximumSliceAreaMm2": max(self.areas.values(),default=0.),
                "boundsXYDepthMm": self.extents or None}


def _calc_zone(zone, plan, layers, sections):
    footprint = zone["footprint"]
    cy = footprint["center"]["y"]
    slope = math.tan(math.radians(zone["fullSectionAngle"]/2))
    max_depth = max(*(layer.high for layer in layers), plan.frame.height.maximum_depth if plan.frame else 0.)
    steps = math.ceil((footprint["height"]/2+max_depth*slope)/STEP_Y)
    ys = [cy+i*STEP_Y for i in range(-steps, steps+1)]
    cut_rows = {layer.role: _scan(tuple(p.coords for p in layer.aperture.discretize())[:-1],ys) for layer in layers}
    contour = Boundary.from_contour(plan.camera.aperture)
    cut_bounds = {layer.role: Boundary.from_contour(layer.aperture) for layer in layers
                  if layer.aperture != plan.camera.aperture}
    proof, regions = None, defaultdict(Region)
    stock_rows = _scan(tuple(p.coords for p in plan.body.body.rear_face.discretize())[:-1], ys)
    envelope = max((section.bounds.maximum.x for section in plan.camera.sections), default=0.)
    pocket = plan.body.magnets
    magnetic_rows = {}
    if pocket:
        for name, part in (("ring",pocket.ring), ("alignment",pocket.alignment)):
            outer = _scan(tuple(p.coords for p in part.outline.discretize())[:-1],ys)
            inner = _scan(tuple(p.coords for p in part.inner.discretize())[:-1],ys) if part.inner else ((),)*len(ys)
            magnetic_rows[name] = tuple(_subtract(a,b) for a,b in zip(outer,inner,strict=True))
    positions = {0., max_depth}
    positions.update(z for layer in layers for z in (layer.low,layer.high))
    if pocket:
        positions.update((-pocket.pocket_face_z-pocket.protrusion_with_adhesive,-pocket.pocket_floor_z))
    if plan.frame:
        g = plan.frame.groove
        positions.update((g.inner_bottom_depth_mm,g.lower_contact_depth_mm,g.upper_contact_depth_mm))
    depths = sorted(z for z in positions if 0 <= z <= max_depth)
    for a,b in zip(depths,depths[1:]):
        count = max(1, math.ceil((b-a)/STEP_Z))
        dz = (b-a)/count
        for k in range(count):
            d = a+(k+.5)*dz
            active_layers = [layer for layer in layers if layer.low < d < layer.high]
            frame_rows = _frame_rows(plan.frame, sections, ys, d)
            for i,y in enumerate(ys):
                rf = _round_rect_row(footprint,y,d*slope)
                if not rf:
                    continue
                removed = []
                for layer in active_layers:
                    cut = _intersect(_intersect(cut_rows[layer.role][i],stock_rows[i]),rf)
                    regions[f"{layer.role}.removed"].add(cut,y,d,dz)
                    removed.extend(cut)
                removed = _merge(removed)
                frame = _intersect(frame_rows[i],rf)
                regions["frame.added"].add(frame,y,d,dz)
                regions["dielectric.void"].add(_subtract(removed,frame),y,d,dz)
                regions["dielectric.replaced"].add(_intersect(removed,frame),y,d,dz)
                regions["dielectric.added"].add(_subtract(frame,removed),y,d,dz)
                if pocket and -pocket.pocket_face_z-pocket.protrusion_with_adhesive < d < -pocket.pocket_floor_z:
                    for name, rows in magnetic_rows.items():
                        regions[f"magnet.{name}"].add(_intersect(rf,rows[i]),y,d,dz)
                if y == cy and proof is None and removed:
                    control_x = footprint["center"]["x"] + footprint["width"]/4
                    if (control_x <= envelope+.02 or not any(lo+.02 < control_x < hi-.02 for lo, hi in stock_rows[i])
                            or any(lo <= control_x <= hi for rows in magnetic_rows.values() for lo, hi in rows[i])):
                        continue
                    for start, end in removed:
                        x = (start+end)/2
                        p = Point2D(x,y)
                        # The aperture is definitely outside the frame, even
                        # above a flange, if this point is in the free throat.
                        known_empty = not plan.frame or (contour.contains(p) and contour.point_distance(p) > contour.error*2)
                        for layer in active_layers:
                            bound = cut_bounds.get(layer.role,contour)
                            if (known_empty and bound.contains(p) and bound.point_distance(p) > bound.error*2 and
                                    end-start > .02):
                                proof = {"xyzMm": (x,y,-d), "material": layer.role,
                                         "referenceStockXYZmm": (control_x,y,-d),
                                         "centralSectionYmm": cy, "intersectionSpanAtDepthMm": end-start}
                                break
                        if proof:
                            break
    return {"footprint": footprint, "centralSectionAngleDeg": zone["fullSectionAngle"],
            "offAxisMethod": "parallelRoundedFootprintEngineeringModel", "gridDyDzMm": (STEP_Y,STEP_Z),
            "areaAndVolumeErrorMm": None, "centralWitness": proof,
            "regions": {id_: info.report() for id_,info in regions.items()}}


def keepout_checks(phone, plan, layers, sections, verified):
    results, details = [], {}
    zones = [row for row in phone.get("keepouts", ()) if row["kind"] == "rf"]
    for zone in zones:
        label = "keepout.dielectricThickness" if zone["id"] == "rf.keepout-2" else f"keepout.dielectric.{zone['id']}"
        refs = (zone["evidenceRef"],)
        valid = (zone.get("datum") == "rearGlass" and zone.get("footprintPlane") == "xy" and
                 0 < zone.get("fullSectionAngle", 0) < 180 and "footprint" in zone)
        if not valid:
            results.append(Finding(label, "keepoutCompliance", "unsupported", "sourceCoverage", "unknown",
                                   "A rear XY footprint and documented central section are required.", sources=refs))
            continue
        result = _calc_zone(zone, plan, layers, sections)
        details[zone["id"]] = result
        witness = result["centralWitness"]
        archived = label == "keepout.dielectricThickness" and plan.keepout2 == "fail"
        fail = archived or bool(verified and witness and "uniformDielectricThickness" in zone.get("materialRules", ()))
        reason = ("The pinned archived check is a failure." if archived else
                  "The official central slice contains a verified loss of the original uniform stack." if fail else
                  "A checked source or a conclusive central witness is unavailable. Off-axis volumes are engineering estimates.")
        results.append(Finding(label, "keepoutCompliance", "fail" if fail else "inconclusive",
                               "drawingCentralSectionAndLayerOccupancy", "derivedFromManufacturer" if fail else "provisional",
                               reason, tuple(layer.role for layer in layers)+(("camera-frame",) if plan.frame else ()),
                               refs, result["regions"].get("dielectric.void",{}).get("volumeMm3",0.), 0., "mm3",
                               critical=tuple(witness["xyzMm"]) if witness else None,
                               parameters=("openingWidth", "openingPosition", "frameHeight", "leatherEnabled"),
                               followup=("Resolve material properties and verify RF performance. Volume is estimated.",)))
        results.append(Finding(f"keepout.material.{zone['id']}", "keepoutCompliance", "inconclusive",
                               "materialEvidence", "unknown",
                               "Dielectric and conductivity properties of installed finishes, adhesives and any frame are unverified.",
                               sources=refs, followup=("Measure material properties and verify magnetic inserts in the actual assembly.",)))
    if not zones:
        results.append(Finding("keepout.source", "keepoutCompliance", "inconclusive", "sourceCoverage", "unknown",
                               "No documented RF Keepout applicability or geometry is available for this profile."))
    return results, details
