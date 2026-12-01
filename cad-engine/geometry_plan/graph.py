"""Semantic components and a declarative, topologically ordered CAD operation graph."""

from .resolution import COMPONENTS


def components(resolved, geometry, measurements, validation):
    features = resolved["features"]
    values = resolved["values"]
    body, camera, magnets = (geometry[key] for key in ("body","camera","magSafe"))
    definitions = (
        ("physicalPart","caseShell","TPU",True),
        ("physicalPart","cameraProtection",None,features["camera-frame"]),
        ("finishMaterial","outerFinish","leather",features["leather"]),
        ("finishMaterial","outerBond",None,bool(values["preview.outerAdhesive"]["value"])),
        ("finishMaterial","innerFinish","lining",features["lining"]),
        ("finishMaterial","innerBond",None,bool(values["preview.innerAdhesive"]["value"])),
        ("purchasedComponent","chargingRing",None,features["magsafe"]),
        ("purchasedComponent","magneticAlignment",None,features["magsafe"]),
        ("referenceGeometry","manufacturerHousing",None,True),
    )
    refs = {}
    if body:
        refs["TPU_Case"] = [body[key] for key in ("boundsRef","outerRef","cavityRef","screenOpeningRef")]
        refs["TPU_Case"] += body["profileRefs"] + body["supportRefs"] + body["cameraCutRefs"]
        refs["TPU_Case"] += [row["transitionRef"] for row in body["openings"]]
        refs["Phone_Reference"] = [body["phoneOutlineRef"], *body["factorySectionRefs"]]
    if camera:
        refs["Camera_Frame"] = [key for key in (camera["frameSurfaceRef"],camera["frameOuterRef"]) if key]
        for id_, key in (("Outer_Leather","leatherOpeningRef"),("Outer_Adhesive","outerAdhesiveOpeningRef"),
                        ("Inner_Lining","liningOpeningRef"),("Inner_Adhesive","liningOpeningRef")):
            refs[id_] = [camera[key]] if camera[key] else []
    if magnets:
        refs["TPU_Case"] += magnets["ringRefs"] + magnets["alignmentRefs"]
        refs["MagSafe_Ring"] = magnets["ringRefs"]
        refs["MagSafe_Alignment"] = magnets["alignmentRefs"]
    result = []
    for id_, (kind, purpose, material, enabled) in zip(COMPONENTS, definitions, strict=True):
        dependencies = [] if id_ == "Phone_Reference" else ["Phone_Reference"] if id_ == "TPU_Case" else ["TPU_Case"]
        own = refs.get(id_, []) if enabled else []
        result.append({"id":id_,"kind":kind,"purpose":purpose,"material":material,"enabled":enabled,
                       "geometryRefs":own,"dependencies":dependencies if enabled else [],
                       "measurementRefs":[row["id"] for row in measurements if row["componentRef"] == id_],
                       "checkRefs":[row["result"]["checkId"] for row in validation if id_ in row["componentRefs"]],
                       "limitations":(["nativeBRep.pending"] if kind == "physicalPart" else
                                      ["finish.fullPatternPending"] if kind == "finishMaterial" else
                                      ["magsafe.fitAndRFUnverified"] if kind == "purchasedComponent" else
                                      ["phone.referenceOnly"]),
                       "buildStatus":("disabled" if not enabled else
                                      "referenceOnly" if kind in ("purchasedComponent","referenceGeometry") else
                                      "planned" if own else "unresolved")})
    return result


