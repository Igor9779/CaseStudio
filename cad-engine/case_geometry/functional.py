"""Factory-driven envelopes for merged and separate open access zones."""

from dataclasses import dataclass, fields
import math

from geometry_core import BoundingBox2D, GeometryError, Point2D, Unit, convert
from geometry_core.units import finite

from .parameters import OpeningWindow
from .transitions import OpeningTransitions, build_transitions


@dataclass(frozen=True, slots=True)
class AccessEnvelope:
    id: str
    role: str
    side: str
    low: float
    high: float
    bottom_z: float
    evidence: str


@dataclass(frozen=True, slots=True)
class OpeningPlan:
    name: str
    side: str
    low: float
    high: float
    start: float
    end: float
    lip_z: float
    floor_z: float
    cut_depth: float
    tool_outward: float
    minimum_clearance: float
    corner_ligament: float
    corner_projection: float | None
    access: tuple[AccessEnvelope, ...]
    transitions: OpeningTransitions
    bend_footprint: BoundingBox2D
    support_footprint: BoundingBox2D | None

    @property
    def features(self):
        return tuple(dict.fromkeys(envelope.id for envelope in self.access))


def footprint(side, body, low, high, inner, outer):
    if side == "bottom":
        a, b = Point2D(low,body.factory.height+inner), Point2D(high,body.factory.height+outer)
    elif side == "left":
        a, b = Point2D(-outer,low), Point2D(-inner,high)
    else:
        a, b = Point2D(body.factory.width+inner,low), Point2D(body.factory.width+outer,high)
    return BoundingBox2D(a,b)


def box_gap(first, second):
    return math.hypot(*(max(0., a-d, c-b) for a,b,c,d in zip(
        first.minimum.coords, first.maximum.coords, second.minimum.coords, second.maximum.coords)))


def _keepout(feature, keepouts, plane, applicability=None):
    selected = [keepouts[key] for key in feature.get("keepoutIds", ()) if key in keepouts and
                keepouts[key].get("footprintPlane") == plane and
                (applicability is None or keepouts[key].get("applicability") == applicability)]
    if len(selected) != 1 or "footprint" not in selected[0]:
        raise GeometryError("access.keepout", f"No unique supported access envelope for {feature['id']}.")
    return selected[0]


