"""V6 assembly feasibility, linked to the full V5.1 aperture profile."""
from dataclasses import replace
import json
import unittest

import numpy as np

from tools import analyze_camera_frame_v6 as v6


class CameraFrameV6(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        bundle = v6.ROOT/'FusionIPhone16Case'
        cls.profile = json.loads((bundle/'camera_profile_v51.json').read_text())
        cls.drawing = json.loads((bundle/'drawing_data.json').read_text())
        cls.report = v6.assess(cls.profile,cls.drawing)

    def test_full_nonlinear_v51_seat_has_constant_fit_and_wall(self):
        p = v6.Frame()
        depth,radius,plateau = v6.sample_tpu_meridian(self.profile)
        self.assertGreater(len(depth),1001)
        self.assertGreater(max(abs(radius-np.interp(depth,depth[[0,-1]],radius[[0,-1]]))),.10)
        seat = self.report['seat']
        self.assertEqual(seat['source_station_count'],316)
        self.assertEqual(seat['cubic_span_count'],28)
        for basis,outer,free in ((radius[0],seat['outer_inside'],seat['free_inside']),
                                 (radius[-1],seat['outer_outside'],seat['free_outside'])):
            self.assertAlmostEqual(basis-outer['radius_mm'],p.frameRadialFitAllowance)
            self.assertAlmostEqual(outer['radius_mm']-free['radius_mm'],p.frameRadialWallThickness)
        self.assertAlmostEqual(seat['minimum_camera_clearance_mm'],.099664285,places=7)
        self.assertAlmostEqual(seat['minimum_mic_clearance_mm'],2.761020989)
        self.assertGreater(min(radius-plateau),.4996)

    def test_axial_stack_a_hits_glass_and_relieved_stack_b_clears(self):
        a,b = self.report['stack_A'],self.report['stack_B']
        self.assertAlmostEqual(self.report['finish']['stack_all_layers_mm'],1.85)
        self.assertAlmostEqual(a['groove_width_mm'],1.95)
        self.assertAlmostEqual(a['glass_gap_before_axial_play_mm'],-.08)
        self.assertAlmostEqual(a['glass_gap_worst_mm'],-.18)
        self.assertAlmostEqual(b['groove_width_mm'],1.65)
        self.assertAlmostEqual(b['glass_gap_worst_mm'],.12)
        self.assertAlmostEqual(b['reserve_surplus_mm'],.02)
        self.assertAlmostEqual(self.report['finish']['magsafe_to_glass_with_lining_mm'],.05)
        thicker = v6.assess(self.profile,self.drawing,replace(v6.Frame(),magSafeAdhesiveThickness=.06))
        self.assertLess(thicker['finish']['magsafe_to_glass_with_lining_mm'],0)
        self.assertTrue(any('MagSafe' in s for s in thicker['mandatory_geometry_blockers']))

    def test_inner_flange_needs_a_real_flare_and_clearance_to_housing_and_magnets(self):
        rim,seat = self.report['inner_flange_B'],self.report['seat']
        self.assertAlmostEqual(rim['radius_mm'],11.858233858)
        self.assertGreater(rim['max_free_opening']['radius_mm'],seat['free_inside']['radius_mm'])
        self.assertGreater(rim['required_lining_relief_nominal']['radius_mm'],rim['radius_mm'])
        self.assertGreater(rim['remaining_space_to_sidewall_mm'],1.8)
        self.assertGreater(rim['to_magsafe_xy_mm'],8.5)
        self.assertGreater(rim['radial_deflection_for_insertion_from_skin_mm'],1.27)
        self.assertAlmostEqual(rim['radial_deflection_for_insertion_from_phone_side_mm'],.20)

    def test_nominal_outer_leather_cannot_be_captured_even_at_earliest_contact(self):
        rim = self.report['outer_flange']
        self.assertAlmostEqual(rim['contact_face_depth_mm'],1.95)
        self.assertAlmostEqual(rim['bare_tpu_edge_to_horizontal_rays_mm'],.021314452)
        self.assertLess(rim['bare_tpu_edge_to_reserved_cone_mm'],0)
        self.assertAlmostEqual(rim['flange_to_horizontal_rays_mm'],-.1786855475)
        self.assertAlmostEqual(rim['flange_to_reserved_cone_mm'],-.2302709743)
        self.assertAlmostEqual(rim['outer_stack_to_remove_at_contact_mm'],.1553197334)
        self.assertAlmostEqual(rim['outer_stack_to_remove_constant_flange_mm'],.4553197334)
        self.assertAlmostEqual(rim['minimum_finished_flash_diameter_mm'],11.67849997)
        self.assertEqual(self.report['status'],'blocked_nominal_finish')
        self.assertFalse(self.report['native_fusion_executed'])

    def test_optical_relief_threshold_and_clamping_have_expected_directions(self):
        nominal = self.report['outer_flange']
        d = 1.4+nominal['maximum_outer_stack_at_contact_mm']
        self.assertAlmostEqual(v6.maximum_flash_depth(v6.flash_at(d)['round_envelope_radius_mm']),d)
        thinned = v6.assess(self.profile,self.drawing,replace(v6.Frame(),leatherThickness=.30))
        slim = thinned['outer_flange']
        self.assertGreater(slim['flange_to_reserved_cone_mm'],0)
        self.assertLess(thinned['crest']['minimal_closed_wall_to_documented_horizontal_rays_mm'],0)

    def test_full_height_flash_obstruction_already_exists_in_documented_section(self):
        crest = self.report['crest']
        self.assertAlmostEqual(crest['target_depth_mm'],3.98)
        self.assertAlmostEqual(crest['height_over_tpu_mm'],2.58)
        self.assertAlmostEqual(crest['height_over_leather_mm'],2.03)
        self.assertLess(crest['minimal_closed_wall_to_documented_horizontal_rays_mm'],-7.4)
        self.assertLess(max(crest['camera_l_l_model_radii_mm']),v6.LENS_RADIUS)
        contacts = crest['partial_crest_test']
        self.assertEqual(len(contacts['points_mm']),6)
        self.assertGreater(contacts['minimum_flash_clearance_at_points_mm'],1.63)
        self.assertAlmostEqual(contacts['lens_projection_margin_inside_contact_polygon_mm'],.30)

    def test_preserve_both_positive_flange_captures_and_allowances(self):
        p = v6.Frame()
        with self.assertRaisesRegex(ValueError,'Both flanges'):
            replace(p,frameOuterRetentionOverlap=0.)
        with self.assertRaisesRegex(ValueError,'must be positive'):
            replace(p,frameRadialFitAllowance=0.)
        with self.assertRaisesRegex(ValueError,'edge radius'):
            replace(p,frameEdgeRadius=.15)


if __name__=='__main__':
    unittest.main()
