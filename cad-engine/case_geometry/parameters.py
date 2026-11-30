"""Engineering inputs, distinct from factory dimensions and public edit policy."""

from dataclasses import dataclass, fields, replace
from collections.abc import Mapping
from types import MappingProxyType

from geometry_core import GeometryError, Point2D
from geometry_core.units import finite


@dataclass(frozen=True, slots=True)
class BodyParameters:
    fit_x: float
    fit_y: float
    wall: float
    back: float
    rear_air: float
    front_clearance: float
    rim_height: float
    rim_inset: float
    outer_radius: float
    inner_radius: float
    rim_radius: float
    support_inset: float
    support_top: float
    support_start: float
    support_end: float
    wall_height: float | None = None


@dataclass(frozen=True, slots=True)
class OpeningWindow:
    zone: str
    low: float
    high: float

    def __post_init__(self):
        if not self.zone or finite(self.low,"opening low") >= finite(self.high,"opening high"):
            raise GeometryError("access.window", "An opening window requires an ordered interval.")


@dataclass(frozen=True, slots=True)
class AccessParameters:
    transition: float
    functional_clearance: float
    side_extra: float
    bottom_extra: float
    button_lip: float
    control_lip: float
    bottom_lip: float
    cutout_radius: float
    overrun: float
    control_min_flare: float
    strategy: str = "mergedOpen"
    windows: tuple[OpeningWindow, ...] = ()


@dataclass(frozen=True, slots=True)
class MagnetParameters:
    enabled: bool
    ring_od: float
    ring_id: float
    depth: float
    insert: float
    alignment_width: float
    alignment_length: float
    gap: float
    adhesive: float = 0.
    center: Point2D | None = None
    alignment_radius: float | None = None
    alignment_center: Point2D | None = None


@dataclass(frozen=True, slots=True)
class MaterialParameters:
    outer_adhesive: float
    leather: float
    inner_adhesive: float
    lining: float


@dataclass(frozen=True, slots=True)
class EngineeringConstraints:
    minimum_web: float
    minimum_magnet_skin: float
    probe_inset: float
    legacy_coordinate_mm: float
    maximum_rear_envelope: float
    bottom_corner_drift: float = .05
    bottom_access_reserve: float = .02
    control_depth_reserve: float = 1.5

    def __post_init__(self):
        for field in fields(self):
            if finite(getattr(self, field.name), field.name) <= 0:
                raise GeometryError("constraints.positive", f"{field.name} must be positive.")
        if not self.legacy_coordinate_mm < self.probe_inset < min(self.minimum_web,self.minimum_magnet_skin):
            raise GeometryError("constraints.scale", "Probe and numerical tolerances must be smaller than material limits.")


@dataclass(frozen=True, slots=True)
class CaseParameters:
    body: BodyParameters
    access: AccessParameters
    magnets: MagnetParameters
    materials: MaterialParameters
    evidence: tuple[str, ...] = ()


# Stable contract IDs where they already exist. Preview-only keys describe
# inputs which the published catalog has no editable representation for yet.
PARAMETER_DEPENDENCIES = MappingProxyType({
    "fusion.fitClearance": ("body.fit_x", "body.fit_y", "walls", "rim", "accessFlare", "bendStations"),
    "preview.fitX": ("body.fit_x", "cavity", "walls", "access"),
    "preview.fitY": ("body.fit_y", "cavity", "walls", "access"),
    "fusion.wallThickness": ("body.wall", "walls", "accessFlare", "cutDepth", "outerBend", "bendStations"),
    "fusion.backThickness": ("body.back", "panel", "outerBend", "magnetSkin", "stack"),
    "fusion.rearAirGap": ("body.rear_air", "floor", "lipZ", "magnetGlassGap", "stack"),
    "preview.wallHeight": ("body.wall_height", "wallTop", "rimZ", "shoulders"),
    "fusion.frontGlassGap": ("body.front_clearance", "wallTop", "rimZ"),
    "fusion.lipHeight": ("body.rim_height", "rimZ", "shoulders"),
    "fusion.retentionInset": ("body.rim_inset", "rim", "cutDepth", "rimCoverage"),
    "fusion.outerFillet": ("body.outer_radius", "rearFace", "bendStations"),
    "fusion.innerFillet": ("body.inner_radius", "floorFace", "transverseBend"),
    "fusion.lipFillet": ("body.rim_radius", "rimPlan"),
    "fusion.supportInset": ("body.support_inset", "supports", "supportClearing"),
    "fusion.supportTop": ("body.support_top", "supports"),
    "fusion.supportY1": ("body.support_start", "supports", "supportClearing"),
    "fusion.supportY2": ("body.support_end", "supports", "supportClearing"),
    "fusion.openCutoutTransitionLength": ("access.transition", "shoulders", "bottomCutDepth", "bendStations", "ligaments"),
    "fusion.buttonClearance": ("access.functional_clearance", "accessEnvelopes", "usbFloor", "lipZ"),
    "fusion.buttonCutoutExtraClearance": ("access.side_extra", "sideWidths", "sideAccess"),
    "fusion.bottomCutoutExtraClearance": ("access.bottom_extra", "bottomWidth", "bottomLip"),
    "fusion.openCutoutButtonLipHeight": ("access.button_lip", "buttonLip", "shoulders"),
    "fusion.openCutoutControlLipHeight": ("access.control_lip", "controlLip", "shoulders"),
    "fusion.openCutoutBottomLipHeight": ("access.bottom_lip", "bottomLip", "shoulders"),
    "fusion.cutoutRadius": ("access.cutout_radius", "usbWidth", "cornerReserve"),
    "fusion.cutoutOverrun": ("access.overrun", "cutDepth", "supportClearing", "toolContours"),
    "fusion.controlOpeningMinFlare": ("access.control_min_flare", "controlEnvelope", "sideWidths"),
    "preview.openingStrategy": ("access.strategy", "grouping", "bendStations", "ligaments"),
    "preview.openingWindows": ("access.windows", "plateau", "shoulders", "functionalCoverage"),
    "preview.magSafeEnabled": ("magnets.enabled", "pockets", "stack"),
    "fusion.magSafeOuterDiameter": ("magnets.ring_od", "ring", "alignment", "conflicts"),
    "fusion.magSafeInnerDiameter": ("magnets.ring_id", "ring"),
    "fusion.magSafePocketDepth": ("magnets.depth", "magnetSkin", "magnetGlassGap"),
    "fusion.magSafeInsertThickness": ("magnets.insert", "magnetGlassGap", "stack"),
    "fusion.magSafeAlignmentWidth": ("magnets.alignment_width", "alignment", "conflicts"),
    "fusion.magSafeAlignmentLength": ("magnets.alignment_length", "alignment", "conflicts"),
    "fusion.magSafeAlignmentGap": ("magnets.gap", "alignment", "conflicts"),
    "preview.magnetAdhesive": ("magnets.adhesive", "magnetGlassGap", "stack"),
    "preview.ringCenter": ("magnets.center", "ring", "alignment", "conflicts"),
    "preview.alignmentCornerRadius": ("magnets.alignment_radius", "alignment", "conflicts"),
    "preview.alignmentCenter": ("magnets.alignment_center", "alignment", "conflicts"),
    "preview.outerAdhesive": ("materials.outer_adhesive", "stack", "rearEnvelope"),
    "v64.LEATHER": ("materials.leather", "stack", "rearEnvelope"),
    "preview.innerAdhesive": ("materials.inner_adhesive", "stack", "magnetGlassGap"),
    "v64.LINING": ("materials.lining", "stack", "magnetGlassGap"),
})