def operations(geometry, components, registry, *, body_complete, camera_complete):
    body, camera, magnets = (geometry[key] for key in ("body","camera","magSafe"))
    if body is None:
        return []
    result = []

    def add(id_, kind, refs=(), dependencies=(), *, part="TPU_Case", result_kind="bodyFeature",
            checks=(), limits=(), conditions=("resolvedGeometry",), unresolved=False):
        result.append({"id":id_,"kind":kind,"componentRef":part,"geometryRefs":list(refs),
                       "dependsOn":list(dependencies),"resultKind":result_kind,
                       "status":"unresolved" if unresolved else "planned","preconditions":list(conditions),
                       "nativeChecks":list(checks),"limitations":list(limits)})
        return id_

    def sketch(section, part, component):
        plane = registry[section]["shape"]["planeRef"]
        instance = part + "." + section
        p = add("op.plane." + instance,"createPlane",(plane,),(component,),part=part,result_kind="plane")
        return add("op.sketch." + instance,"sketchContour",(section,),(p,),part=part,result_kind="sketch",
                   checks=("closedProfile","orientation"))

    case = add("op.case.component","createComponent",part="TPU_Case",result_kind="component",
               conditions=("trustedConfiguration",))
    sketches = {id_:sketch(id_,"TPU_Case",case) for id_ in body["profileRefs"]}
    rear, low, top, floor, inside, rim, screen = body["profileRefs"]
    outer = add("op.case.exterior","loft",(rear,low,top),tuple(sketches[id_] for id_ in (rear,low,top)),
                checks=("singleSolid","outerBendG2"),limits=("nativeLoftCorrespondence",),unresolved=True)
    stock = add("op.case.cavityTool","loft",(floor,inside,rim,screen),
                tuple(sketches[id_] for id_ in (floor,inside,rim,screen)),result_kind="tool",
                checks=("closedTool","retentionLip","frontGlassClearance"),
                limits=("nativeLipAndFilletMethod",),unresolved=True)
    prior = add("op.case.cavityCut","cut",(body["cavityRef"],),(outer,stock),checks=("shellConnected","minimumWalls"))
    if body["supportRefs"]:
        prior = add("op.case.supports","extrude",body["supportRefs"],(prior,),
                    checks=("padsConnected","phoneClearance"),limits=("supportWitnessBoundsOnly",),unresolved=True)
    for opening in body["openings"]:
        id_, ref = opening["id"], opening["transitionRef"]
        path = add("op.guide." + id_,"createGuide",(registry[ref]["shape"]["longitudinalRef"],),(case,),
                   result_kind="guide")
        prior = add("op.cut." + id_,"formFunctionalOpening",(ref,),(prior,path),checks=(
            "g2Shoulders","usableAccess","minimumLigaments","singleSolid"),limits=("nativeToolTransition",),unresolved=True)
    if magnets:
        for role,refs in (("ring",magnets["ringRefs"]),("alignment",magnets["alignmentRefs"])):
            prior = add("op.magsafe." + role,"formMagneticPocket",
                        (*refs,magnets["facePlaneRef"],magnets["floorPlaneRef"]),(prior,),
                        checks=("blindPocket","rearSkin","noIntersectingCuts"))
    if camera_complete and body_complete:
        cuts = body["cameraCutRefs"]
        cut_sketches = tuple(sketch(id_,"TPU_Case",case) for id_ in cuts)
        prior = add("op.case.cameraCut","cut",cuts,(prior,*cut_sketches),
                    checks=("cameraClearance","singleSolid","minimumWeb"))
        if camera["frameSurfaceRef"]:
            frame = add("op.frame.component","createComponent",part="Camera_Frame",result_kind="component",
                        conditions=("trustedConfiguration","frameEnabled"))
            frame_section = sketch("camera.section.freeAperture","Camera_Frame",frame)
            sweep = add("op.frame.sweep","formCameraFrame",
                        (camera["frameSurfaceRef"],camera["stationProfileRef"]),(frame_section,),
                        part="Camera_Frame",checks=("continuousInnerBevel","closedSingleSolid"),
                        limits=("nativeRuledSurfaceConstruction",),unresolved=True)
            add("op.frame.groove","formRetentionGroove",(camera["frameSurfaceRef"],),(sweep,prior),
                part="Camera_Frame",checks=("twoContinuousLips","minimumWeb","componentFit"),
                limits=("nativeSweepOrCutStrategyPending",),unresolved=True)
        for part in ("Outer_Leather","Outer_Adhesive","Inner_Lining","Inner_Adhesive"):
            component = next(row for row in components if row["id"] == part)
            if component["enabled"] and component["geometryRefs"]:
                add("op.finish." + part,"formFinishOpening",component["geometryRefs"],(prior,),part=part,
                    result_kind="outline",checks=("planarClosedOutline","localReliefClearance"),
                    limits=("completeCutPatternUnavailable",))
    return result


