"""Pure offline engineering validation for a calculated camera assembly."""

from dataclasses import dataclass
from hashlib import sha256

from geometry_core import GeometryError
from geometry_core.units import finite

from .keepout import keepout_checks
from .manufacturing import FdmInputs, fdm_checks
from .mechanics import magnet_checks, mechanics, protection
from .optics import check_optics
from .report import EngineeringReport, Finding
from .surfaces import material_layers


@dataclass(frozen=True, slots=True)
class EngineeringInputs:
    flash_margin_mm: float = .05
    axial_shift_reserve: float = .025
    lens_standoff_mm: float = .20
    minimum_glass_mm: float = .10
    minimum_wall_mm: float = .60
    minimum_flange_mm: float = .18
    minimum_magnet_skin_mm: float = .30
    fdm: FdmInputs = FdmInputs()

    def __post_init__(self):
        values = (self.flash_margin_mm, self.axial_shift_reserve, self.lens_standoff_mm, self.minimum_glass_mm,
                  self.minimum_wall_mm, self.minimum_flange_mm, self.minimum_magnet_skin_mm)
        if any(finite(v) < 0 for v in values) or not isinstance(self.fdm,FdmInputs):
            raise GeometryError("engineering.inputs", "Engineering thresholds require valid nonnegative millimetres and process inputs.")


def _configuration_identity(phone, plan, configuration):
    if configuration:
        return configuration
    id_ = phone["identity"]["id"]+"@"+phone["profileRevision"]
    if plan.camera.archived_configuration:
        return plan.camera.archived_configuration
    frame = plan.frame
    witness = (plan.camera.sections, plan.body.materials, plan.body.magnets,
               (frame.groove,frame.height,frame.bevel) if frame else None)
    return f"{id_}+trial.{sha256(repr(witness).encode()).hexdigest()[:12]}"


def _sections(frame):
    if frame is None:
        return ()
    stations = []
    length = -1.
    for row in frame.path.stations:
        if row.t == 0 or row.length_mm-length >= .09:
            stations.append(frame.section_at(row.span, row.t))
            length = row.length_mm
    return tuple(stations)


def validate_camera(phone, calculation, *, configuration=None, inputs=EngineeringInputs(),
                    verified_drawing=False):
    """Evaluate a planned assembly. The public pure call cannot issue exceptions."""
    return _validate(phone, calculation, configuration, inputs, verified_drawing)


def _validate(phone, calculation, configuration, inputs, verified_drawing, archive_exception=None):
    synthetic = phone["identity"]["id"].startswith(("test.", "synthetic.")) or phone["identity"].get(
        "manufacturer","").lower() == "synthetic"
    if not calculation.ok:
        checks = [Finding("engineering.geometry", "geometry", "fail", "bodyAndCameraPlanning",
                          "engineeringBound", "Base geometry prevented assembly planning.")]
        checks.extend(Finding(f"geometry.failure-{i}", "geometry", "fail", diagnostic.code,
                              "engineeringBound", diagnostic.message)
                      for i, diagnostic in enumerate(calculation.errors,1))
        checks.extend(Finding(f"{key}.not-run", category, "notRun", "missingGeometry", "unknown",
                              "No calculated geometry is available.") for key, category in (
                                  ("optics","opticalClearance"),("mechanics","geometry"),("thickness","geometry"),
                                  ("keepout","keepoutCompliance"),("manufacturing","manufacturing")))
        return EngineeringReport(configuration or phone["identity"]["id"], synthetic, tuple(checks), {})
    plan = calculation.plan
    if plan.body is None:
        raise GeometryError("engineering.body", "The camera plan must include its actual Case Body result.")
    parts = ("tpu", "camera-frame") if plan.frame else ("tpu",)
    configuration = _configuration_identity(phone, plan, configuration)
    layers, sections = material_layers(plan, plan.body), _sections(plan.frame)
    checks = [Finding("engineering.geometry", "geometry", "pass", "bodyAndCameraPlanning",
                      "engineeringBound", "Camera and body passed their dimensional, offset and topology checks.",
                      parts, plan.evidence)]
    checks.extend(Finding(f"geometry.{check.id}", "geometry", "pass", check.method, "engineeringBound",
                          "Geometric constraint from the shared contour plan.", parts, plan.evidence,
                          check.margin_mm, check.minimum_mm) for check in plan.checks)
    if not verified_drawing:
        checks.append(Finding("engineering.drawing", "geometry", "inconclusive", "drawingFingerprint", "unknown",
                              "No verified local manufacturer drawing is linked to this calculation."))
    else:
        refs = tuple(row["id"] for row in phone.get("sources", ()) if row["kind"] == "manufacturerDrawing")
        checks.append(Finding("engineering.drawing", "geometry", "pass", "drawingFingerprint", "manufacturerNominal",
                              "The local drawing revision and the designated Keepout section were verified.", sources=refs))
    details = {}
    for key, group in (
        ("optics", check_optics(phone, plan, layers, inputs)),
        ("mechanics", mechanics(plan, sections, inputs)),
        ("protection", protection(phone, plan, sections, inputs)),
        ("keepout", keepout_checks(phone, plan, layers, sections, verified_drawing)),
        ("magnet", magnet_checks(plan, inputs)),
        ("manufacturing", fdm_checks(plan, sections, inputs.fdm)),
    ):
        findings, measurements = group
        checks.extend(findings)
        details[key] = measurements
    checks.extend((
        Finding("verification.brep","nativeBRep","notRun","nativeGeometry","unknown",
                "Verify cut topology, exact contacts and minimum BRep walls.",parts, mandatory=False,stage="nativeBRep"),
        Finding("verification.fit","physicalFit","notRun","prototypeTests","unknown",
                "Verify injection or printing, acoustic performance, attachment, flat placement and impact.",parts,
                mandatory=False,stage="physicalFit"),
        Finding("verification.rf","physicalFit","notRun","rfAndCharging","unknown",
                "Verify dielectric materials, antenna effects and wireless charging on hardware.",parts,
                mandatory=False,stage="physicalFit"),
        Finding("verification.images","physicalFit","notRun","imagingTests","unknown",
                "Verify flash artifacts, processing, stray light and vignetting with the final material finish.",parts,
                mandatory=False,stage="physicalFit"),
    ))
    return EngineeringReport(configuration, synthetic, tuple(checks), details, archive_exception)
