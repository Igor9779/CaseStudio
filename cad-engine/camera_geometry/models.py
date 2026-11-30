"""Engineering inputs and immutable outputs for planar camera contour planning."""

from dataclasses import dataclass

from geometry_core import (
    BoundingBox2D, Contour, GeometryDiagnostic, GeometryError, Point2D, SpatialProfile,
)
from geometry_core.units import finite


@dataclass(frozen=True, slots=True)
class ManualOpening:
    width: float
    height: float
    center: Point2D

    def __post_init__(self):
        if min(finite(self.width), finite(self.height)) <= 0 or not isinstance(self.center, Point2D):
            raise GeometryError("camera.dimensions", "Manual opening needs positive dimensions and an XY center.")


@dataclass(frozen=True, slots=True)
class AsymmetricShape:
    camera_radius: float | None = None
    camera_span: float | None = None
    flash_radius: float | None = None
    flash_shift: Point2D = Point2D(0, 0)
    shoulder_radius: float = 3.2
    transition_length: float = .30
    flash_extension: float | None = None
    stations: int = 108


@dataclass(frozen=True, slots=True)
class MatingOffsets:
    wall: float
    fit: float
    flange_overlap: float
    leather_allowance: float = 0.
    lining_allowance: float = .10

    def __post_init__(self):
        wall, fit, capture, leather, lining = (
            finite(value) for value in
            (self.wall, self.fit, self.flange_overlap, self.leather_allowance, self.lining_allowance)
        )
        if min(wall, fit, capture) <= 0 or min(leather, lining) < 0:
            raise GeometryError("camera.mating", "Wall, fit and flange must be positive. Finish allowances cannot be negative.")


@dataclass(frozen=True, slots=True)
class SectionRequest:
    role: str
    z: float
    offset: float

    def __post_init__(self):
        if not isinstance(self.role, str) or not self.role.strip():
            raise GeometryError("camera.sectionRole", "Provide a section role.")
        finite(self.z, "section Z")
        finite(self.offset, "section offset")


@dataclass(frozen=True, slots=True)
class CameraInputs:
    strategy: str = "auto"
    sizing: str = "automatic"
    manual: ManualOpening | None = None
    corner_radius: float | None = None
    asymmetric: AsymmetricShape | None = None
    camera_clearance: float = 0.
    flash_clearance: float = 0.
    additional_sections: tuple[SectionRequest, ...] = ()

    def __post_init__(self):
        if self.sizing not in ("automatic", "manual") or (
            (self.sizing == "manual") != isinstance(self.manual, ManualOpening)
        ) or (self.sizing == "automatic" and self.manual is not None):
            raise GeometryError("camera.sizing", "Manual dimensions and position are required only in manual mode.")
        if self.asymmetric is not None and not isinstance(self.asymmetric, AsymmetricShape):
            raise GeometryError("camera.asymmetricInputs", "Expected typed asymmetric dimensions.")
        if min(finite(self.camera_clearance), finite(self.flash_clearance)) < 0:
            raise GeometryError("camera.clearance", "Planar feature clearances cannot be negative.")
        if self.corner_radius is not None and finite(self.corner_radius) <= 0:
            raise GeometryError("camera.cornerRadius", "Corner radius must be positive.")
        if not isinstance(self.additional_sections, tuple) or any(
            not isinstance(section, SectionRequest) for section in self.additional_sections
        ):
            raise GeometryError("camera.sectionRole", "Provide immutable typed section requests.")


@dataclass(frozen=True, slots=True)
class Feature:
    id: str
    kind: str
    center: Point2D
    radius: float
    evidence: str


@dataclass(frozen=True, slots=True)
class PlatformEnvelope:
    kind: str
    bounds: BoundingBox2D
    evidence: str
    axis: tuple[Point2D, Point2D] | None = None
    radius: float = 0.


@dataclass(frozen=True, slots=True)
class CameraSection:
    role: str
    z: float
    offset: float
    contour: Contour
    method: str

    @property
    def bounds(self) -> BoundingBox2D:
        return self.contour.bounds()


@dataclass(frozen=True, slots=True)
class CameraCheck:
    id: str
    margin_mm: float
    minimum_mm: float
    method: str


@dataclass(frozen=True, slots=True)
class CameraPlan:
    strategy: str
    applicability: str
    aperture: Contour
    sections: tuple[CameraSection, ...]
    spatial: SpatialProfile
    checks: tuple[CameraCheck, ...]
    evidence: tuple[str, ...]
    keepout2: str
    keepout_exception: str | None = None
    archived_configuration: str | None = None
    archived_crest: SpatialProfile | None = None
    optical_verification: str = "notRun"
    native_verification: str = "notRun"
    physical_verification: str = "notRun"
    production_ready: bool = False

    def section(self, role: str) -> CameraSection:
        for section in self.sections:
            if section.role == role:
                return section
        raise GeometryError("camera.sectionRole", f"No section {role!r}.")


@dataclass(frozen=True, slots=True)
class CameraCalculation:
    plan: CameraPlan | None
    errors: tuple[GeometryDiagnostic, ...] = ()
    warnings: tuple[GeometryDiagnostic, ...] = ()

    @property
    def ok(self) -> bool:
        return self.plan is not None and not self.errors