def _inputs(phone, b, p):
    keepouts = {item["id"]:item for item in phone.get("keepouts", ())}
    groups = []
    for button in phone.get("buttons", ()):
        side = button["side"]
        if side not in ("left", "right"):
            raise GeometryError("access.side", f"Unsupported button face {side}.")
        center = button["center"]
        e = p.functional_clearance+p.side_extra
        if button["role"] != "camera-control":
            half = button["length"]/2+e
            envelope = AccessEnvelope(button["id"],button["role"],side,center["y"]-half,center["y"]+half,
                                      center["z"]-button["width"]/2-e,button["evidenceRef"])
            groups.append((side,envelope.low,envelope.high,(envelope,),None))
            continue
        gate = _keepout(button,keepouts,"yz","standard")
        f = gate["footprint"]
        if "flareAngleFromSurface" not in gate or "cornerRadius" not in f:
            raise GeometryError("access.keepout", "Camera Control needs a flare angle and corner radius.")
        angle = convert(gate["flareAngleFromSurface"],Unit.DEG,Unit.RAD)
        if not 0 < angle < math.pi/2:
            raise GeometryError("access.flare", "Camera Control flare angle is outside the supported quadrant.")
        flare = max(p.control_min_flare,(b.fit_x+b.wall)/math.tan(angle))
        x, z = f["center"]["x"],f["center"]["y"]
        reach = f["width"]/2+flare+e
        radius = f["cornerRadius"]+e
        spring = z-f["height"]/2+f["cornerRadius"]
        bottom = max(0.,spring-radius)
        if radius <= 0 or radius > reach or spring < bottom:
            raise GeometryError("access.control", "Camera Control envelope has unusable rounded bands.")
        bands = []
        for i in range(33):
            low = bottom+(spring-bottom)*i/32
            high = bottom+(spring-bottom)*min(i+1,32)/32
            inset = radius-math.sqrt(max(0.,radius**2-(spring-high)**2))
            bands.append(AccessEnvelope(button["id"],button["role"],side,x-reach+inset,x+reach-inset,
                                        low,gate["evidenceRef"]))
        groups.append((side,x-reach,x+reach,tuple(bands),None))

    port_datums = []
    for port in phone.get("ports", ()):
        if port["face"] != "bottom":
            raise GeometryError("access.side", f"Unsupported connector face {port['face']}.")
        gate = _keepout(port,keepouts,"xz")
        f = gate["footprint"]
        x,z = f["center"]["x"],f["center"]["y"]
        port_datums.append(z)
        half, floor = f["width"]/2+p.functional_clearance,z-f["height"]/2-p.functional_clearance
        allocated = AccessEnvelope(port["id"],port["connector"],"bottom",x-half-p.bottom_extra,
                                   x+half+p.bottom_extra,floor-p.bottom_extra,gate["evidenceRef"])
        reach = half+p.cutout_radius+p.bottom_extra
        groups.append(("bottom",x-reach,x+reach,(allocated,),floor))

    for acoustic in (*phone.get("acousticGroups", ()),*phone.get("speakers", ()),*phone.get("microphones", ())):
        face = acoustic["face"]
        if face in ("front","rear"):
            continue  # forwarded as unapplied factory features, not covered by a side cut
        if face != "bottom" or "diameter" not in acoustic:
            raise GeometryError("access.acoustic", f"Unsupported acoustic footprint {acoustic['id']}.")
        centers = acoustic.get("projectedXInterval")
        if centers is None:
            position = acoustic.get("center")
            if position is None:
                raise GeometryError("access.acousticDatum", "Bottom acoustic access needs a center or group interval.")
            a,bound,z = position["x"],position["x"],position["z"]
        else:
            if len(set(port_datums)) != 1:
                raise GeometryError("access.acousticDatum", "A projected group requires a unique bottom Z datum.")
            a,bound,z = centers["start"],centers["end"],port_datums[0]
        half = acoustic["diameter"]/2+p.functional_clearance+p.bottom_extra
        envelope = AccessEnvelope(acoustic["id"],acoustic.get("role","acoustic-group"),"bottom",
                                  a-half,bound+half,z-half,acoustic["evidenceRef"])
        groups.append(("bottom",envelope.low,envelope.high,(envelope,),None))
    return groups


_LABELS = {"left":"Side Button and Camera Control","right":"Action and Volume","bottom":"USB-C and acoustics"}


