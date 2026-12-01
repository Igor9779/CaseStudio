"""Serialize the core primitives and their parametric relationships explicitly."""

from geometry_core import CircularArc, CubicBezier, LineSegment
from camera_engineering.surfaces import stack_intervals


def point(value):
    return dict(zip("xyz", value.coords))


def curve(value):
    if isinstance(value, LineSegment):
        return {"kind":"line","start":point(value.start),"end":point(value.end)}
    if isinstance(value, CircularArc):
        return {"kind":"arc","center":point(value.center),"radiusMm":value.radius,
                "startRad":value.start_rad,"sweepRad":value.sweep_rad}
    if isinstance(value, CubicBezier):
        return {"kind":"cubicBezier","controlPoints":[point(p) for p in value.control_points]}
    raise TypeError(f"Unsupported curve: {type(value).__name__}.")


def json_evidence(value):
    """Engineering reports contain tuples. Convert them without guessing object encodings."""
    if isinstance(value, dict):
        return {key: json_evidence(child) for key, child in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_evidence(child) for child in value]
    return value


class Geometry:
    def __init__(self):
        self.objects = {}
        self.planes = {}

    def add(self, id_, kind, *, frame="phoneXY", quality="analytic", source="calculated",
            error=None, evidence=(), **shape):
        if id_ in self.objects:
            raise ValueError(f"Duplicate geometry {id_}.")
        self.objects[id_] = {"id":id_, "frame":frame, "quality":quality, "origin":source,
                            "errorMm":error, "evidenceRefs":list(evidence), "shape":{"kind":kind, **shape}}
        return id_

    def contour(self, id_, value, **meta):
        return self.add(id_, "contour", segments=[curve(piece) for piece in value.segments], closed=True, **meta)

    def guide(self, id_, segments, **meta):
        return self.add(id_, "guide", segments=[curve(piece) for piece in segments], closed=False, **meta)

    def plane(self, id_, z):
        if z not in self.planes:
            self.planes[z] = self.add(id_, "plane", frame="phoneXYZ", origin={"x":0,"y":0,"z":z},
                                      normal={"x":0,"y":0,"z":1})
        return self.planes[z]

    def section(self, id_, contour, z, offset=0., **kwargs):
        return self.add(id_, "section", frame="phoneXYZ", contourRef=contour,
                        planeRef=self.plane(id_ + ".plane", z), offsetMm=offset, **kwargs)

    def bounds(self, id_, box):
        return self.add(id_, "bounds", frame="phoneXYZ" if len(box.minimum.coords) == 3 else "phoneXY",
                        quality="bound", minimum=point(box.minimum), maximum=point(box.maximum))


class Measurements:
    def __init__(self):
        self.rows = {}

    def add(self, id_, value, refs=(), *, component="TPU_Case", unit="mm", method="plannerDimension",
            source="calculated", error=None, evidence=(), confidence="engineeringBound"):
        if value is None:
            return
        if id_ in self.rows:
            raise ValueError(f"Duplicate measurement {id_}.")
        self.rows[id_] = {"id":id_,"value":value,"unit":unit,"componentRef":component,"method":method,
                          "source":source,"confidence":confidence,"error":error,
                          "geometryRefs":list(dict.fromkeys(refs)), "evidenceRefs":list(evidence)}

    def size(self, stem, box, refs, **meta):
        for suffix, value in zip(("width","height","depth"), box.size.coords):
            self.add(stem + "." + suffix, value, refs, **meta)


