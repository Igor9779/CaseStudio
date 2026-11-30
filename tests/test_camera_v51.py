"""Physical drawing witnesses and conditional V5.1 optimisation. No Fusion API."""
import json
import unittest

import numpy as np

from tools import analyze_camera_v51 as audit


class CameraV51(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drawing = json.loads((audit.ROOT/'FusionIPhone16Case/drawing_data.json').read_text())
        cls.report = audit.analyze(cls.drawing)
        cls.trials = cls.report['camera_taper_candidates']

    def test_trace_requires_the_audited_drawing_revision(self):
        with self.assertRaisesRegex(ValueError,'revision'):
            audit.load_traces(dict(self.drawing,source_sha256='different'))

    def test_depth_sections_clear_only_a_smaller_part_of_the_plateau(self):
        stations = {row['depth_mm']:row for row in self.report['reference_slices']}
        inside,outside = stations[.4],stations[1.4]
        self.assertAlmostEqual(inside['x_range_nn_mm'][1],24.40921617)
        self.assertAlmostEqual(outside['x_range_nn_mm'][1],23.63902503)
        self.assertAlmostEqual(inside['y_range_ll_mm'][0],3.0149,places=4)
        self.assertAlmostEqual(inside['y_range_ll_mm'][1],41.9566,places=4)
        self.assertAlmostEqual(inside['capsule_radius_observed_lower_bound_mm'],10.78921617)
        self.assertLess(outside['capsule_radius_conditional_model_mm'],inside['capsule_radius_conditional_model_mm'])
        for row in stations.values():
            self.assertGreaterEqual(row['capsule_radius_conditional_model_mm'],
                                    row['capsule_radius_observed_lower_bound_mm'])

    def test_round_flash_cone_contained_at_every_height(self):
        depth = np.linspace(.4,1.4,1001)
        h,v,optical = audit.flash_radii(depth)
        start,end = self.report['conical_diameters_at_allowance_point_10_mm']
        radius = np.linspace(start/2,end/2,len(depth))
        np.testing.assert_allclose(radius-np.maximum.reduce([h,v,np.full_like(h,3.14)]),.10)
        self.assertAlmostEqual(start,7.1825609685)
        self.assertAlmostEqual(end,10.1476829055)
        # The two outer branches nearly coincide after their separate transitions.
        h,v,optical = audit.flash_radii([1.75,2.1])
        self.assertAlmostEqual(v[1]-h[1],.0015854268)
        self.assertEqual(optical[1],v[1])

    def test_straight_bores_have_no_margin_for_a_frame(self):
        self.assertEqual(self.report['geometric_screen_counts']['straight_cylindrical'],0)
        self.assertEqual(self.report['geometric_screen_counts']['straight_conical'],0)
        self.assertAlmostEqual(self.report['straight_total_allowance_budget_mm'],.026942373726)
        self.assertAlmostEqual(self.report['straight_optical_cylinder_minimum_diameter_mm'],9.9476829055)
        for candidate in self.report['straight_candidates'][:4]:
            self.assertGreaterEqual(candidate['xy_web_mm'],.60)
            self.assertLess(candidate['optical_margin_mm'],0)
        bare = self.report['straight_candidates'][4]
        self.assertTrue(bare['meets_necessary_limits'])
        self.assertLess(bare['block_room_against_witness_mm'],.011)

    def test_parallel_tapered_edges_get_length_normal_to_the_walls(self):
        d = np.array([.4,.9,1.4])
        camera = np.array([11.0,10.5,10.0])
        flash = audit.AXIS_DISTANCE-camera-.60
        result = audit.web_between(d,camera,flash)
        self.assertAlmostEqual(result['minimum_xy_mm'],.60)
        self.assertAlmostEqual(result['minimum_3d_mm'],.60/np.sqrt(2))

    def test_full_depth_check_rejects_an_xy_pass(self):
        for name in ('linear_standard','profiled_standard'):
            trial = self.trials[name]
            with self.subTest(profile=name):
                self.assertGreater(trial['minimum_xy_mm'],.60)
                self.assertLess(trial['minimum_3d_mm'],.60)
                self.assertLess(trial['camera_depth_at_minimum_mm'],trial['flash_depth_at_minimum_mm'])
        self.assertAlmostEqual(self.trials['profiled_standard']['minimum_3d_mm'],.56814,places=5)

    def test_near_pass_is_sensitive_to_plateau_surface_error(self):
        trial = self.trials['profiled_tight']
        self.assertAlmostEqual(trial['minimum_3d_mm'],.61106,places=5)
        self.assertLess(trial['web_after_extra_radius_0.05_mm'],.60)
        small = self.trials['profiled_small_nozzle']
        self.assertAlmostEqual(small['minimum_3d_mm'],.69690,places=5)
        self.assertAlmostEqual(small['radial_fit_mm'],.05)
        self.assertAlmostEqual(small['flash_optical_margin_mm'],.05)

    def test_frame_lip_axial_headroom_flange_relief_and_retained_material(self):
        prior = self.trials['profiled_v5_frame_values']
        self.assertLess(prior['flange_axial_available_mm'],prior['inner_flange_target_mm'])
        std = self.trials['profiled_tight']
        self.assertAlmostEqual(std['panel_thickness_z_mm'],1.0)
        self.assertAlmostEqual(std['flange_axial_available_mm']-std['inner_flange_target_mm'],.02)
        self.assertAlmostEqual(std['block_to_frame_mm'],.10)
        self.assertAlmostEqual(std['block_to_tpu_mm'],.55)
        self.assertGreater(std['microphone_to_frame_mm'],2.75)
        self.assertGreater(std['outer_flange_to_camera_glass_along_z_mm'],1.75)
        self.assertGreater(std['flange_to_sidewall_mm'],1.75)
        self.assertGreater(std['flange_to_magsafe_mm'],8.50)
        relieved = self.trials['profiled_tight_relieved']
        self.assertAlmostEqual(relieved['flange_to_flash_mm']-std['flange_to_flash_mm'],.05)
        self.assertAlmostEqual(relieved['flash_side_capture_mm'],.15)
        self.assertAlmostEqual(relieved['minimum_3d_mm'],std['minimum_3d_mm'])
        passes = self.report['conditional_frame_search']['conditional_passes_by_flange_shape']
        self.assertGreater(passes['symmetric'],0)
        self.assertGreater(passes['flash_side_relieved'],0)

    def test_v51_report_does_not_claim_native_or_qualified_geometry(self):
        self.assertFalse(self.report['native_fusion_executed'])
        self.assertEqual(self.report['status'],'straight_camera_aperture_blocked_tapered_candidates_not_qualified')


if __name__=='__main__':
    unittest.main()
