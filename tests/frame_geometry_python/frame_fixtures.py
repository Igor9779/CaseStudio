"""Real and explicitly synthetic inputs for offline frame tests."""

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tests/camera_geometry_python"))

from camera_fixtures import inputs, read
from witnesses import library_inputs

from camera_geometry import CameraInputs, FrameInputs, HeightInputs, calculate_camera_frame
from camera_geometry.asymmetric import AsymmetricContour
from camera_geometry.frame import _calculate_frame
from camera_geometry.height_profile import reference_height_inputs
from case_geometry import calculate_case
from dataclasses import dataclass
from geometry_core import Point2D, Vector2D, SpatialProfile
from legacy_v64_geometry import read_v64_sweep


REAL_HEIGHT = HeightInputs(mode="variable", datum="skin", maximum=1.73, minimum=.237)


def audited_height(dataset):
    phone, _, config, body, _, _, _, _ = dataset
    dims = read(config["reference"]["engineeringAudit"]["path"])["frame_dimensions_mm"]
    return reference_height_inputs(phone, -body.materials.outside_surface_z, dims)


def candidate(dataset, *, camera=None, frame=None, offsets=None, height=REAL_HEIGHT):
    phone, template, config, body, limits, nominal, seed, radius = dataset
    controls = frame if frame is not None else FrameInputs(height=height) if seed else FrameInputs()
    return calculate_camera_frame(phone, template, config, body, limits, camera or CameraInputs(),
                                  offsets or nominal, controls, preset=seed, plateau_radius=radius)


def real_with_changes(**changes):
    phone, template, config, _, limits, nominal, seed, radius = inputs()
    _, _, _, p, _, guard = library_inputs()
    result = calculate_case(phone, template, config, p, limits, trial_changes=changes,
                            rear_protection=guard)
    if not result.ok:
        return result, None
    return result, (phone, template, config, result.plan, limits, nominal, seed, radius)


@dataclass(frozen=True, slots=True)
class Archive:
    shape: AsymmetricContour
    crest: SpatialProfile
    identity: str
    exception: str


def archived_plan(dataset):
    phone, template, config, body, limits, offsets, seed, radius = dataset
    ref = config["reference"]
    raw = read(ref["geometryProfile"]["path"])
    profile = read_v64_sweep(raw)
    tolerance = body.body.factory.outline.source.tolerance
    shape = AsymmetricContour(tuple(Point2D(*xy) for xy in raw["base"]),
                              tuple(Vector2D(*xy) for xy in raw["normals"]), tolerance)
    check = next(row for row in ref["checks"] if row["checkId"] == "keepout.dielectricThickness")
    archive = Archive(shape, profile, ref["id"] + "@" + ref["revision"], check["exception"]["id"])
    return _calculate_frame(phone, template, config, body, limits, CameraInputs(), offsets,
                            FrameInputs(height=REAL_HEIGHT), seed, radius, archive=archive)
