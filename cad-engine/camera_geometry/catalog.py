"""Runtime mathematical support for the existing, pinned camera definitions."""

from dataclasses import dataclass

from geometry_core import GeometryError


@dataclass(frozen=True, slots=True)
class ParameterSupport:
    id: str
    edit_policy: str
    mathematics: str
    engineering_path: str | None
    pending: tuple[str,...]


# Engineering paths and derived outputs leave the public edit policy intact.
_ENGINEERING = {
    "strategy":"options.strategy",
    "openingWidth":"options.manual.width",
    "openingHeight":"options.manual.height",
    "openingPosition":"options.manual.center",
    "cornerRadius":"options.corner_radius",
    "asymmetricContour":"options.asymmetric",
    "cameraClearance":"options.camera_clearance",
    "flashClearance":"options.flash_clearance",
    "frameWallThickness":"offsets.wall",
    "radialFitClearance":"offsets.fit",
    "flangeOverlap":"offsets.flange_overlap",
    "leatherOpeningAllowance":"offsets.leather_allowance",
    "liningOpeningAllowance":"offsets.lining_allowance",
    "frameEnabled": "frame.enabled",
    "frameHeight": "frame.height.maximum",
    "variableHeightProfile": "frame.height",
    "grooveDepth": "frame.groove.depth",
    "grooveWidth": "frame.groove.width",
    "axialFitClearance": "frame.groove.axial_clearance",
    "innerFlangeThickness": "frame.groove.inner_flange_thickness",
    "outerFlangeThickness": "frame.groove.outer_flange_thickness",
    "innerBevelEnabled": "frame.bevel.enabled",
    "bevelAngle": "frame.bevel.angle_degrees",
    "bevelWidth": "frame.bevel.width",
    "transitionLength": "frame.height.transition_length",
    "magsafeEnabled": "body_changes['preview.magSafeEnabled']",
    "leatherEnabled": "leather_enabled",
    "liningEnabled": "lining_enabled",
    "retainedStack": "plan.frame.groove.retained_stack_mm (derived)",
}

_LIMITED = {"frameHeight", "variableHeightProfile", "grooveDepth", "grooveWidth", "outerFlangeThickness",
            "bevelAngle", "bevelWidth", "transitionLength"}


def parameter_support(catalog):
    """Join runtime statuses to the existing definitions without repinning them."""
    definitions=catalog["definitions"]
    ids={row["id"] for row in definitions}
    if len(ids)!=len(definitions) or any("camera-system."+name not in ids for name in _ENGINEERING):
        raise GeometryError("camera.catalog", "Missing or duplicate published camera parameter definitions.")
    if any(row["editPolicy"]!="readOnly" for row in definitions):
        raise GeometryError("camera.catalog", "Engineering controls must not change the published edit policy.")
    pending=("spatialValidation","nativeBRep","physicalFit")
    result=[]
    for row in definitions:
        name = row["id"].removeprefix("camera-system.")
        path = _ENGINEERING.get(name)
        status = "planned" if path is None else "supportedWithLimits" if name in _LIMITED else "supported"
        result.append(ParameterSupport(row["id"],row["editPolicy"],status,path,pending))
    return tuple(result)


def mathematical_strategy_support(registry):
    statuses={"auto":"partial","asymmetric":"supported","roundedRectangle":"supported",
              "capsule":"planned","customContour":"planned"}
    if {row["id"] for row in registry["strategies"]}!=set(statuses):
        raise GeometryError("camera.catalog", "Unexpected camera strategy IDs.")
    return tuple((row["id"],statuses[row["id"]]) for row in registry["strategies"])
