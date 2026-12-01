"""Cross the source geometry and validation methods without mixing their metrics."""

from bisect import bisect_right
from hashlib import sha256
import json
import math

from witnesses_engineering import ROOT, archived_plan, candidate, inputs, read
from frame_fixtures import REAL_HEIGHT, audited_height
from parity import _mean, _pieces
from camera_engineering.optics import scan_surfaces
from camera_engineering.ray_trace import trace_flash_witness
from camera_engineering.surfaces import material_layers, optical_faces
from camera_geometry import FrameInputs, GrooveInputs
from camera_geometry.optical_profiles import read_meridians
from geometry_core import PeriodicCubicSpline, Point2D, Point3D


def flash_inputs(phone):
    flash = phone["cameraPlatforms"][0]["flashes"][0]
    meridians, _ = read_meridians(phone,flash["id"])
    center = Point2D(flash["center"]["x"],flash["center"]["y"])
    return center,meridians,flash["diameter"]/2


def legacy_flash(sweep, center, meridians, bore, dims):
    """V6.4 support-strip method on either input geometry."""
    crowns = sweep.height.controls
    stations = sweep.camera.spatial.stations
    inner = PeriodicCubicSpline(tuple(Point3D(s.anchor.x,s.anchor.y,h)
                                      for s,h in zip(stations,crowns,strict=True)))
    outer = PeriodicCubicSpline(tuple(
        Point2D(s.anchor.x+sweep.groove.flange_offset_mm*s.normal.x,
                s.anchor.y+sweep.groove.flange_offset_mm*s.normal.y)
        for s in stations))
    margin = float("inf")
    for first,second in zip(_pieces(inner),_pieces(outer),strict=True):
        a,b = _mean(first.control_points), _mean(second.control_points)
        leg = b-a
        fraction = max(0.,min(1.,(center-a).dot(leg)/leg.dot(leg)))
        axis = (a+leg*fraction-center).normalized()
        edges = tuple(Point2D(p.x,p.y) for p in first.control_points)+second.control_points
        support = min((p-center).dot(axis) for p in edges)
        depth = max(p.z for p in first.control_points)+dims["validated_shift"]+dims["section_tolerance"]
        margin = min(margin,support-max(bore,*(m.radius(depth) for m in meridians))-.05)
    return margin


def evaluate_flash(plan, source):
    center, meridians, bore = source
    shift = max(.025,plan.frame.groove.axial_clearance_mm/2)

    def radius(depth):
        return max(bore,*(m.radius(depth) for m in meridians))

    faces = tuple(optical_faces(plan,material_layers(plan,plan.body)))
    return scan_surfaces(faces,center.coords,radius,min(m.origin for m in meridians),meridians,shift)


def station_at_length(path, length):
    index = min(bisect_right(path.start_lengths,length)-1,len(path.start_lengths)-1)
    remaining = length-path.start_lengths[index]
    lengths = path.lengths[index]
    slot = min(bisect_right(lengths,remaining)-1,len(lengths)-2)
    t = (slot+(remaining-lengths[slot])/(lengths[slot+1]-lengths[slot]))/(len(lengths)-1)
    return index,max(0.,min(1.,t))


def compare_surfaces(a,b,steps=256):
    """Compare actual curve knots and faces by physical perimeter length."""
    outer_roles = a.frame.roles
    assert b.frame.roles == outer_roles
    common_cuts = ("tpuCutInner","tpuCutOuter","outerAdhesiveOpening","leatherOpening","linerOpening")
    errors = {role:0. for role in ("freeAperture", "tangent", "outwardNormal", "displacement",
                                  "crestDepth", "bevelWidth", *outer_roles, *common_cuts)}
    def store(role, value):
        errors[role] = max(errors[role],value)

    for j in range(steps):
        pa = station_at_length(a.frame.path,a.frame.path.length_mm*j/steps)
        pb = station_at_length(b.frame.path,b.frame.path.length_mm*j/steps)
        sec_a,sec_b = a.frame.section_at(*pa),b.frame.section_at(*pb)
        store("freeAperture",sec_a.anchor.distance_to(sec_b.anchor))
        for role,attr in (("tangent","tangent"),("outwardNormal","normal"),("displacement","displacement")):
            store(role,(getattr(sec_a,attr)-getattr(sec_b,attr)).length)
        store("crestDepth",abs(sec_a.crest_depth_mm-sec_b.crest_depth_mm))
        store("bevelWidth",abs(sec_a.bevel_width_mm-sec_b.bevel_width_mm))
        # Every corresponding pair is interpolated by the same two-rail law
        # used by optical_faces and FrameSweep.surface_point.
        for i,role in enumerate(outer_roles):
            k = (i+1)%len(outer_roles)
            for u in (0.,.25,.5,.75,1.):
                store(role,sec_a.vertices[i].lerp(sec_a.vertices[k],u).distance_to(
                    sec_b.vertices[i].lerp(sec_b.vertices[k],u)))
        for role in common_cuts:
            sa,sb = a.camera.section(role),b.camera.section(role)
            p,q = (sec.contour.segments[i].point(t) for sec,(i,t) in ((sa,pa),(sb,pb)))
            store(role,Point3D(*p.coords,sa.z).distance_to(Point3D(*q.coords,sb.z)))
    rings_a,rings_b = (plan.frame.periodic_control_rings().sections for plan in (a,b))
    pole_bounds = {}
    for first,second in zip(rings_a,rings_b,strict=True):
        pole_bounds[first.role] = max(p.distance_to(q) for p,q in zip(first.points,second.points,strict=True))
    return {"arcStations":steps,"maxByPhysicalLength":errors,"pairedRailControlUpperBoundsMm":pole_bounds}


