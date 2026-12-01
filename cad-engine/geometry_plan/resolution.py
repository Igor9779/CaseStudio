"""Resolve pinned inputs and an explicit, read-only catalogue of engineering trials."""

from dataclasses import asdict, dataclass, replace
from pathlib import Path

from camera_geometry import (
    AsymmetricShape, CameraInputs, FrameInputs, HeightInputs,
    ManualOpening, SectionRequest, mathematical_strategy_support, parameter_support,
)
from camera_library import _reference_contour_inputs, _reference_frame_inputs
from case_geometry import nominal_parameters, with_trial
from case_geometry.parameters import PARAMETER_DEPENDENCIES, OpeningWindow
from case_studio_contracts import _condition_holds, _condition_ids, _dependency_issues, validate_configuration
from geometry_core import GeometryError, Point2D
from reference_library import DATA, ROOT, _read_contract, load_reference



class InputError(ValueError):
    def __init__(self, code, path, message):
        self.code, self.path = code, path
        super().__init__(message)


@dataclass(frozen=True)
class LibraryInputs:
    snapshot: object
    profile: dict
    template: dict
    catalog: dict
    camera_catalog: dict
    registry: dict
    validation_policy: dict
    synthetic: bool = False
    validation_profile: dict | None = None


class GeometryLibrary:
    """Only verified repository records are available to the public JSON entry point."""

    def __init__(self, root=ROOT):
        self.root = Path(root).resolve()

    def published(self):
        snapshot = load_reference(self.root)
        template = snapshot.template
        catalog, _ = _read_contract(self.root, DATA / "current-parameter-catalog.json",
                                    "ParameterCatalog", template["catalogRef"])
        controls, _ = _read_contract(self.root, DATA / "camera-parameter-catalog.json",
                                     "ParameterCatalog", template["cameraParameterCatalogRef"])
        registry, _ = _read_contract(self.root, DATA / "camera-strategies.json",
                                     "CameraStrategyRegistry", template["cameraStrategyRegistryRef"])
        pin = template["validationPolicyRef"]
        policy, _ = _read_contract(self.root, Path("case-templates") / template["id"] /
                                   "validation-policy" / (pin["revision"] + ".json"), "CaseValidationPolicy", pin)
        return LibraryInputs(snapshot, snapshot.profile, template, catalog, controls, registry, policy)

    def load(self, configuration, validation_policy):
        loaded = self.published()
        known = loaded.snapshot.configuration
        for key in ("profileRef", "templateRef", "catalogRef"):
            if configuration[key] != known[key]:
                raise InputError("configuration." + key, "/configuration/" + key,
                                 "Expected the identity, revision and SHA-256 of a published library record.")
        if validation_policy != loaded.template["validationPolicyRef"]:
            raise InputError("configuration.validationPolicy", "/validationPolicy",
                             "Validation policy must match the pinned template policy.")
        return loaded


# Alternate engineering inputs have their own IDs when the public field is an output.
CAMERA_PREFIX = "camera-system."
TRIAL_PREFIX = "engineering."
CAMERA_TRIALS = {
    "strategy": ("camera", "strategy"), "cornerRadius": ("camera", "corner_radius"),
    "asymmetricContour": ("camera", "asymmetric"), "cameraClearance": ("camera", "camera_clearance"),
    "flashClearance": ("camera", "flash_clearance"), "openingPosition": ("camera", "opening_position"),
    "frameEnabled": ("frame", "enabled"), "frameWallThickness": ("offsets", "wall"),
    "radialFitClearance": ("offsets", "fit"), "flangeOverlap": ("offsets", "flange_overlap"),
    "leatherOpeningAllowance": ("offsets", "leather_allowance"), "liningOpeningAllowance": ("offsets", "lining_allowance"),
    "frameHeight": ("height", "maximum"), "variableHeightProfile": ("height", "mode"),
    "transitionLength": ("height", "transition_length"), "axialFitClearance": ("groove", "axial_clearance"),
    "innerFlangeThickness": ("groove", "inner_flange_thickness"), "outerFlangeThickness": ("groove", "outer_flange_thickness"),
    "innerBevelEnabled": ("bevel", "enabled"), "bevelWidth": ("bevel", "width"), "bevelAngle": ("bevel", "angle_degrees"),
    "magsafeEnabled": ("features", "magsafe"), "leatherEnabled": ("features", "leather"), "liningEnabled": ("features", "lining"),
}
ALTERNATES = {
    "manualOpening": ("camera", "manual"), "additionalSections": ("camera", "additional_sections"),
    "grooveDepth": ("groove", "depth"), "grooveWidth": ("groove", "width"),
    "frameMinimumHeight": ("height", "minimum"), "heightDatum": ("height", "datum"),
}
COMPONENTS = ("TPU_Case", "Camera_Frame", "Outer_Leather", "Outer_Adhesive", "Inner_Lining",
              "Inner_Adhesive", "MagSafe_Ring", "MagSafe_Alignment", "Phone_Reference")