def plan_openings(phone, body, b, p, limits):
    eps, tol, minimum = limits.probe_inset, limits.legacy_coordinate_mm, limits.minimum_web
    for field in fields(p):
        if field.name not in ("strategy","windows") and finite(getattr(p,field.name),field.name) < 0:
            raise GeometryError("access.parameter", f"{field.name} must be nonnegative.")
    if p.strategy not in ("mergedOpen","separateOpen"):
        raise GeometryError("access.strategy", "This opening strategy is planned, without geometric support.")
    if not isinstance(p.windows,tuple) or any(not isinstance(w,OpeningWindow) for w in p.windows):
        raise GeometryError("access.window", "Expected a tuple of explicit engineering windows.")
    windows = {w.zone:w for w in p.windows}
    if len(windows) != len(p.windows):
        raise GeometryError("access.window", "An explicit opening window is repeated.")
    if min(minimum,p.overrun,p.transition,b.inner_radius) <= 2*eps:
        raise GeometryError("access.resolve", "Transition, bend, web and overrun must exceed the probe insets.")
    if min(b.wall,b.back)+b.inner_radius <= b.outer_radius+2*eps:
        raise GeometryError("access.bend", "Inner bend and panel do not clear the exterior fillet.")
    widths = [x["width"]/2 for x in phone.get("buttons", ()) if x["role"] != "camera-control"]
    if not 2*eps < p.cutout_radius or (widths and p.cutout_radius > min(widths)+p.functional_clearance+tol):
        raise GeometryError("access.radius", "Cutout radius would obstruct the button capsule.")

    source = _inputs(phone,b,p)
    groups = []
    for side in ("right","left","bottom"):
        records = [row for row in source if row[0] == side]
        if records:
            groups.extend((records,) if p.strategy == "mergedOpen" else ((item,) for item in records))
    plans = []
    for records in groups:
        side = records[0][0]
        envelopes = tuple(e for row in records for e in row[3])
        low, high = min(r[1] for r in records),max(r[2] for r in records)
        usb_floors = [r[4] for r in records if r[4] is not None]
        fit, floor = b.fit_x,body.floor_z
        control = any(e.role == "camera-control" for e in envelopes)
        lip, projection = floor+(p.control_lip if control else p.button_lip),None
        tool_outer = fit+b.wall+p.overrun
        depth = b.wall+b.rim_inset+2*p.overrun
        if control:
            depth = max(depth,tool_outer+limits.control_depth_reserve)
        if side == "bottom":
            if p.strategy == "mergedOpen":
                center = body.factory.width/2
                half = max(center-low,high-center)
                low,high = center-half,center+half
            depth += p.transition/2
            lip = min(floor+p.bottom_lip, *(f-p.bottom_extra-limits.bottom_access_reserve
                                           for f in usb_floors)) if usb_floors else floor+p.bottom_lip
            inset = fit+b.wall+p.cutout_radius
            valid = (inset,body.factory.width-inset)
        else:
            valid = body.factory.straight_range(side)
            if lip <= floor+b.inner_radius+eps:
                raise GeometryError("access.sideLip", "Side lip does not clear the transverse bend.")
        key = side if p.strategy == "mergedOpen" else envelopes[0].id
        window = windows.pop(key,None)
        if window:
            # Includes the rounded-tool reserve around USB, beyond the bare keepout.
            if window.low > low+tol or window.high < high-tol:
                raise GeometryError("access.window", "Explicit window truncates the allocated access.")
            low,high = window.low,window.high
        start,end = low-p.transition,high+p.transition
        ligament = min(start-valid[0],valid[1]-end)
        if ligament < minimum-tol:
            raise GeometryError("access.corner", f"The {side} transition reaches a housing corner.")
        if depth >= min(body.factory.width,body.factory.height) or high-low < 2*minimum or (
            not floor+4*eps < lip < body.rim_top_z-4*eps
        ):
            raise GeometryError("access.lip", "The opening cannot leave a continuous low lip.")
        if side == "bottom":
            rim = min(body.screen_opening.lower_edge_y(u) for u in (start,end))
            if body.factory.height+tool_outer-depth >= rim-eps:
                raise GeometryError("access.rim", "Bottom shoulder does not cut through the rounded rim.")
            projection = max(body.factory.height+fit-body.cavity.lower_edge_y(u) for u in (low,high))
            if projection > limits.bottom_corner_drift+tol:
                raise GeometryError("access.cornerProjection", "Bottom lip overlaps the rounded plan beyond tolerance.")
        if any(e.low < low-tol or e.high > high+tol or e.bottom_z < lip-tol for e in envelopes):
            raise GeometryError("access.obstruction", "The low lip or shoulder obstructs a functional envelope.")
        support = side != "bottom" and min(high,b.support_end)-max(low,b.support_start) > 2*eps
        transitions = build_transitions(body,b,p,(low,high,start,end,lip,depth),support)
        if transitions.transverse_material_lower < minimum-tol:
            raise GeometryError("access.transverseWeb", "Transverse cut cannot certify the minimum material.")
        bends = footprint(side,body,start,end,fit-b.inner_radius,tool_outer)
        pads = footprint(side,body,low,high,-b.support_inset-p.overrun,tool_outer) if support else None
        name = _LABELS[side] if p.strategy == "mergedOpen" else envelopes[0].id
        plans.append(OpeningPlan(name,side,low,high,start,end,lip,floor,depth,tool_outer,
                                 min(e.bottom_z-lip for e in envelopes),ligament,projection,envelopes,
                                 transitions,bends,pads))

    if windows:
        raise GeometryError("access.window", "An explicit window does not correspond to an opening.")
    for i, current in enumerate(plans):
        for other in plans[:i]:
            if box_gap(current.bend_footprint,other.bend_footprint) < minimum-tol:
                raise GeometryError("access.neighbor", "Open zones have intersecting or insufficient shoulder clearance.")
    return tuple(plans)