def serialize_body(geo, measurements, body, openings, limits, *, synthetic=False):
    factory = body.factory
    evidence = factory.evidence
    outline = geo.contour("phone.outline", factory.outline.source, source="profile", quality="approximation",
                          evidence=evidence)
    sections = [
        geo.add("phone.section." + section.id, "guide", frame="factory" + section.plane.upper(),
                source="profile", quality="approximation", evidence=(section.evidence,),
                segments=[curve(piece) for piece in section.segments], closed=False)
        for section in factory.sections
    ]
    offsets = {}
    for name, parallel in (("cavity",body.cavity),("outer",body.outer),("rearFace",body.rear_face),
                           ("cavityFloor",body.cavity_floor),("screenOpening",body.screen_opening)):
        offsets[name] = geo.add("body." + name, "normalOffset", quality="parametric", evidence=evidence,
                                baseRef=outline, distanceMm=parallel.distance,
                                minimumSpeedFactor=parallel.minimum_speed_factor)
    profiles = [geo.section("body.profile." + role, offsets[name], z, getattr(body, attr).distance,
                            quality="parametric")
                for role, name, attr, z in (
                    ("rearFace","rearFace","rear_face",body.rear_z),
                    ("outerLow","outer","outer",body.rear_z + body.outer_transition_radius),
                    ("outerTop","outer","outer",body.wall_top_z),
                    ("cavityFloor","cavityFloor","cavity_floor",body.floor_z),
                    ("cavityLow","cavity","cavity",body.floor_z + body.inner_transition_radius),
                    ("cavityTop","cavity","cavity",body.wall_top_z),
                    ("screenOpening","screenOpening","screen_opening",body.rim_top_z))]
    bounds = geo.bounds("body.bounds", body.bbox)
    supports = [geo.bounds("body.support." + side, box) for side,box in body.supports]
    for field in ("width","height","thickness"):
        measurements.add("phone." + field, getattr(factory,field), (outline,), component="Phone_Reference",
                         source="calculated" if synthetic else "manufacturer",
                         confidence="provisional" if synthetic else "manufacturerNominal", evidence=evidence)
    measurements.size("body", body.bbox, (bounds,))
    measurements.size("cavity", body.cavity.bounds(), (offsets["cavity"],))
    for id_, value, ref_ in (
        ("cavity.fitX",body.fit_x,offsets["cavity"]),("cavity.fitY",body.fit_y,offsets["cavity"]),
        ("cavity.heightZ",body.wall_height,offsets["cavity"]),("body.wallThickness",body.wall_thickness,offsets["outer"]),
        ("body.backThickness",body.back_thickness,bounds),("body.rimRadius",body.screen_lip_radius,offsets["screenOpening"]),
        ("body.innerRadius",body.inner_transition_radius,offsets["cavityFloor"]),
        ("body.outerRadius",body.outer_transition_radius,offsets["rearFace"]),
        ("body.wallTopZ",body.wall_top_z,bounds),("body.rimTopZ",body.rim_top_z,bounds),
        ("body.rearZ",body.rear_z,bounds),("body.floorZ",body.floor_z,bounds),
        ("body.minimumWebLimit",limits.minimum_web,bounds),
    ):
        measurements.add(id_, value, (ref_,))
    return {"phoneOutlineRef":outline,"cavityRef":offsets["cavity"],"outerRef":offsets["outer"],
            "screenOpeningRef":offsets["screenOpening"],"boundsRef":bounds,"profileRefs":profiles,
            "supportRefs":supports,"factorySectionRefs":sections,"cameraCutRefs":[],
            "openings":[serialize_opening(geo, measurements, opening) for opening in openings or ()],
            "limits":["body.convexNormalOffsets","body.equalXYFit","body.nativeTransitionsPending"]}


def serialize_opening(geo, measurements, opening):
    stem = "opening." + opening.side
    if opening.name in opening.features:
        stem += "." + opening.name
    shape = opening.transitions
    sources = tuple(dict.fromkeys(w.evidence for w in opening.access))
    longitudinal = geo.guide(stem + ".g2", (*shape.approach,shape.plateau,*shape.departure),
                             frame="openingLongitudinalZ", quality="parametric", evidence=sources)
    upper = geo.contour(stem + ".upperTool", shape.upper_tool, frame="openingLongitudinalZ")
    inner = geo.guide(stem + ".inner", (shape.inner,), frame="openingRadialZ", quality="parametric")
    transverse = []
    for index, section in enumerate(shape.exterior_sections, 1):
        name = f"{stem}.station-{index}"
        transverse.append({"stationMm":section.station,"radialRadiusMm":section.radial_radius,
                           "verticalRadiusMm":section.vertical_radius,
                           "curveRef":geo.guide(name + ".bend", (section.curve,), frame="openingRadialZ",
                                                quality="approximation"),
                           "toolRef":geo.contour(name + ".tool", section.tool_profile, frame="openingRadialZ")})
    support = geo.contour(stem + ".supportTool", shape.support_tool, frame="openingRadialZ") if shape.support_tool else None
    refs = (geo.add(stem, "transitionProfile", frame="phoneXYZ", quality="parametric", evidence=sources,
                    side=opening.side, longitudinalRef=longitudinal, upperToolRef=upper, innerRef=inner,
                    transverse=transverse, supportToolRef=support),)
    for name, value in (("width",opening.high-opening.low),("totalSpan",opening.end-opening.start),
                        ("cutDepth",opening.cut_depth),("lipZ",opening.lip_z),("floorZ",opening.floor_z),
                        ("minimumClearance",opening.minimum_clearance),("cornerLigament",opening.corner_ligament),
                        ("cornerProjection",opening.corner_projection),
                        ("transverseWebLower",shape.transverse_material_lower)):
        measurements.add(stem + "." + name, value, refs, evidence=sources)
    return {"id":stem,"transitionRef":stem,"side":opening.side,"lowMm":opening.low,"highMm":opening.high,
            "startMm":opening.start,"endMm":opening.end,"lipZMm":opening.lip_z,"floorZMm":opening.floor_z,
            "cutDepthMm":opening.cut_depth,"toolOutwardMm":opening.tool_outward,
            "footprintRef":geo.bounds(stem + ".footprint", opening.bend_footprint),
            "supportFootprintRef":geo.bounds(stem + ".supportFootprint",opening.support_footprint) if opening.support_footprint else None,
            "access":[{"id":a.id,"role":a.role,"lowMm":a.low,"highMm":a.high,"bottomZMm":a.bottom_z,
                       "evidenceRef":a.evidence} for a in opening.access]}


