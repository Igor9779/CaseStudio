"""Re-evaluate the published 27 trials and adverse engineering witnesses."""

from copy import deepcopy
from collections import Counter
import argparse
import json

from witnesses_engineering import ROOT, inputs, candidate
from frame_scenarios import scenarios
from frame_fixtures import REAL_HEIGHT, audited_height
from camera_geometry import CameraInputs, FrameInputs, GrooveInputs, HeightInputs
from camera_engineering import validate_camera
from engineering_library import verify_local_drawing
from reference_library import load_reference


def summary(index, label, report):
    checks = report.checks
    groups = {
        "geometry": [r for r in checks if r.id == "engineering.geometry"],
        "flash": [r for r in checks if r.id.startswith("optics.flash") and not r.id.endswith("outer-screen")],
        "mechanical": [r for r in checks if r.id.startswith(("mechanics.", "protection.")) and r.mandatory],
        "thickness": [r for r in checks if r.id.startswith("thickness.")],
        "keepout": [r for r in checks if r.id.startswith("keepout.")],
        "manufacturing": [r for r in checks if r.category == "manufacturing"],
    }
    details = report.details
    flash = details.get("optics", {}).get("optics.flash.rear-flash", {})
    flags = report.readiness
    return {
        "index": index, "inputs": label, "status": flags["health"], "synthetic": report.synthetic,
        "counts": dict(Counter(r.status for r in checks)),
        "groups": {key: dict(Counter(r.status for r in rows)) for key,rows in groups.items()},
        "failed": flags["failedChecks"], "unresolved": flags["unresolvedChecks"],
        "native": [r.id for r in checks if r.stage == "nativeBRep"],
        "physical": [r.id for r in checks if r.stage == "physicalFit"],
        "flashLowerMm": flash.get("lowerMm"), "flashCritical": flash.get("documentedMeridian"),
        "localOpticsChangeMm": flash.get("localRadialChangeMm"),
        "assembly": details.get("mechanics", {}).get("groove"),
        "wall": details.get("mechanics", {}).get("thickness", {}).get("sampledNormalMm"),
        "sidewallMm": next((r.measured for r in checks if r.id == "geometry.sidewall"),None),
        "keepout2": next((r.status for r in checks if r.id == "keepout.dielectricThickness"),None),
        "keepout2VoidMm3": next((r.measured for r in checks if r.id == "keepout.dielectricThickness"),None),
        "diagnostics": [{"id": r.id, "method": r.method, "reason": r.reason} for r in checks
                        if r.status == "fail"],
    }


def assessments(*, previous_height_law=False):
    ref = load_reference(ROOT)
    verify_local_drawing(ref, ROOT)
    real, fake = inputs(), inputs(3)
    height = REAL_HEIGHT if previous_height_law else audited_height(real)
    for index, label, build in scenarios(height):
        synthetic = index in (6,7)
        phone = fake[0] if synthetic else real[0]
        if index == 1:
            # Scenario recomputation uses a pure test fixture, which may not
            # grant an exception. The trusted CLI tests the exact binding.
            assert build.plan.camera.archived_configuration
        yield index,label,validate_camera(phone,build,configuration=f"phase-2c3b.case-{index}",
                                         verified_drawing=not synthetic)
    tall = candidate(real, frame=FrameInputs(height=HeightInputs(datum="rearGlass",maximum=3.68)))
    yield 28,"uniform crest 3.680",validate_camera(real[0],tall,configuration="trial.uniform-high",verified_drawing=True)
    thin_gap = candidate(real, frame=FrameInputs(groove=GrooveInputs(inner_flange_thickness=.30)))
    yield 29,"inner flange 0.30",validate_camera(real[0],thin_gap,configuration="trial.inner-flange")
    fixture = candidate(fake, frame=FrameInputs(enabled=False))
    moved = deepcopy(fake[0])
    microphone = moved["microphones"][0]
    microphone["center"]["x"] = 75.
    yield 30,"synthetic microphone outside throat",validate_camera(moved,fixture,configuration="trial.synthetic-microphone")
    missing = deepcopy(fake[0])
    missing["microphones"] = []
    missing["cameraPlatforms"][0]["flashes"] = []
    yield 31,"synthetic missing optics and acoustics",validate_camera(missing,fixture,configuration="trial.synthetic-missing")
    control = candidate(real, height=height)
    yield 32,"nominal groove with recalculated crest",validate_camera(
        real[0],control,configuration="trial.recalculated-crest",verified_drawing=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--previous-height-law", action="store_true", help="Reproduce the earlier quintic default.")
    args = parser.parse_args()
    for index,label,report in assessments(previous_height_law=args.previous_height_law):
        print(json.dumps(summary(index,label,report)),flush=True)