PHASES = {
    "body": ("body", "cavity", "functional", "materials", "magsafe", "camera", "frame", "finish"),
    "access": ("functional", "magsafe", "camera", "frame"),
    "magnets": ("magsafe", "camera", "frame"),
    "materials": ("materials", "magsafe", "camera", "frame", "groove", "bevel", "finish"),
    "camera": ("camera", "frame", "groove", "bevel", "finish"),
    "offsets": ("camera", "frame", "groove", "bevel", "finish"),
    "frame": ("camera", "frame", "groove", "bevel", "finish"),
    "height": ("frame", "bevel"),
    "groove": ("frame", "groove", "finish"),
    "bevel": ("frame", "bevel"),
    "features": ("materials", "magsafe", "camera", "frame", "groove", "bevel", "finish"),
}
PHASE_COMPONENTS = {
    "body": COMPONENTS[:8], "access": ("TPU_Case", "Camera_Frame", "MagSafe_Ring", "MagSafe_Alignment"),
    "magnets": ("TPU_Case", "MagSafe_Ring", "MagSafe_Alignment"),
    "materials": COMPONENTS[:8], "camera": COMPONENTS[:6], "offsets": COMPONENTS[:6],
    "frame": COMPONENTS[:6], "height": ("Camera_Frame",), "groove": ("Camera_Frame", "Inner_Lining", "Inner_Adhesive"),
    "bevel": ("Camera_Frame",), "features": COMPONENTS[:8],
}


def _trial_error(id_, code, message):
    return InputError(code, "/calculationPolicy/trialInputs/" + id_.replace("~", "~0").replace("/", "~1"), message)


def _number(value):
    if type(value) not in (int, float) or not -1e4 <= value <= 1e4:
        raise ValueError("Expected a finite trial number in the supported input range.")
    return value


def _boolean(value):
    if type(value) is not bool:
        raise ValueError("Expected a Boolean flag.")
    return value


def _choice(value, options):
    if value not in options:
        raise ValueError("Unknown option.")
    return value


def _point(value):
    if not isinstance(value, dict) or set(value) != {"x", "y"}:
        raise ValueError("Expected a point with x and y.")
    return Point2D(_number(value["x"]), _number(value["y"]))


def _rows(value, names, convert):
    if not isinstance(value, list) or len(value) > 32:
        raise ValueError("Expected at most 32 records.")
    rows = []
    for row in value:
        if not isinstance(row, dict) or set(row) != set(names):
            raise ValueError("Unexpected or missing record fields.")
        rows.append(convert(**row))
    return tuple(rows)


def _role(value):
    from re import fullmatch
    if not isinstance(value, str) or fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,127}", value) is None:
        raise ValueError("Expected a stable identifier.")
    return value


def _asymmetric(value):
    if not isinstance(value, dict):
        raise ValueError("Expected an asymmetric settings object.")
    settings = {}
    names = {"cameraRadius":"camera_radius", "cameraSpan":"camera_span", "flashRadius":"flash_radius",
             "flashShift":"flash_shift", "shoulderRadius":"shoulder_radius", "transitionLength":"transition_length",
             "flashExtension":"flash_extension", "stations":"stations"}
    for key, child in value.items():
        if key not in names:
            raise ValueError("Unknown asymmetric control.")
        if key == "stations":
            if type(child) is not int or not 16 <= child <= 256:
                raise ValueError("Expected an integer station count from 16 to 256.")
        else:
            child = _point(child) if key == "flashShift" else _number(child)
        settings[names[key]] = child
    return AsymmetricShape(**settings)