def serialize_magnets(geo, measurements, magnets):
    if magnets is None:
        return None
    face = geo.plane("magsafe.face", magnets.pocket_face_z)
    floor = geo.plane("magsafe.floor", magnets.pocket_floor_z)
    ring = [geo.contour("magsafe.ring.outer", magnets.ring.outline),
            geo.contour("magsafe.ring.inner", magnets.ring.inner)]
    alignment = [geo.contour("magsafe.alignment.outer", magnets.alignment.outline)]
    for name in ("depth","rear_skin","edge_gap","ring_width","glass_gap_without_finish","glass_gap_with_finish",
                 "housing_clearance_lower","camera_clearance_lower","functional_clearance_lower",
                 "insert_protrusion","remaining_glue_allowance","maximum_glue_before_contact"):
        measurements.add("magsafe." + name, getattr(magnets,name), (*ring,*alignment,face,floor))
    for name, pocket, refs, component in (("ring",magnets.ring,ring,"MagSafe_Ring"),
                                          ("alignment",magnets.alignment,alignment,"MagSafe_Alignment")):
        measurements.size("magsafe." + name, pocket.outline.bounds(), refs, component=component)
        measurements.add("magsafe." + name + ".insertThickness", magnets.insert_thickness, refs, component=component)
    return {"ringRefs":ring,"alignmentRefs":alignment,"center":point(magnets.center),
            "alignmentCenter":point(magnets.alignment_center),"facePlaneRef":face,"floorPlaneRef":floor,
            "centerStatus":magnets.center_status}


