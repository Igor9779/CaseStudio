"""Analytical assembly constraints, flat support and spatial thickness evidence."""

import math

from camera_geometry.frame_validation import displacement_lower_bound
from geometry_core import Point2D

from .report import Finding

MECHANICAL = "geometry"
LENS_GUIDE = "apple.accessory-guidelines.r32"


def _hull(points):
    ordered = sorted(set(points), key=lambda point: point.coords)

    def chain(sequence):
        out = []
        for point in sequence:
            while len(out) > 1 and (out[-1]-out[-2]).cross(point-out[-1]) <= 0:
                out.pop()
            out.append(point)
        return out

    return tuple(chain(ordered)[:-1]+chain(reversed(ordered))[:-1])


def _hull_clearance(hull, center, radius):
    if len(hull) < 3:
        return None
    return min((b-a).cross(center-a)/(b-a).length-radius
               for a, b in zip(hull, hull[1:]+hull[:1]))


def _closest_opposed_sections(frame, sections):
    """Actual section points give an upper witness on opposed surface separation."""
    outside = tuple(i for i, role in enumerate(frame.roles) if role in
                    ("outerCrest", "upperFlangeShoulder", "grooveUpperRoot", "lowerFlangeContact"))
    best = (math.inf, None, None)

    def direction(point, a, b):
        dx, dz = b[0]-a[0], b[1]-a[1]
        projection = ((point[0]-a[0])*dx+(point[1]-a[1])*dz)/(dx*dx+dz*dz)
        t = max(0., min(1., projection))
        q = a[0]+dx*t, a[1]+dz*t
        return math.hypot(point[0]-q[0],point[1]-q[1]), q

    for section in sections:
        width = section.displacement.length
        polygon = tuple((u*width, d) for u,d in frame.radial_profile(section.crest_depth_mm))
        for i in (0,1):
            a,b = polygon[i:i+2]
            for j in outside:
                c,d = polygon[j:j+2]
                for p0,p1,p2,reverse in ((a,c,d,False),(b,c,d,False),(c,a,b,True),(d,a,b,True)):
                    distance, foot = direction(p0,p1,p2)
                    if distance < best[0]:
                        first, second = (foot,p0) if reverse else (p0,foot)
                        def xyz(p):
                            return (*(section.anchor+section.displacement*(p[0]/width)).coords,-p[1])
                        best = distance, xyz(first), xyz(second)
    return best


def protection(phone, plan, sections, options):
    frame = plan.frame
    body = plan.body
    results, details = [], {}
    rear_depth = max(-body.body.bbox.minimum.z, -body.materials.outside_surface_z)
    if frame:
        rear_depth = max(rear_depth, frame.height.maximum_depth)
    travel = frame.groove.axial_clearance_mm/2 if frame else 0.
    for platform in phone.get("cameraPlatforms", ()):
        for lens in platform.get("lenses", ()):
            key = f"protection.{lens['id']}"
            refs = (lens["evidenceRef"],)
            if "glassProtrusion" not in lens or "diameter" not in lens:
                results.append(Finding(key, MECHANICAL, "inconclusive", "sourceCoverage", "unknown",
                                       "The lens top and physical disk are needed.", sources=refs))
                continue
            top = lens["glassProtrusion"]
            c = Point2D(lens["center"]["x"], lens["center"]["y"])
            guide_gap = rear_depth-top
            nominal_target = top+options.lens_standoff_mm
            # Only actual points at or above the target participate in the
            # support polygon. Its inclusion test is a sufficient witness.
            support = []
            for section in sections:
                if section.crest_depth_mm+1e-10 >= nominal_target:
                    for p in section.vertices[2:4]:
                        support.append(Point2D(p.x, p.y))
                    a, b = section.vertices[2:4]
                    support.append(Point2D((a.x+b.x)/2, (a.y+b.y)/2))
            hull = _hull(support)
            margin = _hull_clearance(hull, c, lens["diameter"]/2)
            if frame and (margin is None or margin <= 0):
                status = "fail" if guide_gap < options.lens_standoff_mm-1e-8 else "inconclusive"
            else:
                status = "pass" if margin is not None and margin > 0 else "fail" if guide_gap < options.lens_standoff_mm else "inconclusive"
            results.append(Finding(key, MECHANICAL, status, "coplanarOrHigherActualCrestHull",
                                   "engineeringBound", "The lens projection must lie inside actual support points at the stated project standoff.",
                                   ("camera-frame", "tpu"), refs, guide_gap, options.lens_standoff_mm,
                                   critical=(c.x, c.y, -top), parameters=("frameHeight", "variableHeightProfile"),
                                   followup=("Verify support on a hard plane, tilted placement, and impact physically.",)))
            if frame and travel > 0:
                results.append(Finding(f"{key}.axial-play", MECHANICAL,
                                       "fail" if max(rear_depth-travel, -body.materials.outside_surface_z)-top <
                                       options.lens_standoff_mm-1e-8 else "inconclusive",
                                       "frameShiftAtInwardLimit", "engineeringBound",
                                       "Project standoff at the permitted inward axial displacement.",
                                       ("camera-frame",), refs, max(rear_depth-travel, -body.materials.outside_surface_z)-top,
                                       options.lens_standoff_mm, mandatory=False))
            results.append(Finding(f"{key}.apple-flat", "keepoutCompliance",
                                   "fail" if guide_gap < .85-1e-8 else "inconclusive",
                                   "rearHorizontalPlaneUpperBound", "derivedFromManufacturer",
                                   "Apple exposes a 0.85 mm minimum for device glass in any orientation. This probe covers the rear horizontal plane.",
                                   ("camera-frame", "tpu"), refs+(LENS_GUIDE,), guide_gap, .85,
                                   critical=(c.x, c.y, -top), parameters=("frameHeight",),
                                   followup=("Perform the official physical gap and drop tests.",)))
            area = abs(sum(a.x*b.y-a.y*b.x for a,b in zip(hull,hull[1:]+hull[:1])))/2
            details[key] = {"highestPossibleStandoffMm": guide_gap, "supportMarginMm": margin,
                            "supportAreaMm2": area, "supportXYmm": tuple(p.coords for p in hull),
                            "supportedTargetMm": options.lens_standoff_mm, "nominalCrestMm":
                            (frame.height.minimum_depth, frame.height.maximum_depth) if frame else None,
                            "inwardAxialTravelMm": travel}
    return results, details


