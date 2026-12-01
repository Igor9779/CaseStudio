"""Bind native-independent engineering evidence, measurements and diagnostic keys."""

from .serialization import LAYER_COMPONENTS, json_evidence

PARAMETER_ALIASES = {
    "liningThickness":"v64.LINING", "leatherThickness":"v64.LEATHER", "backThickness":"fusion.backThickness",
    "wallThickness":"fusion.wallThickness", "rearAirGap":"fusion.rearAirGap",
    "magSafePocketDepth":"fusion.magSafePocketDepth", "radialFit":"camera-system.radialFitClearance",
    "frameWall":"camera-system.frameWallThickness",
}


def domain(finding):
    key = finding.id
    if key.startswith("thickness."):
        return "spatialThickness"
    if key.startswith("verification.rf"):
        return "rf"
    if key.startswith("magnet."):
        return "magSafe"
    if key.startswith(("mechanics.","protection.")) and finding.category == "geometry":
        return "mechanical"
    return {"opticalClearance":"optical","keepoutCompliance":"keepout","manufacturing":"manufacturing",
            "nativeBRep":"nativeCAD","physicalFit":"physical"}.get(finding.category,"geometry")


def diagnostic(code, category, reason, *, severity="error", arguments=None, parameters=(), components=(),
               measured=None, limit=None, unit=None, followup=(), direction=None):
    return {"code":code,"category":category,"severity":severity,"messageKey":"geometryPlan." + code,
            "arguments": arguments or {},"parameterRefs":list(parameters),"componentRefs":list(components),
            "measured":measured,"limit":limit,"unit":unit,"reason":reason,"direction":direction,
            "followup":list(followup)}


def planner_diagnostic(item, stage, severity, values):
    def affected():
        code = item.code
        if code.startswith("stack."):
            return ("fusion.backThickness","fusion.rearAirGap","v64.LEATHER","v64.LINING")
        if code.startswith("magsafe."):
            return ("camera-system.magsafeEnabled","fusion.magSafePocketDepth")
        if "groove" in code.lower() or "Flange" in code:
            return ("engineering.grooveDepth","engineering.grooveWidth","camera-system.innerFlangeThickness",
                    "camera-system.outerFlangeThickness","v64.LEATHER","fusion.backThickness")
        if "bevel" in code.lower() or "radialWeb" in code:
            return ("camera-system.bevelWidth","camera-system.bevelAngle","camera-system.frameWallThickness")
        if code.startswith("camera."):
            return ("camera-system.strategy","engineering.manualOpening")
        if code.startswith("access."):
            return ("fusion.openCutoutTransitionLength","fusion.buttonClearance")
        return ()

    parts = ("TPU_Case","Camera_Frame") if stage in ("camera","frame") else ("TPU_Case",)
    return diagnostic(item.code, stage, item.message, severity=severity,
                      arguments={"indices":list(item.indices)}, components=parts,
                      parameters=[key for key in affected() if key in values],
                      measured=item.measured,limit=item.limit,unit=item.unit,
                      direction="materials.reviewRearStack" if item.code == "stack.envelope" else
                      "camera.reviewBevelAndWall" if item.code == "frame.radialWeb" else None)


