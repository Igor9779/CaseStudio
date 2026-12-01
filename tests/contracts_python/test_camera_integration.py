"""Pinned archives and engineering variants use distinct Keepout policies."""

from pathlib import Path
import sys
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"cad-engine"))

from camera_geometry import CameraInputs
from camera_library import calculate_reference_camera, calculate_reference_frame, camera_support
from legacy_v64_geometry import read_v64_sweep
from reference_library import load_reference


class CameraIntegration(unittest.TestCase):
    def test_reference_frame_regenerates_nominal_crest_without_archive_access(self):
        ref = load_reference()
        with patch("camera_library._archive", side_effect=AssertionError("Dynamic mode must rebuild the frame.")):
            result = calculate_reference_frame(options=CameraInputs())
        self.assertTrue(result.ok,result.errors)
        plan = result.plan
        self.assertEqual(plan.frame.height.source,"meridianLimitedCrest")
        self.assertIsNone(plan.keepout_exception)
        self.assertIsNone(plan.camera.archived_crest)
        self.assertLess(max(abs(x-y) for x,y in zip(plan.frame.height.controls,ref.geometry["crest"],strict=True)),1e-10)

    def test_archive_only_preserves_the_exact_crest_and_exception(self):
        ref=load_reference()
        calculation=calculate_reference_camera()
        self.assertTrue(calculation.ok,calculation.errors)
        plan=calculation.plan
        self.assertEqual(plan.strategy,"asymmetric")
        self.assertEqual(plan.keepout2,"fail")
        self.assertEqual(plan.archived_configuration,"iphone16-v64-experimental@1.0.0")
        self.assertEqual(plan.archived_crest,read_v64_sweep(ref.geometry))
        self.assertIsNotNone(plan.keepout_exception)
        self.assertFalse(plan.production_ready)
        adjusted=calculate_reference_camera(body_changes={"v64.LEATHER":.52})
        self.assertTrue(adjusted.ok,adjusted.errors)
        self.assertEqual(adjusted.plan.keepout2,"notRun")
        self.assertIsNone(adjusted.plan.keepout_exception)
        self.assertIsNone(adjusted.plan.archived_crest)
        self.assertAlmostEqual(adjusted.plan.section("leatherOpening").z,-1.97)

    def test_status_view_uses_verified_definition_files(self):
        strategies,parameters=camera_support()
        self.assertIn(("roundedRectangle","supported"),strategies)
        self.assertEqual(len(parameters),30)
        self.assertTrue(all(entry.edit_policy=="readOnly" for entry in parameters))