def models():
    data = inputs()
    height = audited_height(data)
    def dynamic(depth, recipe):
        return candidate(data,frame=FrameInputs(height=recipe,groove=GrooveInputs(depth=depth)))
    results = {
        "A": archived_plan(data),
        "B-before": dynamic(.25,REAL_HEIGHT),
        "C-before": dynamic(.35,REAL_HEIGHT),
        "D-before": dynamic(.40,REAL_HEIGHT),
        "B": dynamic(.25,height),
        "C": dynamic(.35,height),
        "D": dynamic(.40,height),
    }
    for id_,evaluation in results.items():
        assert evaluation.ok,(id_,evaluation.errors)
    return data,{key:result.plan for key,result in results.items()}


def collect():
    data,plans = models()
    phone, _, config, _, _, _, _, _ = data
    ref = config["reference"]
    dims = read(ref["engineeringAudit"]["path"])["frame_dimensions_mm"]
    optics = flash_inputs(phone)
    results,contacts = {},{}
    for id_,plan in plans.items():
        lower, observed, contact, _ = evaluate_flash(plan,optics)
        contacts[id_] = contact
        frame = plan.frame
        g = frame.groove
        results[id_] = {
            "heightLaw":frame.height.source, "keepoutBeforeValidation":plan.keepout2,
            "archivedException":plan.keepout_exception,
            "legacyNetMm":legacy_flash(frame,*optics,dims),
            "engineLowerMm":lower, "engineSampleMm":observed.clearance,
            "engineBoundGapMm":observed.clearance-lower,
            "engineObserved":observed.details(), "meridian":contact.details(),
            "grooveWidthMm":g.width_mm,"grooveDepthMm":g.depth_mm,
            "radialWebMm":plan.thickness.bevel_root_web_lower_mm,"sampledSpatialNormalMm":plan.thickness.sampled_normal_mm,
            "liningOffsetMm":plan.openings.lining.offset,
            "axialPlayMm":g.axial_clearance_mm,"radialFitMm":g.radial_clearance_mm,"glassGapMm":g.glass_gap_mm,
            "controlSHA256":sha256(repr(frame.periodic_control_rings()).encode()).hexdigest(),
        }

    def ray(id_):
        witness = contacts[id_]
        center, meridians, _ = optics
        direction = next(m for m in meridians if abs(math.degrees(m.azimuth)-witness.meridian) < 1e-7)
        return trace_flash_witness(plans[id_].frame,center.coords,direction,witness)

    probe = contacts["B-before"]
    nominal_probe = plans["B"].frame.section_at(probe.span,probe.surface_parameters[0])

    return {
        "referenceInputPins": {"geometry":ref["geometryProfile"], "audit":ref["engineeringAudit"],
                               "profile":config["profileRef"],"template":config["templateRef"],
                               "configurationFileSha256":sha256((ROOT/"case-configurations"/ref["id"]/
                                                                f"{ref['revision']}.json").read_bytes()).hexdigest()},
        "cases":results,
        "surfacePairs": {f"{a}:{b}":compare_surfaces(plans[a],plans[b]) for a,b in (
            ("A","B-before"),("B-before","C-before"),("B-before","D-before"),("A","B"),("B","C"),("B","D"))},
        "shiftedRayWitnessBefore":ray("B-before"),
        "correctedCrestAtFormerConflictMm":nominal_probe.crest_depth_mm,
    }


if __name__ == "__main__":
    print(json.dumps(collect(),indent=2))