def validation_records(report, measures, geometry, resolved):
    values = resolved["values"]
    records, diagnostics = [], []
    mapping = dict(LAYER_COMPONENTS)
    camera = geometry["camera"]
    magnets = geometry["magSafe"]
    body = geometry["body"]
    available = set(("TPU_Case","Phone_Reference"))
    for part, flag in (("Camera_Frame","camera-frame"),("Outer_Leather","leather"),("Inner_Lining","lining"),
                        ("MagSafe_Ring","magsafe"),("MagSafe_Alignment","magsafe")):
        if resolved["features"][flag]:
            available.add(part)
    for part,key in (("Outer_Adhesive","preview.outerAdhesive"),("Inner_Adhesive","preview.innerAdhesive")):
        if values[key]["value"]:
            available.add(part)
    for finding in report.checks:
        record = json_evidence(finding.record(report.configuration, report.archive_exception if
                                               finding.id == "keepout.dielectricThickness" else None))
        category = domain(finding)
        parts = [mapping.get(role,role) for role in finding.parts if mapping.get(role,role) in available]
        if "magnet-insert" in finding.parts:
            if finding.id != "magnet.alignment" and "MagSafe_Ring" in available:
                parts.append("MagSafe_Ring")
            if finding.id != "magnet.ring" and "MagSafe_Alignment" in available:
                parts.append("MagSafe_Alignment")
        if not parts and category in ("geometry","keepout","magSafe") and body:
            parts.append("TPU_Case")
        parts = list(dict.fromkeys(parts))
        refs = []
        surface = None
        if category == "optical" and camera:
            key = finding.id.removesuffix(".outer-screen")
            detail = report.details.get("optics",{}).get(key,{})
            surface = (detail.get("documentedMeridian") if finding.status == "fail" else detail.get("observed"))
            material = surface.get("material") if surface else None
            if material == "camera-frame" and camera["frameSurfaceRef"]:
                refs.append(camera["frameSurfaceRef"])
            elif material in ("leather","outer-adhesive","inner-adhesive","lining"):
                ref = camera[{"leather":"leatherOpeningRef","outer-adhesive":"outerAdhesiveOpeningRef",
                              "inner-adhesive":"liningOpeningRef","lining":"liningOpeningRef"}[material]]
                if ref:
                    refs.append(ref)
            if not refs:
                refs.extend(body["cameraCutRefs"] or [camera["apertureRef"]])
        elif camera and category in ("mechanical","spatialThickness","keepout","manufacturing"):
            refs.extend([camera["frameSurfaceRef"]] if camera["frameSurfaceRef"] else [])
            if category == "keepout":
                refs.extend(body["cameraCutRefs"])
                refs.extend(camera[key] for key in ("leatherOpeningRef","outerAdhesiveOpeningRef","liningOpeningRef") if camera[key])
        elif category == "magSafe" and magnets:
            refs.extend(magnets["ringRefs"] + magnets["alignmentRefs"])
        elif category == "geometry" and body:
            refs.extend(body["cameraCutRefs"] or [body["boundsRef"]])
        refs = list(dict.fromkeys(refs))
        measurement = "validation." + finding.id
        if finding.measured is not None:
            component = parts[0] if parts else "TPU_Case"
            confidence = finding.confidence if finding.confidence in (
                "manufacturerNominal","derivedFromManufacturer","engineeringBound","provisional","notApplicable") else "unknown"
            # Methods with explanatory prose keep their original text in evidence.
            method = finding.method if finding.method.isidentifier() else "engineeringFinding"
            measures.add(measurement,finding.measured,refs,component=component,unit=finding.unit,method=method,
                         source="engineering",error=finding.error,evidence=finding.sources,confidence=confidence)
        parameters = []
        for name in finding.parameters:
            param = PARAMETER_ALIASES.get(name, name if name in values else "camera-system." + name)
            if param in values and param not in parameters:
                parameters.append(param)
        record.update(domain=category, componentRefs=parts, geometryRefs=refs, parameterRefs=parameters,
                      measurementRefs=[measurement] if finding.measured is not None else [])
        if surface:
            record["evidence"]["criticalSurface"] = json_evidence(surface)
        records.append(record)
        if finding.status in ("fail","inconclusive","warning","unsupported"):
            diagnostics.append(diagnostic(finding.id,category,finding.reason,severity=record["result"]["severity"],
                                          arguments={"status":finding.status,"criticalXYZmm":record["evidence"]["criticalXYZmm"],
                                                     "method":finding.method,"policyOutcome":record["result"]["policyOutcome"]},
                                          parameters=parameters,components=parts,measured=finding.measured,
                                          limit=finding.threshold,unit=finding.unit if finding.measured is not None or
                                          finding.threshold is not None else None, followup=finding.followup,
                                          direction="camera.reviewLocalOpeningAndCrest" if finding.id.startswith("optics.flash")
                                          and finding.status=="fail" else None))
    return records, diagnostics

# A legacy/template check can have several independent findings. Links carry
# coverage only. A related screen does not grant the template gate a pass.
POLICY_COVERAGE = {
    "camera.phone":("geometry.platform","geometry.feature."),
    "camera.flash":("optics.flash.",),
    "camera.fov":("optics.lens.",),
    "camera.microphone":("optics.microphone.", "optics.microphone-source"),
    "camera.frame-wall":("thickness.", "geometry.radialWeb", "geometry.upperWall"),
    "camera.retention":("mechanics.capture","geometry.capture","geometry.upperFlange"),
    "camera.simple":("engineering.geometry","verification.brep"),
    "camera.connectivity":("verification.brep",),
    "camera.sidewalls":("geometry.sidewall","geometry.access."),
    "camera.magsafe":("geometry.magsafe.","magnet."),
    "camera.lens-protection":("protection.",),
    "keepout.dielectricThickness":("keepout.dielectricThickness",),
    "keepout.materialCompliance":("keepout.material.","verification.rf"),
    "camera.tpu-thickness":("geometry.sidewall","magnet.rear-skin","verification.brep"),
    "camera.mating-fit":("mechanics.fit","mechanics.radial-fit","mechanics.axial-fit","mechanics.glass"),
    "camera.mechanical-installation":("mechanics.installation","mechanics.installation.axial"),
    "camera.printability":("manufacturing.",),
    "camera.sensor-access":("optics.microphone.","verification.fit"),
}


def policy_coverage(policy, records):
    def linked(id_, check_id):
        return any(check_id.startswith(prefix) if prefix.endswith(".") else prefix == check_id
                   for prefix in POLICY_COVERAGE.get(id_, ()))
    ids = [row["result"]["checkId"] for row in records]
    return [{"checkId":rule["id"],"category":rule["category"],
             "findingRefs":[check for check in ids if linked(rule["id"],check)]}
            for rule in policy["requiredChecks"]]