CONVERTERS = {
    "strategy": lambda v: _choice(v, ("auto", "asymmetric", "roundedRectangle", "capsule", "customContour")),
    "asymmetric": _asymmetric, "opening_position": _point,
    "manual": lambda v: ManualOpening(_number(v["width"]), _number(v["height"]), _point(v["center"]))
              if isinstance(v, dict) and set(v) == {"width", "height", "center"} else _missing_manual(),
    "additional_sections": lambda v: _rows(v, ("role", "z", "offset"),
                                           lambda role, z, offset: SectionRequest(_role(role), _number(z), _number(offset))),
    "mode": lambda v: _choice(v, ("uniform", "variable", "meridianLimited")),
    "datum": lambda v: _choice(v, ("skin", "rearGlass", "tpu", "lensTop")),
    "enabled": _boolean, "magsafe": _boolean, "leather": _boolean, "lining": _boolean,
    "center": _point, "alignment_center": _point,
    "strategyBody": lambda v: _choice(v, ("mergedOpen", "separateOpen")),
    "windows": lambda v: _rows(v, ("zone", "low", "high"),
                               lambda zone, low, high: OpeningWindow(_role(zone), _number(low), _number(high))),
}


def _missing_manual():
    raise ValueError("A manual opening needs width, height and center.")


LOCKED_CLASSIFICATIONS = {"phoneProfile", "derived", "internal", "engineeringConstraint"}


def trial_ids(definitions):
    body_ids = {key for key in PARAMETER_DEPENDENCIES if
                definitions.get(key, {}).get("classification") not in LOCKED_CLASSIFICATIONS}
    return body_ids | {CAMERA_PREFIX + key for key in CAMERA_TRIALS} | {TRIAL_PREFIX + key for key in ALTERNATES}


def _trial_inputs(policy, definitions):
    groups = {key:{} for key in PHASES}
    body_changes = {}
    for id_, value in policy.get("trialInputs", {}).items():
        definition = definitions.get(id_, {})
        short = id_.removeprefix(CAMERA_PREFIX)
        field = (CAMERA_TRIALS.get(short) if id_.startswith(CAMERA_PREFIX) else
                 ALTERNATES.get(id_.removeprefix(TRIAL_PREFIX)) if id_.startswith(TRIAL_PREFIX) else None)
        if id_ == "camera-system.frameMaterial":
            raise _trial_error(id_, "parameter.unsupported", "Frame material remains planned.")
        if definition.get("classification") in LOCKED_CLASSIFICATIONS:
            raise _trial_error(id_, "parameter.readOnly", "Factory, derived, internal and constraint values are read-only.")
        try:
            if field:
                group, name = field
                groups[group][name] = CONVERTERS.get(name, _number)(value)
            elif id_ in PARAMETER_DEPENDENCIES:
                target = PARAMETER_DEPENDENCIES[id_][0].split(".")
                group, name = target
                convert = _number
                if group in ("access","magnets"):
                    convert = CONVERTERS.get("strategyBody" if name == "strategy" else name, _number)
                body_changes[id_] = convert(value)
            else:
                raise _trial_error(id_, "parameter.unsupported", "No engineering input is available for this parameter.")
        except GeometryError as error:
            raise _trial_error(id_, error.diagnostic.code, error.diagnostic.message) from error
        except (ValueError, TypeError) as error:
            if isinstance(error, InputError):
                raise
            raise _trial_error(id_, "parameter.value", str(error)) from error
    return groups, body_changes


@dataclass(frozen=True)
class Resolution:
    library: LibraryInputs
    configuration: dict
    view: dict
    nominal: object
    limits: object
    changes: dict
    camera: CameraInputs
    offsets: object
    frame: FrameInputs
    seed: tuple | None
    platform_radius: float | None
    archived: bool