def nominal_parameters(catalog, configuration) -> tuple[CaseParameters, EngineeringConstraints]:
    entries = {item["id"]: item for item in catalog["definitions"]}
    if (catalog["id"], catalog["revision"]) != (
        configuration["catalogRef"]["id"], configuration["catalogRef"]["revision"]
    ):
        raise GeometryError("configuration.catalog", "Configuration does not reference this catalog.")
    features = set(configuration.get("reference", {}).get("features", ()))
    used = set()

    def value(id_):
        if id_ not in entries or "defaultValue" not in entries[id_]:
            raise GeometryError("configuration.nominal", f"Missing nominal input {id_}.")
        used.add(id_)
        return finite(entries[id_]["defaultValue"], id_)

    def legacy(*keys):
        return tuple(value("fusion." + key) for key in keys)

    fit, = legacy("fitClearance")
    body = BodyParameters(fit, fit, *legacy(
        "wallThickness", "backThickness", "rearAirGap", "frontGlassGap",
        "lipHeight", "retentionInset", "outerFillet", "innerFillet", "lipFillet",
        "supportInset", "supportTop", "supportY1", "supportY2"))
    access = AccessParameters(*legacy(
        "openCutoutTransitionLength", "buttonClearance", "buttonCutoutExtraClearance",
        "bottomCutoutExtraClearance", "openCutoutButtonLipHeight", "openCutoutControlLipHeight",
        "openCutoutBottomLipHeight", "cutoutRadius", "cutoutOverrun", "controlOpeningMinFlare"))
    magnets = MagnetParameters("magsafe" in features, *legacy(
        "magSafeOuterDiameter", "magSafeInnerDiameter", "magSafePocketDepth",
        "magSafeInsertThickness", "magSafeAlignmentWidth", "magSafeAlignmentLength", "magSafeAlignmentGap"))
    adhesive = value("v64.ADHESIVE")
    materials = MaterialParameters(
        adhesive if "leather" in features else 0., value("v64.LEATHER") if "leather" in features else 0.,
        adhesive if "lining" in features else 0., value("v64.LINING") if "lining" in features else 0.)
    constraints = EngineeringConstraints(
        value("fusion.minCutoutWeb"), value("v51.MAGSAFE_MIN_REAR_SKIN_MM"),
        value("v51.CHECK_INSET_MM"), 10*value("v51.COORDINATE_TOLERANCE_CM"), 2.10)
    return CaseParameters(body, access, magnets, materials, tuple(sorted(used))), constraints


def with_trial(parameters: CaseParameters, changes) -> CaseParameters:
    """Apply internal engineering inputs outside the published configuration."""
    if not isinstance(changes,Mapping):
        raise GeometryError("configuration.trial", "Expected a map of engineering inputs.")
    edits = {}
    for id_, value in changes.items():
        entry = PARAMETER_DEPENDENCIES.get(id_)
        if entry is None:
            raise GeometryError("configuration.unsupportedParameter", f"No geometric calculation for {id_}.")
        for qualified in (target for target in entry if "." in target):
            group, name = qualified.split(".")
            group_edits = edits.setdefault(group, {})
            if name in group_edits:
                raise GeometryError("configuration.duplicate", f"Repeated engineering input {qualified}.")
            group_edits[name] = value
    return replace(parameters, **{group: replace(getattr(parameters, group), **values)
                                  for group, values in edits.items()})
