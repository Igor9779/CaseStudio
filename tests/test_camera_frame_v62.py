"""V6.2 quantitative checks against the volumetric Keepout 2 witness."""
import json
import math
import unittest

import numpy as np

from tools import analyze_camera_frame_v62 as audit


class VariableCameraFrameV62(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = audit.ROOT/'FusionIPhone16Case'
        cls.drawing = json.loads((source/'drawing_data.json').read_text())
        profile = json.loads((source/'camera_profile_v51.json').read_text())
        cls.prior = json.loads((audit.ROOT/'analysis/V6_1_unified_camera_geometry.json').read_text())
        cls.report = audit.assess(cls.drawing,profile,cls.prior)

    def test_verified_drawing_cross_section_reaches_all_studied_depths(self):
        source = self.report['keepout_section_validation']
        self.assertAlmostEqual(source['drawn_slope_dx_dz'],math.sqrt(3),places=4)
        self.assertGreater(source['shown_depth_mm'],3.68)
        with self.assertRaisesRegex(ValueError,'revision'):
            audit.verify_keepout_section(dict(self.drawing,source_sha256='different'))

    def test_v61_lower_contour_already_reaches_into_keepout_at_tpu(self):
        floor = self.report['mandatory_lower_conflicts']
        self.assertEqual(self.report['preserved_lower_study'],self.prior['lower_throat_study'])
        self.assertAlmostEqual(floor['rf_boundary_at_outer_tpu_mm'],36.0351288694)
        self.assertAlmostEqual(floor['tpu_x_at_keepout_centre_mm'],36.6117908734)
        self.assertAlmostEqual(floor['tpu_hole_overrun_into_keepout_mm'],.576662004)
        self.assertAlmostEqual(floor['required_diameter_reduction_mm'],1.0686664663)
        self.assertGreater(floor['minimum_witness_missing_axial_tpu_mm'],.30)

    def test_nominal_skin_cannot_preserve_clear_light_and_keepout_even_without_wall(self):
        floor = self.report['mandatory_lower_conflicts']
        for name,value in [('leather_plane_optical_gap_mm',-.1756645059),
                           ('leather_plane_gap_before_v51_allowance_mm',-.1199758820),
                           ('max_depth_zero_wall_mm',1.8980930172),
                           ('max_depth_with_060_wall_mm',1.7214506800)]:
            self.assertAlmostEqual(floor[name],value)
        self.assertLess(floor['max_depth_zero_wall_mm'],1.95)
        start = floor['necessary_optical_air_on_rf_ray_starts_at_depth_mm']
        slope = math.tan(math.radians(floor['slanted_witness_angle_deg']))
        self.assertAlmostEqual(floor['slanted_witness_origin_x_mm']-start*slope,
                               audit.keepout_section(start)['optical_right_x_mm'])
        self.assertAlmostEqual(floor['minimum_axial_finish_loss_on_rf_ray_mm'],.036159857)

    def test_both_requested_heights_fail_and_show_wall_tradeoff(self):
        low,tall = self.report['low_side_candidates']
        self.assertAlmostEqual(low['depth_mm'],2.15)
        self.assertAlmostEqual(tall['depth_mm'],2.25)
        self.assertAlmostEqual(low['optical_to_rf_gap_before_wall_mm'],-1.59766788)
        self.assertAlmostEqual(tall['optical_to_rf_gap_before_wall_mm'],-2.29824765)
        self.assertAlmostEqual(low['wall_at_fixed_outer_flash_axis_mm'],.45848430)
        self.assertLess(tall['wall_at_fixed_outer_flash_axis_mm'],0)
        self.assertGreater(low['optimistic_max_outer_finish_stack_mm'],.12)
        self.assertLess(tall['optimistic_max_outer_finish_stack_mm'],.05)

    def test_diagnostic_height_law_has_flat_g2_ends_and_clear_high_contacts(self):
        e = 1e-4
        self.assertEqual(audit.smoothstep(np.array([-1.,0.,1.,2.])).tolist(),[0,0,1,1])
        self.assertLess(float(audit.smoothstep(e))/e**2,.002)
        self.assertLess(float(1-audit.smoothstep(1-e))/e**2,.002)
        for name,trial in self.report['roof_trials_only'].items():
            with self.subTest(low=name):
                self.assertAlmostEqual(trial['minimum_depth_mm'],1.95+float(name))
                self.assertAlmostEqual(trial['maximum_depth_mm'],3.68)
                self.assertGreater(trial['each_g2_transition_length_mm'],7.)
                self.assertGreater(trial['lens_disks_projected_support_margin_mm'],2.6)
                self.assertLess(trial['minimum_strip_margin_to_flash_mm'],0)
                self.assertLess(trial['minimum_strip_margin_to_screened_rf_mm'],0)
                self.assertLess(trial['restrictive_crest_depth_without_changes_mm'],1.95)
                self.assertGreater(trial['restricted_station_count_below_leather'],0)

    def test_lower_case_skin_liner_and_magnet_metadata_remain_nominal(self):
        assembly = self.report['assembly']
        self.assertTrue(assembly['liner_locally_removed'])
        self.assertAlmostEqual(assembly['leather_retained_in_nominal_model_mm'],.5)
        self.assertAlmostEqual(assembly['glass_gap_at_inner_flange_mm'],.12)
        self.assertAlmostEqual(assembly['magsafe_glass_gap_before_insert_glue_mm'],.05)
        self.assertGreater(assembly['lower_mic_margin_mm'],8)
        self.assertGreater(assembly['lower_plateau_margin_mm'],.09)
        self.assertTrue(self.report['offset_profile_screen']['sampled_inner_and_outer_offsets_simple'])
        self.assertFalse(self.report['native_fusion_executed'])
        self.assertEqual(self.report['status'],'blocked_below_the_variable_crown')


if __name__=='__main__':
    unittest.main()