def resolve(request, library):
    cfg, policy = request["configuration"], request["calculationPolicy"]
    loaded = library.load(cfg, request["validationPolicy"])
    original = loaded.snapshot.configuration
    if "reference" in cfg and cfg != original:
        raise InputError("configuration.reference", "/configuration/reference",
                         "Only the exact published reference metadata may be supplied.")
    checked = validate_configuration(cfg, loaded.catalog, catalog_sha256=cfg["catalogRef"]["sha256"])
    if not checked["ok"] or cfg["overrides"]:
        first = checked["issues"][0] if not checked["ok"] else {
            "code":"parameter.readOnly", "path":"/overrides", "message":"Published parameters remain read-only."}
        raise InputError(first["code"], "/configuration" + first["path"], first["message"])
    archived = policy["mode"] == "reference"
    if archived and (cfg != original or policy.get("trialInputs") or loaded.synthetic):
        raise InputError("configuration.archiveScope", "/calculationPolicy",
                         "Archive calculation requires the exact pinned reference and no trial inputs.")
    profile, template = loaded.profile, loaded.template
    if any(profile["capabilities"].get(key) != "present" for key in template["requiredCapabilities"]):
        raise InputError("configuration.capability", "/configuration/profileRef", "A required capability is absent.")
    if cfg["catalogRef"] != loaded.template["catalogRef"]:
        raise InputError("configuration.catalogRef","/configuration/catalogRef","Catalogue does not belong to the template.")
    definitions = {row["id"]:row for catalog in (loaded.catalog, loaded.camera_catalog) for row in catalog["definitions"]}
    if _dependency_issues(list(definitions.values())):
        raise RuntimeError("The pinned catalogue contains an invalid dependency graph.")
    groups, changes = _trial_inputs(policy, definitions)
    defaults_cfg = cfg if loaded.synthetic else original
    nominal, limits = nominal_parameters(loaded.catalog, defaults_cfg)
    finish = groups["features"]
    magnetic = finish.get("magsafe", nominal.magnets.enabled)
    if "magsafe" in finish:
        if "preview.magSafeEnabled" in changes:
            raise _trial_error("camera-system.magsafeEnabled", "parameter.duplicate", "MagSafe enable flag is repeated.")
        changes["preview.magSafeEnabled"] = magnetic
    for feature, key, adhesive in (("leather","v64.LEATHER","preview.outerAdhesive"),
                                   ("lining","v64.LINING","preview.innerAdhesive")):
        if feature in finish and not finish[feature]:
            if any(changes.get(id_, 0) != 0 for id_ in (key, adhesive)):
                raise _trial_error("camera-system." + feature + "Enabled", "parameter.conflict",
                                   "A disabled finish conflicts with a nonzero thickness.")
            changes.update({key:0., adhesive:0.})
    try:
        effective = with_trial(nominal, changes)
    except GeometryError as error:
        raise InputError(error.diagnostic.code,"/calculationPolicy/trialInputs",error.diagnostic.message) from error
    if any(finish.get(name) is True and getattr(effective.materials, name) <= 0 for name in ("leather", "lining")):
        raise InputError("parameter.conflict", "/calculationPolicy/trialInputs", "An enabled finish requires a layer thickness.")
    offsets, seed, radius = _reference_contour_inputs(loaded.snapshot)
    defaults = FrameInputs() if loaded.synthetic else _reference_frame_inputs(loaded.snapshot, nominal)
    groove_changes, height_changes, bevel_changes = groups["groove"], groups["height"], groups["bevel"]
    if "width" in groove_changes:
        groove_changes["mode"] = "manual"
    if "angle_degrees" in bevel_changes:
        if "width" in bevel_changes:
            raise _trial_error("camera-system.bevelAngle", "parameter.conflict", "Choose a bevel width or angle.")
        bevel_changes["width"] = None
    height = defaults.height
    if height_changes:
        base = height or HeightInputs()
        if height_changes.get("mode",base.mode) != "meridianLimited":
            base = replace(base, meridian_policy=None)
        if height_changes.get("mode",base.mode) == "uniform":
            base = replace(base, minimum=None)
        height = replace(base, **height_changes)
    frame = replace(defaults, height=height, groove=replace(defaults.groove, **groove_changes),
                    bevel=replace(defaults.bevel, **bevel_changes), **groups["frame"])
    camera_args = dict(groups["camera"])
    manual = camera_args.pop("manual", None)
    position = camera_args.pop("opening_position", None)
    if position is not None:
        if manual is None:
            raise _trial_error("camera-system.openingPosition", "parameter.requires", "Position requires a manual opening.")
        manual = replace(manual, center=position)
    try:
        camera = CameraInputs(sizing="manual" if manual else "automatic", manual=manual, **camera_args)
        offsets = replace(offsets, **groups["offsets"])
    except GeometryError as error:
        raise InputError(error.diagnostic.code, "/calculationPolicy/trialInputs", error.diagnostic.message) from error
    features = {"camera-frame":frame.enabled, "magsafe":effective.magnets.enabled,
                "leather":bool(effective.materials.leather), "lining":bool(effective.materials.lining)}
    view = {"values": resolve_values(loaded, policy, definitions, effective, limits, camera, offsets, frame, features),
            "strategies": dict(mathematical_strategy_support(loaded.registry)),
            "capabilities": profile["capabilities"], "synthetic": loaded.synthetic,
            "features":features, "constraints":asdict(limits)}
    # The body planner uses the archive ID and guard only with the published record.
    # Dynamic samples keep the same geometric guard without using archived checks for approval.
    cfg_for_math = original if archived else {key:value for key,value in cfg.items() if key != "reference"}
    return Resolution(loaded, cfg_for_math, view, nominal, limits, changes, camera, offsets, frame,
                      None if loaded.synthetic else seed, None if loaded.synthetic else radius, archived)