def mechanics(plan, sections, options):
    frame = plan.frame
    if not frame:
        return [Finding(id_, MECHANICAL, "notApplicable", "partAbsent", "notApplicable",
                        "This configuration has no separate frame.", mandatory=False) for id_ in
                ("mechanics.fit", "mechanics.installation", "thickness.radial", "thickness.normal")], {}
    g, t = frame.groove, plan.thickness
    refs = plan.evidence
    dims = (
        ("mechanics.radial-fit", g.radial_clearance_mm * displacement_lower_bound(frame), 0.,
         "minimum meridional radial fit in the common strip"),
        ("mechanics.axial-fit", g.upper_contact_depth_mm-g.lower_contact_depth_mm-g.retained_stack_mm,
         0., "clearance after subtracting the actual retained stack"),
        ("mechanics.capture", next(c.margin_mm for c in plan.checks if c.id == "capture"),
         g.minimum_capture_mm, "continuous radial capture at both contacts"),
        ("mechanics.glass", g.inner_bottom_depth_mm-max(g.axial_clearance_mm/2, options.axial_shift_reserve),
         options.minimum_glass_mm, "lower face at the worst outward-depth loss"),
        ("thickness.radial", t.bevel_root_web_lower_mm, options.minimum_wall_mm, "continuous meridional web at the groove"),
        ("thickness.upper-web", t.upper_wall_lower_mm, options.minimum_wall_mm, "continuous meridional web above the groove"),
        ("thickness.lower-flange", t.lower_flange_axial_mm, options.minimum_flange_mm, "axial lower flange thickness"),
        ("thickness.upper-flange", t.upper_flange_axial_lower_mm, options.minimum_flange_mm, "axial retained upper flange thickness"),
    )
    critical_planar = min(sections, key=lambda s: s.groove_web_mm)
    results = []
    for id_, value, threshold, method in dims:
        point = None
        if id_ == "thickness.radial":
            point = (*critical_planar.anchor.coords, -g.upper_contact_depth_mm)
        results.append(Finding(id_, MECHANICAL, "pass" if value >= threshold-1e-8 else "fail", method,
                               "engineeringBound", method.capitalize()+".", ("camera-frame", "tpu"), refs,
                               value, threshold, error=1e-8, critical=point,
                               parameters=("radialFitClearance", "grooveWidth", "grooveDepth", "frameWallThickness")))
    half_play = g.axial_clearance_mm/2
    low_tpu, high_finish = -plan.body.body.floor_z, -plan.body.materials.outside_surface_z
    extremes = tuple({
        "shiftOutwardMm": shift,
        "gapsMm": (low_tpu - (g.lower_contact_depth_mm+shift), g.upper_contact_depth_mm+shift-high_finish),
    } for shift in (-half_play, half_play))
    seat = plan.openings.tpu_inner
    flange = plan.camera.section("upperFlangeFootprint")
    nested = flange.offset > seat.offset and all(
        section.offset >= flange.offset-1e-8 for section in (plan.openings.lining,) if section is not None)
    if plan.openings.leather:
        nested &= plan.openings.leather.offset < flange.offset-1e-8
    fit = all(min(row["gapsMm"]) >= -1e-8 for row in extremes) and nested
    results.append(Finding("mechanics.fit", MECHANICAL, "pass" if fit else "fail", "nestedSeatAndContactLimits",
                           "engineeringBound", "Both axial positions retain the stack without crossing its contact planes.",
                           ("camera-frame", "tpu"), refs))
    sb, fb = seat.bounds, flange.bounds
    sides = (sb.minimum.x-fb.minimum.x, fb.maximum.x-sb.maximum.x,
             sb.minimum.y-fb.minimum.y, fb.maximum.y-sb.maximum.y)
    expansion = max(sides)
    worst = sides.index(expansion)
    points = (fb.minimum.x, fb.maximum.x, fb.minimum.y, fb.maximum.y)
    candidates = [v for sec in sections for v in (sec.vertices[frame.roles.index("lowerFlangeContact")],)]
    axis = "x" if worst < 2 else "y"
    witness = min(candidates, key=lambda v: abs(getattr(v, axis)-points[worst]))
    geometry_dilation = max((fb.size.x-sb.size.x)/sb.size.x, (fb.size.y-sb.size.y)/sb.size.y)
    flange_area, seat_area = abs(flange.contour.signed_area()), abs(seat.contour.signed_area())
    results.append(Finding("mechanics.installation.axial", MECHANICAL, "fail" if expansion > 1e-8 else "inconclusive",
                           "parallelPlaneContainment", "engineeringBound",
                           "A closed flange larger than the TPU aperture cannot cross it by straight rigid axial insertion.",
                           ("camera-frame", "tpu"), refs, expansion, 0., error=1e-8,
                           critical=witness.coords, parameters=("grooveDepth", "flangeOverlap", "radialFitClearance"),
                           followup=("Measure insertion force, actual deformation and damage to finishes.",), mandatory=False))
    results.append(Finding("mechanics.installation", "physicalFit", "inconclusive", "pathAndCompliancePending", "unknown",
                           "Rigid tilt and compliant insertion require separate evidence. The axial probe does not establish either path.",
                           ("camera-frame", "tpu"), refs, expansion, followup=("Test installation and extraction in printed parts.",)))
    p0, p1 = plan.shell.minimum_normal_start, plan.shell.minimum_normal_exit
    planar = critical_planar.groove_web_mm
    opposed, inside_point, outside_point = _closest_opposed_sections(frame, sections)
    results.append(Finding("thickness.normal", MECHANICAL, "inconclusive", "sampledMeshNormalExit",
                           "provisional", "Observed local 3D distances carry no certified global lower bound.",
                           ("camera-frame",), refs, t.sampled_normal_mm, options.minimum_wall_mm,
                           critical=p0.coords if p0 else None, followup=("Bound opposite surfaces continuously or gauge the native BRep.",)))
    details = {
        "groove": {"widthMm": g.width_mm, "depthMm": g.depth_mm, "retainedMm": g.retained_stack_mm,
                   "rootOffsetMm": g.root_offset_mm, "radialFitMm": g.radial_clearance_mm,
                   "axialFitMm": g.axial_clearance_mm, "extremes": extremes},
        "installation": {"rigidAxialPossible": False if expansion > 1e-8 else None,
                         "minimumCoaxialOpeningGrowthMm": max(0., expansion), "spanGrowthRatio": geometry_dilation,
                         "tiltedPath": "inconclusive", "elasticDeformation": "notRun", "criticalXYZmm": witness.coords,
                         "flangeProjectedAreaMm2": flange_area, "seatProjectedAreaMm2": seat_area,
                         "rigidParallelTranslationPossible": False if flange_area > seat_area+1e-8 else None},
        "thickness": {"sampledNormalMm": t.sampled_normal_mm, "criticalNormalFromMm": p0.coords if p0 else None,
                      "criticalNormalToMm": p1.coords if p1 else None, "radialLowerMm": t.bevel_root_web_lower_mm,
                      "topWallMaximumMm": t.top_wall_max_mm, "sampledMeridionalMm": planar,
                      "criticalMeridionalXYZmm": (*critical_planar.anchor.coords, -g.upper_contact_depth_mm),
                      "sampledOpposedDistanceMm": opposed, "opposedSampleXYZmm": (inside_point,outside_point),
                      "oppositeSurfaceGlobalDistance": "inconclusive"},
    }
    return results, details


