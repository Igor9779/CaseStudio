"""Integrated offline plan for a separate camera frame, or a bare camera cut."""

from collections.abc import Mapping
from dataclasses import dataclass, replace

from case_geometry import CasePlan, EngineeringConstraints
from geometry_core import GeometryDiagnostic, GeometryError

from .frame_sections import BevelInputs, FrameSweep, design_bevel
from .frame_validation import FrameThickness, ShellWitness, certify_frame, sample_shell
from .height_profile import HeightInputs, contour_path, height_bounds, make_height
from .material_openings import MaterialOpenings, material_openings
from .models import CameraCalculation, CameraCheck, CameraInputs, CameraPlan, MatingOffsets, SectionRequest
from .planner import _archived_plan, calculate_camera
from .retention_groove import GrooveInputs, design_groove


@dataclass(frozen=True, slots=True)
class FrameInputs:
    enabled: bool = True
    groove: GrooveInputs = GrooveInputs()
    height: HeightInputs | None = None
    bevel: BevelInputs = BevelInputs()
    local_lining_trim: bool = True


@dataclass(frozen=True, slots=True)
class CameraFramePlan:
    camera: CameraPlan
    openings: MaterialOpenings
    frame: FrameSweep | None
    thickness: FrameThickness | None
    shell: ShellWitness | None
    checks: tuple[CameraCheck, ...]
    body: CasePlan | None = None

    @property
    def applicability(self) -> str:
        return self.camera.applicability

    @property
    def keepout2(self) -> str:
        return self.camera.keepout2

    @property
    def keepout_exception(self) -> str | None:
        return self.camera.keepout_exception

    @property
    def production_ready(self) -> bool:
        return self.camera.production_ready

    @property
    def evidence(self) -> tuple[str, ...]:
        return self.camera.evidence


@dataclass(frozen=True, slots=True)
class FrameCalculation:
    plan: CameraFramePlan | None
    errors: tuple[GeometryDiagnostic, ...] = ()
    warnings: tuple[GeometryDiagnostic, ...] = ()
    partial_camera: CameraPlan | None = None

    @property
    def ok(self) -> bool:
        return self.plan is not None and not self.errors


def calculate_camera_frame(
    phone: Mapping,
    template: Mapping,
    configuration: Mapping,
    body: CasePlan,
    limits: EngineeringConstraints,
    camera: CameraInputs,
    offsets: MatingOffsets,
    frame: FrameInputs,
    *,
    preset: tuple[float, float, float] | None = None,
    plateau_radius: float | None = None,
) -> FrameCalculation:
    """Construct a preliminary frame from validated v1 inputs and the actual body."""
    return _calculate_frame(phone, template, configuration, body, limits, camera, offsets, frame,
                            preset, plateau_radius)


def _calculate_frame(phone, template, configuration, body, limits, camera, offsets, frame,
                     preset, plateau_radius, *, archive=None):
    warnings = ()
    plan = None
    try:
        if not isinstance(frame, FrameInputs) or type(frame.enabled) is not bool or type(frame.local_lining_trim) is not bool:
            raise GeometryError("frame.inputs", "Provide typed frame controls and Boolean enable flags.")
        tolerance = body.body.factory.outline.source.tolerance
        layers = body.materials.nominal
        # Keep the scope of the spacing checks tied to the actual finish.
        # The flange itself still participates when its lining relief is absent.
        offsets = replace(offsets,
                          leather_allowance=offsets.leather_allowance if layers.outer_finish else 0.,
                          lining_allowance=offsets.lining_allowance if layers.inner_finish else 0.)
        caution = GeometryDiagnostic(
            "frame.validationPending",
            "Spatial optics, dielectric thickness, assembly, native BRep and physical verification are pending.",
        )
        if frame.enabled:
            if not isinstance(frame.groove, GrooveInputs) or not isinstance(frame.bevel, BevelInputs):
                raise GeometryError("frame.inputs", "Provide typed groove and bevel controls.")
            if layers.inner_finish and not frame.local_lining_trim:
                raise GeometryError("frame.liningTrimUnsupported", "The lower flange requires a local opening in the lining and its adhesive.")
            groove, offsets = design_groove(body, offsets, frame.groove, tolerance)
            controls = () if archive is None else tuple(-p.z for p in archive.crest.section("crest").points)
            height_inputs = HeightInputs() if frame.height is None else frame.height
            bounds = (min(controls), max(controls)) if controls else height_bounds(phone, body, height_inputs)
            bevel = design_bevel(body, bounds, offsets.wall, frame.bevel, tolerance)
            extra = (
                SectionRequest("frameOuterRimEnvelope", -bounds[1], bevel.outside_rim_offset_mm),
                SectionRequest("frameMaximumBevel", -bounds[1], bevel.maximum_width_mm),
            )
            camera = replace(camera, additional_sections=camera.additional_sections + extra)
        if archive is None:
            result = calculate_camera(phone, template, configuration, body, limits, camera, offsets,
                                      preset=preset, plateau_radius=plateau_radius, frame_enabled=frame.enabled)
        else:
            plan = _archived_plan(phone, body, limits, archive.shape, offsets, plateau_radius,
                                  archive.crest, archive.identity, archive.exception, options=camera)
            result = CameraCalculation(plan, warnings=(
                GeometryDiagnostic("frame.archivedKeepout", "Keepout 2 failed in the pinned experimental archive."),
                GeometryDiagnostic("frame.archivedCrest", "Exact crest controls were loaded from the pinned source."),
            ))
        warnings = result.warnings + (caution,)
        if not result.ok:
            return FrameCalculation(None, result.errors, warnings)
        plan = result.plan
        openings = material_openings(plan, body, frame.enabled)
        if not frame.enabled:
            return FrameCalculation(CameraFramePlan(plan, openings, None, None, None, plan.checks, body), warnings=warnings)
        path = contour_path(plan.aperture)
        periodic = plan.strategy == "asymmetric"
        height = make_height(phone, plan.aperture, path, bounds, height_inputs, periodic=periodic,
                             archived=controls, stations=plan.spatial.stations, axial_play=groove.axial_clearance_mm)
        lens_tops = [lens["glassProtrusion"] for platform in phone.get("cameraPlatforms", ())
                     for lens in platform.get("lenses", ()) if "glassProtrusion" in lens]
        if lens_tops and height.maximum_depth < max(lens_tops) - tolerance.geometric_mm:
            warnings += (GeometryDiagnostic("frame.lensTopAboveCrest",
                         "The entire crest is below the most protruding documented lens top."),)
        sweep = FrameSweep.from_plan(plan, path, groove, height, bevel)
        radial, checks = certify_frame(sweep, body, limits, frame.groove)
        shell, normal, rays = sample_shell(sweep)
        thickness = FrameThickness(offsets.wall, *radial, normal, rays)
        return FrameCalculation(CameraFramePlan(plan, openings, sweep, thickness, shell, plan.checks + checks, body),
                                warnings=warnings)
    except GeometryError as error:
        return FrameCalculation(None, (error.diagnostic,), warnings, plan)
