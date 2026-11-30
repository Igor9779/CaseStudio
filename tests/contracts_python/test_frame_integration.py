"""Verified snapshot and finish switches at the repository boundary."""

from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad-engine"))

from camera_library import calculate_reference_frame
from camera_geometry import FrameInputs


class FrameIntegration(unittest.TestCase):
    def test_pinned_archive_and_explicit_unframed_trial(self):
        reference = calculate_reference_frame()
        self.assertTrue(reference.ok, reference.errors)
        self.assertEqual(reference.plan.keepout2, "fail")
        self.assertIsNotNone(reference.plan.keepout_exception)
        trial = calculate_reference_frame(frame=FrameInputs(enabled=False), leather_enabled=False)
        self.assertTrue(trial.ok, trial.errors)
        self.assertIsNone(trial.plan.frame)
        self.assertIsNone(trial.plan.openings.leather)
        self.assertEqual(trial.plan.keepout2, "notRun")
        self.assertIsNone(trial.plan.keepout_exception)

    def test_finish_switch_rejects_conflicting_thickness(self):
        conflict = calculate_reference_frame(leather_enabled=False, body_changes={"v64.LEATHER": .7})
        self.assertFalse(conflict.ok)
        self.assertEqual(conflict.errors[0].code, "frame.finish")