def serialize_camera(geo, measurements, camera, plan, options):
    if camera is None:
        return None
    source = "archived" if camera.archived_configuration else "calculated"
    quality = "approximation" if camera.strategy == "asymmetric" else "analytic"
    eps = camera.aperture.tolerance.approximation_mm if quality == "approximation" else 0.
    meta = {"source":source,"quality":quality,"error":None,"evidence":camera.evidence}
    aperture = geo.contour("camera.aperture", camera.aperture, **meta)
    contours = {id(camera.aperture):aperture}
    refs = {}
    for section in camera.sections:
        if id(section.contour) not in contours:
            contours[id(section.contour)] = geo.contour("camera.contour." + section.role, section.contour, **meta)
        refs[section.role] = geo.section("camera.section." + section.role, contours[id(section.contour)],
                                         section.z, section.offset, **meta)
    spatial = camera.spatial
    spatial_ref = geo.add("camera.stations","stationProfile", frame="phoneXYZ",quality="stations",
                          source=source, evidence=camera.evidence, closed=spatial.closed,
                          law=spatial.circumferential_law.value,
                          stations=[{"anchor":point(s.anchor),"normal":point(s.normal)} for s in spatial.stations],
                          sections=[{"sectionRef":refs[s.role],"points":[point(p) for p in s.points]}
                                    for s in spatial.sections])
    measurements.size("camera.aperture", camera.aperture.bounds(), (aperture,), source=source, error=eps,
                      method="contourBounds")
    measurements.size("camera.tpuOpening", camera.section("tpuCutInner").bounds, (refs["tpuCutInner"],),
                      source=source, error=eps, method="contourBounds")
    measurements.add("camera.aperture.area",abs(camera.aperture.signed_area()),(aperture,),source=source,
                     unit="mm2",method="integralOfEncodedContour")
    frame = plan.frame if plan else None
    frame_surface = frame_outer = None
    if frame:
        frame_surface = serialize_frame(geo, measurements, camera, plan, aperture, spatial_ref, source)
        outer = max(("upperFlangeFootprint","frameOuterRimEnvelope"), key=lambda role:camera.section(role).offset)
        frame_outer = refs[outer]
        measurements.size("frame.envelope", camera.section(outer).bounds, (frame_outer,),
                          component="Camera_Frame",source=source,error=eps,method="contourBounds")
    finish = {}
    for key, attr in (("leatherOpeningRef","leather"),("outerAdhesiveOpeningRef","outer_adhesive"),
                      ("liningOpeningRef","lining")):
        section = getattr(plan.openings, attr) if plan else None
        finish[key] = refs[section.role] if section else None
        if section:
            component = {"leather":"Outer_Leather","outer_adhesive":"Outer_Adhesive","lining":"Inner_Lining"}[attr]
            if attr == "lining" and not plan.body.materials.nominal.lining:
                component = "Inner_Adhesive"
            measurements.add("finish." + attr + ".offset", section.offset, (finish[key],),
                             component=component, source=source)
    if options.strategy != "auto":
        reason = "camera.explicit"
    elif camera.archived_configuration:
        reason = "camera.pinnedReference"
    elif options.asymmetric is not None or options.corner_radius is not None:
        reason = "camera.strategyControl"
    else:
        reason = "camera.compatibleReferenceLayout" if camera.strategy == "asymmetric" else "camera.generalLayout"
    return {"requested":options.strategy,"strategy":camera.strategy,"reason":reason,"apertureRef":aperture,
            "sectionRefs":list(refs.values()),"stationProfileRef":spatial_ref,"frameSurfaceRef":frame_surface,
            "frameOuterRef":frame_outer,"frameRailRoles":list(frame.roles) if frame else [], **finish,
            "localLiningTrim":plan.openings.local_lining_trim if plan else None,
            "archivedConfiguration":camera.archived_configuration,
            "limits":["camera.nativeTopologyPending","camera.opticalCoveragePartial",
                      "camera.commonNormalStrip"]}


def serialize_frame(geo, measurements, camera, plan, aperture, spatial_ref, source):
    frame = plan.frame
    h, b, g = frame.height, frame.bevel, frame.groove
    stem = geo.add("frame.surface", "ruledSurface", frame="phoneXYZ", quality="parametric", source=source,
                   evidence=camera.evidence, apertureRef=aperture, stationProfileRef=spatial_ref,
                   rails=list(frame.roles), normalLaw="periodicUniformCubic" if frame.normal_spans else "analyticOutwardNormal",
                   heightLaw={"source":h.source,"minimumDepthMm":h.minimum_depth,"maximumDepthMm":h.maximum_depth,
                              "perimeterMm":h.length_mm,"spanBezierDepthMm":json_evidence(h.bezier),
                              "controlDepthMm":list(h.controls),"flashStationsMm":list(h.flash_stations_mm),
                              "protectedStationsMm":[{"id":id_,"stationMm":s} for id_,s in h.protection_stations_mm],
                              "lowHalfLengthMm":h.low_half_length,"transitionLengthMm":h.transition_length,
                              "spanLengthTablesMm":json_evidence(frame.path.lengths),
                              "spanStartLengthsMm":list(frame.path.start_lengths)},
                   bevelLaw={"mode":b.mode,"startDepthMm":b.start_depth_mm,"slope":b.slope,
                             "constantWidthMm":b.constant_width_mm,"maximumWidthMm":b.maximum_width_mm,
                             "outsideRimOffsetMm":b.outside_rim_offset_mm},
                   groove={"innerBottomDepthMm":g.inner_bottom_depth_mm,"upperContactDepthMm":g.upper_contact_depth_mm,
                           "lowerContactDepthMm":g.lower_contact_depth_mm,"rootOffsetMm":g.root_offset_mm,
                           "flangeOffsetMm":g.flange_offset_mm,"seatOffsetMm":g.seat_offset_mm,
                           "outerShoulderDepthMm":g.outer_shoulder_depth_mm})
    for name,value in (
        ("groove.width",g.width_mm),("groove.depth",g.depth_mm),("groove.retainedStack",g.retained_stack_mm),
        ("groove.radialClearance",g.radial_clearance_mm),("groove.axialClearance",g.axial_clearance_mm),
        ("groove.glassGap",g.glass_gap_mm),("frame.crestMinimum",h.minimum_depth),("frame.crestMaximum",h.maximum_depth),
        ("frame.bevelWidth",b.maximum_width_mm),("frame.radialWebLower",plan.thickness.bevel_root_web_lower_mm),
        ("frame.grooveCoreLower",plan.thickness.groove_core_lower_mm),
        ("frame.upperFlangeLower",plan.thickness.upper_flange_axial_lower_mm),
        ("frame.lowerFlange",plan.thickness.lower_flange_axial_mm),
    ):
        measurements.add(name,value,(stem,),component="Camera_Frame",source=source)
    measurements.add("frame.sampledNormal",plan.thickness.sampled_normal_mm,(stem,),component="Camera_Frame",
                     unit="mm",method="sampledNormalRay",confidence="provisional")
    measurements.add("frame.sampledSignedVolume",plan.shell.signed_volume_mm3,(stem,),component="Camera_Frame",
                     unit="mm3",method="sampledClosedShellIntegration",confidence="provisional")
    return stem


