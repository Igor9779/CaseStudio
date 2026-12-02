"""Select the dependency closure of the TPU base-body cut from a verified plan."""

from .coordinates import FusionCoordinates
from .operations import GraphError, index, sort_operations

ROOT = "op.case.cavityCut"
COMPONENT = "TPU_Case"
KINDS = frozenset(("createComponent", "createPlane", "sketchContour", "loft", "cut"))
EXECUTOR_VERSION = "1.0.0"
DIMENSION_TOLERANCE_MM = 0.03
DIMENSION_SOURCE = "native-body-prototype.dimension.v1"
SKETCH_TRANSFER_MM = 0.0001
SLICE_KEYS = ("rear", "outerLow", "outerTop", "floor", "innerLow", "innerTop", "screen")


def select(plan, targets):
    if COMPONENT not in targets:
        raise GraphError("Select TPU_Case to enable Native Body Prototype.")
    ops = index(plan["operations"], "operation")
    ordered = sort_operations(ops)
    closure = {ROOT}
    if ROOT not in ops:
        raise GraphError("The GeometryPlan has no TPU base-body cut.")
    for operation in reversed(ordered):
        if operation["id"] in closure:
            closure.update(operation["dependsOn"])
    selected = [o for o in ordered if o["id"] in closure]
    if any(o["componentRef"] != COMPONENT or o["kind"] not in KINDS for o in selected):
        raise GraphError("The base-body dependency closure contains unsupported work.")
    return ordered, selected


def dimension(id_, expected, unit="mm"):
    return {"id": id_, "unit": unit, "expected": expected,
            "tolerance": DIMENSION_TOLERANCE_MM if expected is not None else None,
            "toleranceSource": DIMENSION_SOURCE if expected is not None else None}


def expectations(bounds, values):
    lo, hi = (bounds[name] for name in ("minimum", "maximum"))
    measurements = [dimension("body." + name, hi[axis] - lo[axis])
                    for axis, name in zip("xyz", ("width", "height", "depth"))]
    for end in ("minimum", "maximum"):
        measurements.extend(dimension("body." + end + "." + axis, bounds[end][axis]) for axis in "xyz")
    for name in ("body.backThickness", "body.floorZ", "cavity.width", "cavity.height"):
        measurements.append(dimension(name, values[name]))
    for side, axis in zip(("left", "right", "top", "bottom"), "XXYY"):
        measurements.extend((dimension("wall." + side, values["body.wallThickness"]),
                             dimension("fit." + side, values["cavity.fit" + axis])))
    measurements.extend((dimension("cavity.rearAirGap", -values["body.floorZ"]),
                         dimension("body.volume", None, "mm3")))
    return measurements


def describe(plan, targets):
    ordered, selected = select(plan, targets)
    body = plan["geometry"]["body"]
    objects = index(plan["geometry"]["objects"], "geometry object")
    ops = index(selected, "base-body operation")

    def geometry(ref, kind):
        shape = objects.get(ref, {}).get("shape", {})
        if shape.get("kind") != kind:
            raise GraphError(f"Base body needs {ref} of kind {kind}.")
        return shape

    cut = ops[ROOT]
    if (cut["geometryRefs"] != [body["cavityRef"]] or len(cut["dependsOn"]) != 2
            or cut["kind"] != "cut" or cut["resultKind"] != "bodyFeature"):
        raise GraphError("Base-body cut must consume the declared exterior and cavity tool.")
    exterior, cavity = [ops[ref] for ref in cut["dependsOn"]]
    refs = body["profileRefs"]
    if (len(refs) != 7 or len(set(refs)) != 7 or exterior["geometryRefs"] != refs[:3]
            or cavity["geometryRefs"] != refs[3:] or exterior["kind"] != cavity["kind"]
            or exterior["kind"] != "loft" or exterior["resultKind"] != "bodyFeature"
            or cavity["resultKind"] != "tool" or len(selected) != 18):
        raise GraphError("Base body requires the declared three exterior and four cavity stations.")

    slices = {}
    for name, ref in zip(SLICE_KEYS, refs):
        section = geometry(ref, "section")
        plane = geometry(section["planeRef"], "plane")
        origin, normal = FusionCoordinates().plane(plane)
        if origin[:2] != (0, 0) or normal != (0, 0, 1):
            raise GraphError(f"{ref} must use the canonical +Z plane at the plan station.")
        contour = geometry(section["contourRef"], "normalOffset")
        if contour["baseRef"] != body["phoneOutlineRef"] or contour["distanceMm"] != section["offsetMm"]:
            raise GraphError(f"{ref} is not bound to its declared phone-outline offset.")
        slices[name] = {"reference": ref, "planeRef": section["planeRef"], "plane": plane,
                        "contourRef": section["contourRef"], "offset": contour["distanceMm"],
                        "z": plane["origin"]["z"]}

    z = {name: row["z"] for name, row in slices.items()}
    bounds = geometry(body["boundsRef"], "bounds")
    FusionCoordinates().bounds(bounds)
    values = {row["id"]: row["value"] for row in plan["measurements"]}
    required = ("body.backThickness", "body.floorZ", "body.wallThickness", "cavity.width",
                "cavity.height", "cavity.fitX", "cavity.fitY", "body.rimTopZ")
    if any(ref not in values for ref in required):
        raise GraphError("Missing native comparison dimensions in GeometryPlan.")
    offsets = {name: row["offset"] for name, row in slices.items()}
    if (not z["rear"] < z["outerLow"] < z["outerTop"] < z["screen"]
            or not z["rear"] < z["floor"] < z["innerLow"] < z["innerTop"] < z["screen"]
            or max(z["outerLow"], z["innerLow"]) >= z["innerTop"]
            or z["outerTop"] != z["innerTop"] or z["screen"] != bounds["maximum"]["z"]
            or z["screen"] != values["body.rimTopZ"] or z["rear"] != bounds["minimum"]["z"]
            or z["floor"] != values["body.floorZ"]
            or not offsets["rear"] < offsets["outerLow"] == offsets["outerTop"]
            or not offsets["floor"] < offsets["innerLow"] == offsets["innerTop"] < offsets["outerLow"]
            or not offsets["screen"] < offsets["innerTop"]):
        raise GraphError("The section order, matching straight profiles or rim extent is incompatible.")

    findings = [{"id": row["result"]["checkId"], "status": row["evidence"]["status"]}
                for row in plan["validation"]["records"]
                if row["evidence"]["status"] in ("fail", "inconclusive")]
    return {
        "operations": ordered,
        "selected": [o["id"] for o in selected],
        "slices": slices,
        "exterior": exterior["id"],
        "cavity": cavity["id"],
        "outline": geometry(body["phoneOutlineRef"], "contour"),
        "bounds": bounds,
        "measurements": expectations(bounds, values),
        "probeZ": (max(z["innerLow"], z["outerLow"]) + z["innerTop"]) / 2,
        "engineering": plan["readiness"]["engineering"],
        "findings": findings,
    }


def report_metadata(spec):
    return {"operations": [{"id": row["id"], "dependsOn": row["dependsOn"]}
                           for row in spec["operations"]],
            "selected": spec["selected"], "measurements": spec["measurements"]}
