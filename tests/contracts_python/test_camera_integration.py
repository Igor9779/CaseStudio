"""Pinned archives and engineering variants use distinct Keepout policies."""

from pathlib import Path
import sys
import unittest

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"cad-engine"))

from camera_library import calculate_reference_camera, camera_support
from legacy_v64_geometry import read_v64_sweep
from reference_library import load_reference


class CameraIntegration(unittest.TestCase):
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