def check_links(plan):
    """Verify registered geometry, semantic bindings, and topological order."""
    def index(items, field):
        result = {row[field]:row for row in items}
        if len(result) != len(items):
            raise ValueError(f"Repeated {field} in GeometryPlan.")
        return result

    def require(refs, registry, label):
        for ref in refs:
            if ref not in registry:
                raise ValueError(f"Unknown {label} reference {ref}.")

    objects = index(plan["geometry"]["objects"],"id")
    parts = index(plan["components"],"id")
    enabled = {key for key,row in parts.items() if row["enabled"]}
    measures = index(plan["measurements"],"id")
    findings = index([row["result"] for row in plan["validation"]["records"]],"checkId")
    def shapes(refs, kinds):
        require(refs, objects, "geometry")
        for ref in refs:
            if objects[ref]["shape"]["kind"] not in kinds:
                raise ValueError(f"Unexpected geometry kind for {ref}.")

    for item in objects.values():
        shape = item["shape"]
        kind = shape["kind"]
        refs = []
        if kind == "normalOffset":
            refs = [shape["baseRef"]]
            shapes(refs, {"contour"})
        if kind == "section":
            shapes([shape["contourRef"]], {"contour","normalOffset"})
            shapes([shape["planeRef"]], {"plane"})
        if kind == "stationProfile":
            shapes([row["sectionRef"] for row in shape["sections"]], {"section"})
            if any(len(row["points"]) != len(shape["stations"]) for row in shape["sections"]):
                raise ValueError("Section and station counts differ.")
        if kind == "ruledSurface":
            refs = [shape["apertureRef"],shape["stationProfileRef"]]
            h = shape["heightLaw"]
            shapes([refs[0]],{"contour"})
            shapes([refs[1]],{"stationProfile"})
            spans = len(objects[shape["apertureRef"]]["shape"]["segments"])
            if len(h["spanLengthTablesMm"]) != spans or len(h["spanStartLengthsMm"]) != spans or (
                h["spanBezierDepthMm"] and len(h["spanBezierDepthMm"]) != spans
            ):
                raise ValueError("Surface law does not share the aperture spans.")
        if kind == "transitionProfile":
            refs = [shape[key] for key in ("longitudinalRef","upperToolRef","innerRef","supportToolRef") if shape[key]]
            refs += [station[key] for station in shape["transverse"] for key in ("curveRef","toolRef")]
        require(refs, objects, "geometry")
    data = plan["geometry"]
    body, camera, mag = (data[k] for k in ("body","camera","magSafe"))
    if body:
        require([body[key] for key in ("phoneOutlineRef","cavityRef","outerRef","screenOpeningRef","boundsRef")]
                + body["profileRefs"] + body["supportRefs"] + body["factorySectionRefs"] + body["cameraCutRefs"]
                + [row[key] for row in body["openings"] for key in ("transitionRef","footprintRef","supportFootprintRef")
                   if row[key]], objects, "body geometry")
    if camera:
        require(camera["sectionRefs"] + [camera[key] for key in ("apertureRef","stationProfileRef","frameSurfaceRef",
                "frameOuterRef","leatherOpeningRef","outerAdhesiveOpeningRef","liningOpeningRef") if camera[key]],
                objects, "camera geometry")
    if mag:
        require(mag["ringRefs"] + mag["alignmentRefs"] + [mag["facePlaneRef"],mag["floorPlaneRef"]], objects, "magnet geometry")
    for row in data["materials"]:
        require([row["componentRef"],*row["affectsComponents"]], parts, "component")
        require(row["geometryRefs"], objects, "geometry")
    for key,row in parts.items():
        require(row["geometryRefs"], objects, "geometry")
        require(row["dependencies"], enabled - {key}, "enabled component")
        require(row["measurementRefs"], measures, "measurement")
        require(row["checkRefs"], findings, "finding")
    for row in measures.values():
        require(row["geometryRefs"], objects, "geometry")
        require([row["componentRef"]], parts, "component")
    parameters = plan["resolvedConfiguration"]["values"] if plan["resolvedConfiguration"] else {}
    for row in plan["validation"]["records"]:
        require(row["parameterRefs"], parameters, "parameter")
        require(row["componentRefs"], enabled, "enabled component")
        require(row["geometryRefs"], objects, "geometry")
        require(row["measurementRefs"], measures, "measurement")
    for row in plan["validation"]["policyCoverage"]:
        require(row["findingRefs"], findings, "finding")
    for row in plan["diagnostics"]:
        require(row["componentRefs"], parts, "component")
        require(row["parameterRefs"], parameters, "parameter")

    component_prior = set()
    # Dependents may appear before their parents in the display order.
    def visit_component(key, visiting):
        if key in visiting:
            raise ValueError("Component dependency cycle.")
        if key not in component_prior:
            for dependency in parts[key]["dependencies"]:
                visit_component(dependency, visiting | {key})
            component_prior.add(key)
    for key in parts:
        visit_component(key, set())
    prior = set()
    for row in index(plan["operations"],"id").values():
        require(row["geometryRefs"], objects, "geometry")
        require([row["componentRef"]], enabled, "enabled component")
        require(row["dependsOn"], prior, "previous operation")
        prior.add(row["id"])
    prior.clear()
    for row in index(plan["stages"],"id").values():
        require(row["dependsOn"], prior, "previous stage")
        prior.add(row["id"])
