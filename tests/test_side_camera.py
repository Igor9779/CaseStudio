"""Raised lips of the V4 side openings. No Autodesk kernel executes."""
import unittest

from test_sketch_constraints import SCRIPT,builder
import test_open_cutouts as open_tests

Blocks = open_tests.Blocks


class SideOpening(unittest.TestCase):
    setUp = open_tests.OpenCutouts.setUp
    captured_checks = open_tests.OpenCutouts.captured_checks

    def test_selected_side_interval_is_empty_above_the_low_lip(self):
        b,u = builder()
        notch = b.check_cutout_layout('offline')['notches'][0]
        self.assertAlmostEqual(notch['lip_top_mm'],.25)
        self.assertAlmostEqual(notch['low_mm'],29.83)
        self.assertAlmostEqual(notch['high_mm'],68.83)
        self.assertAlmostEqual(notch['floor_mm'],-.4)
        checks = self.captured_checks(b)
        bounds,solid = checks[SCRIPT.BUTTON_GROUP_NAME+' continuous opening above lip']
        self.assertFalse(solid)
        self.assertAlmostEqual(bounds[0][2],.26)
        self.assertGreater(bounds[1][2],b.mm('caseTop'))
        # A protrusion above the cap must intersect the full-length void.
        b.body = Blocks(([72.0,39.99,.27],[73.0,40.01,.30]))
        with self.assertRaisesRegex(RuntimeError,'obstructed open cutout'):
            b.check_solid_box('thin side remnant',bounds,solid,'offline defect')

    def test_selected_side_rear_panel_is_required_below_cavity_floor(self):
        b,u = builder()
        checks = self.captured_checks(b)
        bounds,solid = checks[SCRIPT.BUTTON_GROUP_NAME+' rear panel preserved']
        self.assertTrue(solid)
        self.assertLess(bounds[1][2],b.mm('-rearAirGap'))
        b.body = Blocks()
        with self.assertRaisesRegex(RuntimeError,'missing protective material'):
            b.check_solid_box('side rear panel',bounds,solid,'offline erased panel')
        b.body = Blocks(bounds)
        result = b.check_solid_box('side rear panel',bounds,solid,'offline intact panel')
        self.assertGreater(result['actual_volume_mm3'],0)

    def test_all_openings_require_a_continuous_raised_lip(self):
        b,u=builder();checks=self.captured_checks(b)
        for notch in b.check_cutout_layout('offline')['notches']:
            name=notch['name']
            bounds,solid=checks[name+' continuous low lip']
            self.assertTrue(solid)
            self.assertGreater(bounds[0][2],notch['floor_mm'])
            self.assertLess(bounds[1][2],notch['lip_top_mm'])
            self.assertGreater(bounds[1][1 if notch['wall']!='bottom' else 0]-
                               bounds[0][1 if notch['wall']!='bottom' else 0],30)
            b.body=Blocks()
            with self.subTest(opening=name),self.assertRaisesRegex(RuntimeError,'missing protective material'):
                b.check_solid_box('missing central lip',bounds,solid,'offline defect')
            self.assertIn(name+' rear panel preserved',checks)
