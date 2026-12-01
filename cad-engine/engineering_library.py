"""Trusted reference integration and the engineering:check entry point."""

import argparse
import hashlib
import json
from pathlib import Path
import sys

from camera_engineering import EngineeringInputs, _validate
from camera_library import calculate_reference_frame
from reference_library import ROOT, load_reference
from geometry_core import GeometryError


def verify_local_drawing(ref, root):
    root = Path(root).resolve()
    if str(root) not in sys.path:
        sys.path.insert(0, str(root))
    from tools.iphone16_drawing import drawing_pdf

    drawing = json.loads((root/"FusionIPhone16Case/drawing_data.json").read_text())
    pdf = drawing_pdf(drawing["source"])
    actual = hashlib.sha256(pdf.read_bytes()).hexdigest()
    sources = [row["sha256"] for row in ref.profile["sources"] if row["kind"] == "manufacturerDrawing"]
    if actual not in sources or actual != drawing["source_sha256"] or actual != ref.audit["source_sha256"]:
        raise GeometryError("engineering.drawingHash", "Expected the exact manufacturer drawing revision pinned to the profile.")
    from tools.analyze_camera_frame_v62 import verify_keepout_section

    return {"sha256": actual, **verify_keepout_section(drawing)}


def calculate_reference_engineering(*, inputs=EngineeringInputs(), root=ROOT, **frame_changes):
    root = Path(root).resolve()
    ref = load_reference(root)
    build = calculate_reference_frame(root=root, **frame_changes)
    return evaluate_reference_engineering(ref, build, root=root, inputs=inputs)


def reference_drawing_evidence(ref, root):
    try:
        verified = verify_local_drawing(ref, root)
        drawing = verified
    except (FileNotFoundError, ImportError):
        verified = None
        drawing = {"status": "inconclusive", "reason": "engineering.drawingUnavailable"}
    return verified is not None, drawing


def evaluate_reference_engineering(ref, build, *, root=ROOT, inputs=EngineeringInputs(), configuration=None,
                                   drawing_evidence=None):
    """Apply the shared evidence policy to a previously calculated assembly."""
    verified, drawing = reference_drawing_evidence(ref, root) if drawing_evidence is None else drawing_evidence
    exception = None
    if verified and build.ok and build.plan.camera.archived_configuration and build.plan.keepout_exception:
        archived = ref.configuration["reference"]
        check = next(row for row in archived["checks"] if row["checkId"] == "keepout.dielectricThickness")
        if (build.plan.camera.archived_configuration == f"{archived['id']}@{archived['revision']}" and
                build.plan.keepout_exception == check["exception"]["id"]):
            exception = check["exception"]
    report = _validate(ref.profile, build, configuration, inputs, verified, exception)
    report.details["drawing"] = drawing
    if exception is not None:
        report.details["archivedKeepout"] = {
            key: val for key,val in ref.audit["keepout_2"].items() if key != "changes"
        } | {"regions": {
            key: {field: val for field,val in row.items() if "occupancy" not in field and "base64" not in field}
            for key,row in ref.audit["keepout_2"]["changes"].items()
        }}
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="Emit the detailed independent evaluation and ValidationResults.")
    args = parser.parse_args()
    try:
        report = calculate_reference_engineering()
    except (OSError, ValueError, ImportError) as error:
        raise SystemExit(str(error)) from error
    if args.json:
        print(json.dumps(report.to_dict(), indent=2))
    else:
        flags = report.readiness
        print(f"{report.configuration}. {len(report.checks)} engineering findings. State={flags['health']}.")
        for id_ in flags["failedChecks"]:
            row = report.finding(id_)
            print(f"{row.id} fail. {row.reason}")
        print(f"Pending mandatory checks {len(flags['unresolvedChecks'])}. Native and physical verification are tracked separately.")
    # Command success reports a completed audit, not a passing case.
    return 0


if __name__ == "__main__":
    sys.exit(main())
