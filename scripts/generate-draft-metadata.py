"""Capture editor permissions and a manual-opening seed from the offline engine."""
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "cad-engine"))

from camera_geometry import AsymmetricShape
from camera_library import calculate_reference_camera
from geometry_plan import describe_geometry_library
from geometry_plan.canonical import digest


def describe_editor():
    library = describe_geometry_library()
    camera = calculate_reference_camera()
    if not camera.ok:
        raise RuntimeError(camera.errors)
    bounds = camera.plan.aperture.bounds()
    asymmetric = AsymmetricShape()
    center = (bounds.minimum + bounds.size * 0.5)
    return {
        "referenceConfigurationSha256": digest(library["referenceRequest"]["configuration"]),
        "trialInputIds": library["engineeringTrialInputs"],
        "manualOpening": {"width": bounds.size.x, "height": bounds.size.y,
                          "center": asdict(center)},
        "asymmetricDefaults": {
            "shoulderRadius": asymmetric.shoulder_radius,
            "transitionLength": asymmetric.transition_length,
            "stations": asymmetric.stations,
            "flashShift": asdict(asymmetric.flash_shift),
        },
    }


if __name__ == "__main__":
    print(json.dumps(describe_editor(), indent=2, allow_nan=False))
