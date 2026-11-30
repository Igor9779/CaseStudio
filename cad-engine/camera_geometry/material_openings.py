"""Section roles for the TPU cut and local finish-layer clearances."""

from dataclasses import dataclass

from .models import CameraPlan, CameraSection


@dataclass(frozen=True, slots=True)
class MaterialOpenings:
    tpu_inner: CameraSection
    tpu_outer: CameraSection
    leather: CameraSection | None
    outer_adhesive: CameraSection | None
    lining: CameraSection | None
    local_lining_trim: bool


def material_openings(camera: CameraPlan, body, framed: bool) -> MaterialOpenings:
    layers = body.materials.nominal
    return MaterialOpenings(
        camera.section("tpuCutInner"),
        camera.section("tpuCutOuter"),
        camera.section("leatherOpening") if layers.leather else None,
        camera.section("outerAdhesiveOpening") if layers.outer_adhesive else None,
        camera.section("linerOpening") if layers.inner_finish else None,
        bool(framed and layers.inner_finish),
    )
