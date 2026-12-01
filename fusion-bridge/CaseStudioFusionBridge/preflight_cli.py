"""Trusted headless entry point. Supports both local files and stdin."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(ROOT / "cad-engine"))


def main():
    parser = argparse.ArgumentParser(description="Verify a Case Studio Build Package without CAD.")
    parser.add_argument("package", help="Path to the Build Package, or '-' for stdin")
    parser.add_argument("--output", type=Path, help="Write the report to a new JSON file")
    args = parser.parse_args()
    try:
        from bridge.protocol import MAX_PACKAGE, MAX_REPORT, PreflightError, preflight
    except ImportError:
        print(json.dumps({"error": {"code": "bridge.dependencies", "detail": "Install the project's contract requirements in .venv."}}), file=sys.stderr)
        return 3
    try:
        if args.package == "-":
            data = sys.stdin.buffer.read(MAX_PACKAGE + 1)
        else:
            path = Path(args.package)
            if not path.is_file():
                raise OSError("Expected a regular build package file.")
            with path.open("rb") as source:
                data = source.read(MAX_PACKAGE + 1)
        report = preflight(data)
        encoded = (json.dumps(report, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
        if len(encoded) > MAX_REPORT:
            raise PreflightError("bridge.reportSize", "The report exceeds the 64 KiB transport limit.")
        if args.output:
            with args.output.open("xb") as destination:
                destination.write(encoded)
        else:
            sys.stdout.buffer.write(encoded)
        return 0
    except PreflightError as error:
        print(json.dumps({"error": {"code": error.code, "detail": str(error)}}), file=sys.stderr)
        return 2
    except OSError:
        print(json.dumps({"error": {"code": "bridge.file", "detail": "Cannot read the package or create a new report file."}}), file=sys.stderr)
        return 3


if __name__ == "__main__":
    sys.exit(main())
