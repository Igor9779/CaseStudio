"""Geometry regressions for the V6.1 unified-aperture feasibility screen."""
import json
import math
import unittest

import numpy as np

from tools import analyze_camera_frame_v61 as audit


class UnifiedCameraV61(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        source = audit.ROOT/'FusionIPhone16Case'
        cls.profile = json.loads((source/'camera_profile_v51.json').read_text())
        cls.drawing = json.loads((source/'drawing_data.json').read_text())
        cls.report = audit.assess(cls.profile,cls.drawing)

    def test_lower_candidate_uses_full_v51_profile_and_one_joined_path(self):
        lower = self.report['lower_throat_study']
        self.assertEqual((self.report['v51_source_stations'],self.report['v51_source_cubics']),(316,28))
        self.assertEqual(self.report['lower_search']['trial_count'],567)
        self.assertTrue(lower['simple_sampled_offsets'])
        self.assertLess(lower['tpu_g1']['max_join_gap_mm'],1e-9)
        self.assertLess(lower['tpu_g1']['max_unit_tangent_difference'],1e-9)
        self.assertAlmostEqual(lower['unified_tpu_outline']['width_mm'],35.0696772005)
        self.assertAlmostEqual(lower['unified_tpu_outline']['length_mm'],40.9178230240)
        self.assertAlmostEqual(lower['groove_depth_mm']-lower['fit_per_side_mm'],.2)
        self.assertGreater(lower['planar_flange_to_magsafe_mm'],8.6)

    def test_g2_at_each_of_four_local_splines_matches_parent_curvature(self):
        lower,g2 = self.report['lower_throat_study'],self.report['g2_shoulders_study']
        contour = audit.unified_outline(lower['camera_cap_radius_mm_without_wall'],
                                        lower['flash_lobe_radius_mm_without_wall'],lower['concave_free_r_mm'])
        neighbours = [(a,b) for a,b in zip(contour,(*contour[1:],contour[0]))
                      if min(audit.curvature(a),audit.curvature(b))<0]
        self.assertEqual(len(g2['transition_spans']),4)
        for controls,(a,b) in zip(g2['transition_spans'],neighbours):
            first = 5*np.diff(controls,axis=0)
            second = 20*np.diff(controls,n=2,axis=0)
            for i,parent in ((0,a),(-1,b)):
                curvature = (first[i,0]*second[i,1]-first[i,1]*second[i,0])/np.linalg.norm(first[i])**3
                self.assertAlmostEqual(curvature,audit.curvature(parent),places=10)
        self.assertTrue(g2['simple_sampled_offsets'])
        self.assertEqual(g2['clear_bridge_witnesses'],101)
        self.assertGreater(g2['residual_concave_radius_at_flange_mm'],2.)
        self.assertGreater(g2['minimum_flash_margin_mm'],.099)
        self.assertGreater(g2['minimum_plateau_margin_in_tpu_depth_mm'],.09)
        self.assertGreater(g2['minimum_mic_margin_mm'],3.5)

    def test_horizontal_flash_ray_enters_the_actual_rounded_rf_footprint(self):
        crest,rf = self.report['crest'],self.report['rf_witness']
        self.assertAlmostEqual(crest['depth_mm'],3.68)
        self.assertAlmostEqual(crest['above_leather_mm'],1.73)
        self.assertAlmostEqual(rf['rounded_glass_projection_left_x_mm'],38.5633868213)
        self.assertGreater(rf['rounded_glass_projection_left_x_mm'],38.46)
        self.assertAlmostEqual(rf['lowest_proven_flash_ray_right_x_mm'],44.3008862224)
        self.assertAlmostEqual(rf['horizontal_ray_footprint_overlap_mm'],5.7374994011)
        self.assertAlmostEqual(rf['maximum_height_even_without_wall_mm'],2.5021973802)
        self.assertAlmostEqual(rf['optimistic_height_with_mm_060_radial_wall_mm'],2.3801260005)
        self.assertLess(rf['maximum_height_even_without_wall_mm'],audit.v6.LENS_DEPTH)

    def test_uniform_bevel_angles_trade_flash_margin_for_lost_concave_radius(self):
        rows = self.report['bevel_angles']
        first,bound = rows[0],rows[-2]
        self.assertEqual(first['angle_from_vertical_deg'],45.)
        self.assertAlmostEqual(first['minimum_radial_flash_margin_mm'],-6.1817059606)
        self.assertAlmostEqual(bound['angle_from_vertical_deg'],77.6656516634)
        self.assertAlmostEqual(bound['width_mm'],7.9117059606)
        self.assertGreaterEqual(bound['minimum_radial_flash_margin_mm'],-1e-10)
        self.assertLess(bound['remaining_concave_radius_mm'],0)
        self.assertLess(bound['radial_wall_under_unflared_outer_contour_mm'],0)
        self.assertAlmostEqual(bound['normal_wall_at_horizontal_060_mm'],.1281696471)
        with self.assertRaisesRegex(ValueError,'collapses'):
            audit.unified_outline(10.95,6.43,3.2,offset=bound['width_mm'])

    def test_optical_and_finish_sections_are_checked_separately_from_sweep(self):
        lower,trial = self.report['lower_throat_study'],self.report['thickness_trial']
        self.assertAlmostEqual(lower['groove_width_mm'],1.65)
        self.assertAlmostEqual(lower['glass_gap_worst_mm'],.12)
        self.assertAlmostEqual(lower['magsafe_glass_gap_before_insert_glue_mm'],.05)
        self.assertFalse(trial['former_separate_ligament_applicable'])
        self.assertGreater(trial['nominal_tpu_flash_outer_clearance_mm'],1.)
        self.assertGreater(trial['crest_rf_overlap_mm'],self.report['rf_witness']['round_envelope_overlap_mm'])
        self.assertFalse(self.report['native_fusion_executed'])

    def test_invalid_geometry_and_wrong_source_are_rejected(self):
        bowtie = np.array([[0,0],[1,1],[0,1],[1,0]])
        self.assertFalse(audit.simple_polygon(bowtie))
        with self.assertRaises(ValueError):
            audit.assess(self.profile,dict(self.drawing,source_sha256='other'))
        with self.assertRaisesRegex(ValueError,'footprint'):
            audit.rf_left(55.)


if __name__=='__main__':
    unittest.main()