def magnet_checks(plan, options):
    pocket = plan.body.magnets
    if pocket is None:
        return [Finding("magnet.geometry", MECHANICAL, "notApplicable", "partAbsent", "notApplicable",
                        "This configuration has no magnetic inserts.", mandatory=False)], {}
    values = {
        "magnet.ring": (next(c.margin_mm for c in plan.checks if c.id == "magsafe.ring"), options.minimum_wall_mm),
        "magnet.alignment": (next(c.margin_mm for c in plan.checks if c.id == "magsafe.alignment"), options.minimum_wall_mm),
        "magnet.rear-skin": (pocket.rear_skin, options.minimum_magnet_skin_mm),
        "magnet.finish-gap": (pocket.glass_gap_with_finish, 0.),
    }
    results = [Finding(id_, MECHANICAL, "pass" if mm >= threshold-1e-8 else "fail",
                       "blindPocketAndConservativePlanarSeparation", "engineeringBound",
                       "The camera and finish clear the modeled magnetic pocket and cover.", ("tpu", "magnet-insert"),
                       plan.evidence, mm, threshold, error=1e-8) for id_, (mm, threshold) in values.items()]
    states = {"insertDepthMm": pocket.depth, "insertProtrusionMm": pocket.protrusion_with_adhesive,
              "centerEvidence": pocket.center_status, "blindFloorZmm": pocket.pocket_floor_z,
              "coilGeometry": "notRun", "wirelessCharging": "notRun"}
    return results, states