def parameter_row(source, source_ref, *, value=..., support="supported", group=None, definition=None,
                  applicable=True, available=False, trial_editable=False):
    definition = definition or {}
    result = {"source":source,"sourceRef":source_ref,"support":support,"readOnly":True,
              "applicable":applicable,"available":available,"trialEditable":trial_editable,
              "dependencies":list(dict.fromkeys((*definition.get("dependsOn", []),
                  *(key for field in ("availableWhen","visibleWhen","requires")
                    for key in _condition_ids(definition.get(field)))))),
              "affectedComponents":list(PHASE_COMPONENTS.get(group, ())),
              "affectedStages":list(PHASES.get(group, ())) + (["validation","operations","export"] if group else []),
              "unit":definition.get("unit"),"limits":definition.get("range")}
    if value is not ...:
        result["value"] = value
    return result


def _json(value):
    if isinstance(value, tuple):
        return [_json(child) for child in value]
    if isinstance(value, dict):
        return {key:_json(child) for key,child in value.items()}
    return value


def resolve_values(loaded, policy, definitions, effective, limits, camera, offsets, frame, features):
    supplied = policy.get("trialInputs", {})
    camera_support = {row.id:row.mathematics for row in parameter_support(loaded.camera_catalog)}
    trusted_values = {id_:row["defaultValue"] for id_,row in definitions.items() if "defaultValue" in row}
    trusted_values.update(supplied)
    groups = {"camera":camera,"offsets":offsets,"frame":frame,"height":frame.height,
              "groove":frame.groove,"bevel":frame.bevel,
              "features":{"magsafe":features["magsafe"],"leather":features["leather"],"lining":features["lining"]}}
    induced = {}
    for feature, keys in (("leather",("v64.LEATHER","preview.outerAdhesive")),
                          ("lining",("v64.LINING","preview.innerAdhesive")),
                          ("magsafe",("preview.magSafeEnabled",))):
        flag = CAMERA_PREFIX + feature + "Enabled"
        if flag in supplied and (feature == "magsafe" or supplied[flag] is False):
            induced.update({key:flag for key in keys if key not in supplied})
    output = {}
    editable = trial_ids(definitions) if policy["mode"] == "engineering" else set()
    for id_, definition in definitions.items():
        trial_ref = id_ if id_ in supplied else induced.get(id_)
        classification = definition["classification"]
        default = definition.get("defaultValue", ...)
        family = None
        if id_ in PARAMETER_DEPENDENCIES:
            family, field = PARAMETER_DEPENDENCIES[id_][0].split(".")
            default = getattr(getattr(effective, family), field)
            if isinstance(default, Point2D):
                default = {"x":default.x,"y":default.y}
            if field == "windows":
                default = [asdict(item) for item in default]
        if id_ in camera_support and id_.removeprefix(CAMERA_PREFIX) in CAMERA_TRIALS:
            family, field = CAMERA_TRIALS[id_.removeprefix(CAMERA_PREFIX)]
            data = groups[family]
            default = data.get(field, ...) if isinstance(data, dict) else getattr(data,field, ...)
            if id_ == "camera-system.openingPosition":
                default = asdict(camera.manual.center) if camera.manual else None
            if field == "asymmetric" and default is not None:
                default = asdict(default)
        source = ("engineeringTrial" if trial_ref else "manufacturer" if classification == "phoneProfile"
                  else "constraint" if classification == "engineeringConstraint" else "internal" if classification == "internal"
                  else "archived" if classification == "derived" and default is not ... else "derived" if classification == "derived"
                  else "templateDefault" if id_ == "camera-system.strategy" else
                  "engineeringDefault" if id_ in camera_support else "catalogDefault")
        source_ref = ("/calculationPolicy/trialInputs/" + trial_ref if trial_ref else
                      loaded.template["id"] if source == "templateDefault" else
                      loaded.camera_catalog["id"] if id_ in camera_support else loaded.catalog["id"])
        if source == "manufacturer":
            field = {"fusion.phoneWidth":"width","fusion.phoneHeight":"height","fusion.phoneThickness":"thickness"}.get(id_)
            default = loaded.profile["body"]["dimensions"][field] if field else ...
            source_ref = loaded.profile["identity"]["id"]
        applicable = all(_condition_holds(definition[key], trusted_values)
                         for key in ("availableWhen", "requires") if key in definition)
        if id_ in camera_support:
            if family in ("height","bevel","groove","offsets") and not features["camera-frame"]:
                applicable = False
            if id_ in ("camera-system.cornerRadius","camera-system.asymmetricContour"):
                strategy = camera.strategy
                applicable = strategy in ("auto", "roundedRectangle" if id_.endswith("cornerRadius") else "asymmetric")
        elif family == "magnets" and id_ != "preview.magSafeEnabled":
            applicable = applicable and features["magsafe"]
        support = camera_support.get(id_, "supported" if family else definition["implementation"])
        if support in ("planned","unsupported"):
            source = "unsupported"
            default = ...
        output[id_] = parameter_row(source, source_ref, value=default, support=support, group=family,
                                    definition=definition, applicable=applicable,
                                    available=applicable and support in ("supported","supportedWithLimits","implemented","partial"),
                                    trial_editable=applicable and id_ in editable)
    for id_ in sorted(set(PARAMETER_DEPENDENCIES) - definitions.keys() | {TRIAL_PREFIX + key for key in ALTERNATES}):
        trial_ref = id_ if id_ in supplied else induced.get(id_)
        body_path = PARAMETER_DEPENDENCIES.get(id_)
        family = body_path[0].split(".")[0] if body_path else ALTERNATES[id_.removeprefix(TRIAL_PREFIX)][0]
        value = supplied.get(id_, ...)
        if body_path and value is ...:
            group, name = body_path[0].split(".")
            value = getattr(getattr(effective, group), name)
            if isinstance(value, Point2D):
                value = asdict(value)
            if name == "windows":
                value = [asdict(item) for item in value]
        output[id_] = parameter_row("engineeringTrial" if trial_ref else "engineeringDefault",
                                    "/calculationPolicy/trialInputs/" + trial_ref if trial_ref else "caseGeometry",
                                    value=value, group=family, available=True, trial_editable=id_ in editable)
    for name,value in asdict(limits).items():
        output["constraint." + name] = parameter_row("constraint", "caseGeometry", value=value)
    return _json(output)
