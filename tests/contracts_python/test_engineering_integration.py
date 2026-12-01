"""Trusted drawing, v1 report projection and reference exception scope."""

from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"cad-engine"))

from camera_geometry import FrameInputs
from engineering_library import calculate_reference_engineering, verify_local_drawing
from geometry_core import GeometryError
from reference_library import load_reference
from case_studio_contracts import validate_contract


class EngineeringIntegration(unittest.TestCase):
    def test_trusted_archive_keeps_only_its_exact_exception(self):
        # The command and scenario run verify the real PDF. Keep schema tests
        # independent of the optional one-time drawing extraction dependencies.
        with patch("engineering_library.verify_local_drawing", return_value={}):
            award = calculate_reference_engineering()
            trial = calculate_reference_engineering(frame=FrameInputs(enabled=False))
        self.assertEqual(award.finding("keepout.dielectricThickness").status,"fail")
        wire = award.to_dict()
        check = next(row["result"] for row in wire["records"] if row["result"]["checkId"] == "keepout.dielectricThickness")
        self.assertEqual(check["policyOutcome"],"allowedExperimental")
        self.assertFalse(award.readiness["productionReady"])
        for row in wire["records"]:
            validation = validate_contract("ValidationResult",row["result"])
            self.assertTrue(validation["ok"],validation)
        self.assertIsNone(trial.archive_exception)
        self.assertEqual(trial.finding("keepout.dielectricThickness").status,"fail")
        self.assertFalse(any("exception" in row["result"] for row in trial.to_dict()["records"]))

    def test_wrong_drawing_bytes_fail_without_editing_snapshot(self):
        ref = load_reference()
        with tempfile.TemporaryDirectory() as directory:
            filename = Path(directory)/"incorrect.pdf"
            filename.write_bytes(b"Wrong revision.")
            with patch.dict(os.environ,{"CASE_STUDIO_IPHONE16_PDF":str(filename)}):
                with self.assertRaisesRegex(GeometryError,"engineering.drawingHash"):
                    verify_local_drawing(ref,ROOT)
