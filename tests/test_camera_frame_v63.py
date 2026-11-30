"""Check the expansion limits and the physical witnesses in the V6.3 study."""
import json
import unittest

import numpy as np

from tools import analyze_camera_frame_v63 as audit


class ExpandedFlashLobeV63(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = audit.ROOT/'FusionIPhone16Case'
        drawing = json.loads((source/'drawing_data.json').read_text())
        profile = json.loads((source/'camera_profile_v51.json').read_text())
        previous = json.loads((audit.ROOT/'analysis/V6_1_unified_camera_geometry.json').read_text())
        cls.report = audit.assess(drawing, profile, previous)

    def test_c2_mapping_retains_camera_side_and_moves_farthest_point(self):
        x = audit.v51.FLASH_X
        points = np.array([[x-4, 0.], [x, 1.], [x+3, 2.], [x+6, 3.]])
        normals = np.array([[0., 1.], [0., -1.], [.6, .8], [1., 0.]])
        expanded, updated = audit.extend_lobe(points, normals, 6., 8.)
        np.testing.assert_allclose(expanded[:2], points[:2])
        np.testing.assert_allclose(expanded[:, 1], points[:, 1])
        np.testing.assert_allclose(expanded[:, 0]-points[:, 0], [0., 0., 4., 8.])
        np.testing.assert_allclose(updated[[0, 1, 3]], normals[[0, 1, 3]])
        np.testing.assert_allclose(np.linalg.norm(updated, axis=1), 1.)
        self.assertLess(updated[2, 0], normals[2, 0])

    def test_expansion_beyond_v61_retains_candidate_groove_offsets(self):
        rows = self.report['one_sided_sweep']
        self.assertEqual([r['expansion_at_flash_axis_mm'] for r in rows], [n/2 for n in range(1, 17)])
        base_x = self.report['assumptions']['reference_free_right_x_mm']
        for row in rows:
            with self.subTest(expansion=row['expansion_at_flash_axis_mm']):
                self.assertAlmostEqual(row['free_envelope']['x_mm'][1]-base_x, row['expansion_at_flash_axis_mm'])
                self.assertTrue(row['free_outline_simple_in_sample'])
                self.assertTrue(row['beveled_outline_simple_in_sample'])
                self.assertGreater(row['skin_clearance_all_azimuths_mm'], 0.)
                self.assertEqual([r['throat_wall_mm'] for r in row['radial_offsets']], [.60, .70, .80])
                for offset in row['radial_offsets']:
                    self.assertTrue(offset['offset_rings_simple_in_sample'])
                    self.assertAlmostEqual(offset['groove_step_mm'], .25)
                    self.assertAlmostEqual(offset['capture_per_side_mm'], .20)
                    self.assertGreaterEqual(offset['upper_wall_horizontal_mm'], .60)
                    self.assertGreater(offset['tpu_cut_overrun_into_rf_section_mm'], 1.)

    def test_right_axis_threshold_cannot_clear_every_azimuth(self):
        crest = self.report['optimistic_optical_bounds'][-1]
        self.assertAlmostEqual(crest['depth_mm'], 3.68)
        self.assertAlmostEqual(crest['rightward_expansion_for_documented_ray_mm'], 7.8601205338)
        self.assertAlmostEqual(crest['rightward_expansion_for_round_envelope_mm'], 7.9117059606)
        self.assertAlmostEqual(crest['outer_right_x_with_horizontal_wall_mm']['0.60'], 44.9524716492)
        trial = self.report['one_sided_trial_at_necessary_rightward_throat_shift']
        self.assertAlmostEqual(trial['expansion_at_flash_axis_mm'], 7.7117059606)
        self.assertAlmostEqual(trial['crest_clearance_at_right_flash_axis_mm'], 0.)
        largest = self.report['one_sided_sweep'][-1]
        self.assertGreater(largest['crest_clearance_at_right_flash_axis_mm'], 0.)
        self.assertLess(largest['crest_clearance_all_azimuths_mm'], -7.7)
        self.assertGreater(largest['radial_offsets'][0]['tpu_cut_overrun_into_glass_projection_mm'], 6.1)

    def test_lower_leather_witness_uses_drawn_section_and_keeps_original_optics(self):
        witness = self.report['no_wall_keepout_witness_at_nominal_skin']
        skin = witness['at_leather']
        self.assertAlmostEqual(skin['depth_mm'], 1.95)
        self.assertAlmostEqual(skin['optical_to_rf_gap_mm'], -.1756645059)
        self.assertAlmostEqual(witness['at_leather_gap_without_round_model_allowance_mm'], -.1199758820)
        self.assertAlmostEqual(witness['missing_leather_axial_on_test_ray_mm'], .0361598569)
        vertical = witness['vertical_witness']
        for depth in vertical['common_interval_depth_mm']:
            section = audit.v62.keepout_section(depth)
            self.assertLess(section['rf_left_x_mm'], vertical['test_x_mm'])
            self.assertLess(vertical['test_x_mm'], section['optical_right_x_mm'])
            self.assertLess(section['optical_right_x_mm'], vertical['control_x_mm'])

    def test_independent_horizontal_ray_and_apple_protection_limit(self):
        optics = self.report['horizontal_ray_at_nominal_crest']
        self.assertAlmostEqual(optics['documented_ray_overrun_into_glass_projection_mm'], 5.7374994011)
        self.assertAlmostEqual(optics['round_clear_envelope_first_reaches_glass_projection_depth_mm'], 2.5021973802)
        setup = self.report['assumptions']
        self.assertAlmostEqual(setup['equal_crest_depth_for_apple_flat_surface_glass_clearance_mm'], 4.33)
        self.assertGreater(setup['equal_crest_depth_for_apple_flat_surface_glass_clearance_mm'],
                           setup['flash_limit_from_drawing_mm'])
        self.assertFalse(self.report['native_fusion_executed'])
        self.assertEqual(self.report['status'], 'no_compatible_local_expansion')


if __name__=='__main__':
    unittest.main()