LAYER_COMPONENTS = {"tpu":"TPU_Case","leather":"Outer_Leather","outer-adhesive":"Outer_Adhesive",
                    "lining":"Inner_Lining","inner-adhesive":"Inner_Adhesive","camera-frame":"Camera_Frame"}
LAYER_FIELDS = {"tpu":"tpu","leather":"leather","outer-adhesive":"outer_adhesive",
                "lining":"lining","inner-adhesive":"inner_adhesive"}
FINISH_FIELDS = {"leather":"leatherOpeningRef","outer-adhesive":"outerAdhesiveOpeningRef",
                 "lining":"liningOpeningRef","inner-adhesive":"liningOpeningRef"}


def serialize_materials(measurements, body, body_model, stack, plan, camera, magnets, magnet_geometry, values):
    if not stack:
        return []
    layers = {role:(-low,-high) for role,(low,high) in stack_intervals(body_model,stack).items()}
    material_values = {"tpu":"fusion.backThickness","leather":"v64.LEATHER","lining":"v64.LINING",
                       "outer-adhesive":"preview.outerAdhesive","inner-adhesive":"preview.innerAdhesive"}
    rows = []
    def add(component, kind, thickness, position, refs, source, affects, applicability):
        rows.append({"componentRef":component,"kind":kind,"enabled":bool(thickness),"thicknessMm":thickness,
                     "innerZMm":position[0],"outerZMm":position[1],"applicability":applicability,
                     "geometryRefs":refs,"affectsComponents":affects,"sourceRef":source})
        measurements.add("material." + kind + ".thickness",thickness,refs,component=component,
                         evidence=(source,))
    for role,field in LAYER_FIELDS.items():
        refs = []
        if role == "tpu":
            refs = [body["boundsRef"], *body["cameraCutRefs"]]
        elif camera and (ref := camera[FINISH_FIELDS[role]]):
            refs = [ref]
        value_id = material_values[role]
        source = values[value_id]["sourceRef"]
        thickness = getattr(stack.nominal,field)
        add(LAYER_COMPONENTS[role], role, thickness, layers.get(role,(None,None)) if thickness else (None,None), refs,
            source, ["TPU_Case","Camera_Frame"], "rearPanel" if role == "tpu" else "localRearStack")
    if plan and plan.frame:
        rows.append({"componentRef":"Camera_Frame","kind":"frameMaterial","enabled":True,
                     "thicknessMm":None,"innerZMm":None,"outerZMm":None,
                     "applicability":"materialUnconfirmed","geometryRefs":[camera["frameSurfaceRef"]],
                     "affectsComponents":["TPU_Case"],"sourceRef":"camera-system.frameMaterial"})
    if magnets:
        for component,key in (("MagSafe_Ring","ringRefs"),("MagSafe_Alignment","alignmentRefs")):
            # Pocket planes represent the case stock. Insert Z remains provisional.
            add(component,component,magnets.insert_thickness,(None,None),magnet_geometry[key],
                values["fusion.magSafeInsertThickness"]["sourceRef"],["TPU_Case"],"provisionalInsert")
    return rows
