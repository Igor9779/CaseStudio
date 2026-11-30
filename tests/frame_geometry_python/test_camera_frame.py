from dataclasses import replace
import math
import sys
import unittest

from frame_fixtures import REAL_HEIGHT, candidate, inputs
from frame_parity import collect
from frame_scenarios import scenarios
from camera_geometry import BevelInputs, CameraInputs, FrameInputs, GrooveInputs, HeightInputs
from camera_geometry.height_profile import datum_depth
from geometry_core import GeometryError


class CameraFrame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.results = {index: (label, result) for index, label, result in scenarios()}

    def plan(self, index):
        label, result = self.results[index]
        self.assertTrue(result.ok, (label, result.errors))
        return result.plan

    def rejects(self, index, error):
        label, result = self.results[index]
        self.assertFalse(result.ok, label)
        self.assertEqual(result.errors[0].code, error)

    def test_all_engineering_scenarios(self):
        expected_errors = {11: "stack.envelope", 14: "frame.upperFlange", 23: "frame.radialWeb",
                           24: "frame.grooveWidth", 25: "camera.offsetJacobian"}
        self.assertEqual(set(self.results), set(range(1, 28)))
        for index, (label, result) in self.results.items():
            with self.subTest(index=index, label=label):
                if index in expected_errors:
                    self.rejects(index, expected_errors[index])
                else:
                    plan = self.plan(index)
                    self.assertFalse(plan.production_ready)
                    sidewall = next(check for check in plan.checks if check.id == "sidewall")
                    self.assertGreaterEqual(sidewall.margin_mm, sidewall.minimum_mm)
                    if index != 22:
                        self.assertGreater(plan.thickness.sampled_normal_mm, 0.)
                        self.assertGreater(plan.thickness.normal_rays, 50)
                        self.assertGreater(plan.shell.signed_volume_mm3, 0.)
                        self.assertEqual(plan.shell.euler_characteristic, 0)

    def test_archived_h_section_contains_both_contact_faces_and_shared_back_edge(self):
        sweep = self.plan(1).frame
        groove = sweep.groove
        self.assertEqual(sweep.roles, ("innerBottom", "bevelRoot", "innerCrest", "outerCrest", "upperFlangeContact",
                                      "grooveUpperRoot", "grooveLowerRoot", "lowerFlangeContact", "outerBottom"))
        self.assertAlmostEqual(groove.width_mm, 1.60)
        self.assertAlmostEqual(groove.depth_mm, .25)
        self.assertAlmostEqual(groove.radial_clearance_mm, .05)
        self.assertAlmostEqual(groove.axial_clearance_mm, .05)
        self.assertAlmostEqual(groove.flange_offset_mm - groove.seat_offset_mm, .20)
        self.assertAlmostEqual(groove.glass_gap_mm, .17)
        section = sweep.section_at(0, .5)
        z = tuple(point.z for point in section.vertices)
        self.assertEqual(z[0], z[-1])
        self.assertEqual(z[4], z[5])
        self.assertEqual(z[6], z[7])
        self.assertAlmostEqual(-z[4] + z[6], groove.width_mm)
        self.assertAlmostEqual(section.normal.length, 1.)
        self.assertAlmostEqual(section.tangent.dot(section.normal), 0.)

    def test_spaces_use_actual_contour_length_and_surface_parameter_correspondence(self):
        for index in (1, 6):
            with self.subTest(index=index):
                sweep = self.plan(index).frame
                last = len(sweep.camera.aperture.segments) - 1
                a, b = sweep.section_at(last, 1.), sweep.section_at(0, 0.)
                self.assertGreater(a.length_mm, 70.)
                self.assertAlmostEqual(a.length_mm, sweep.path.length_mm)
                self.assertEqual(b.length_mm, 0.)
                for pa, pb in zip(a.vertices, b.vertices, strict=True):
                    self.assertLess(pa.distance_to(pb), 1e-10)
                self.assertEqual(sweep.surface_point(0, 0, .2, 1.), sweep.surface_point(1, 0, .2, 0.))
                self.assertNotEqual(len(sweep.path.stations), 108)
        with self.assertRaisesRegex(GeometryError, "frame.station"):
            self.plan(1).frame.section_at(0, 1.1)

    def test_height_and_bevel_follow_physical_zones_and_g2_law(self):
        sweep = self.plan(4).frame
        self.assertEqual(len(sweep.height.controls), 120)
        self.assertEqual(len(sweep.height.flash_stations_mm), 1)
        lo, hi = min(sweep.height.controls), max(sweep.height.controls)
        self.assertAlmostEqual(lo, 2.187)
        self.assertAlmostEqual(hi, 3.680)
        for a, b in zip(sweep.height.bezier, sweep.height.bezier[1:] + sweep.height.bezier[:1]):
            self.assertAlmostEqual(a[3], b[0])
            self.assertAlmostEqual(a[3] - a[2], b[1] - b[0])
            self.assertAlmostEqual(a[3] - 2*a[2] + a[1], b[2] - 2*b[1] + b[0])
        self.assertAlmostEqual(self.plan(16).frame.height.maximum_depth, 3.78)
        self.assertAlmostEqual(self.plan(17).frame.height.minimum_depth, 2.23)
        variable = self.plan(18).frame
        self.assertGreater(variable.bevel.maximum_width_mm, .30)
        for span in (0, 20, 40):
            local = variable.section_at(span, .5)
            self.assertAlmostEqual(local.bevel_angle_degrees, 12.)
            self.assertGreater(local.groove_web_mm, 0.)
        self.assertEqual(self.plan(19).frame.section_at(15, .2).bevel_width_mm, 0.)
        self.assertEqual(self.plan(19).frame.groove, self.plan(1).frame.groove)
        with self.assertRaisesRegex(GeometryError, "frame.controlRings"):
            variable.periodic_control_rings()

    def test_archived_and_changed_frame_status_are_distinct(self):
        pinned, changed = self.plan(1), self.plan(2)
        self.assertEqual(pinned.keepout2, "fail")
        self.assertIsNotNone(pinned.keepout_exception)
        self.assertEqual(pinned.frame.height.source, "pinnedV64Crest")
        self.assertEqual(changed.keepout2, "notRun")
        self.assertIsNone(changed.keepout_exception)
        self.assertIsNone(changed.camera.archived_crest)
        self.assertEqual(changed.frame.height.source, "quinticFlashZones")
        self.assertEqual(changed.camera.optical_verification, "notRun")
        self.assertEqual(changed.camera.native_verification, "notRun")
        self.assertEqual(changed.camera.physical_verification, "notRun")

    def test_groove_depth_changes_both_flange_and_lining_relief(self):
        for index, depth in ((9, .35), (10, .40)):
            plan = self.plan(index)
            self.assertAlmostEqual(plan.frame.groove.depth_mm, depth)
            self.assertAlmostEqual(plan.frame.groove.flange_offset_mm, .72 + depth)
            self.assertAlmostEqual(plan.openings.lining.offset, .72 + depth + .10)
            self.assertAlmostEqual(plan.openings.tpu_outer.offset, .77)
        manual = self.plan(27).frame.groove
        self.assertEqual(manual.mode, "manual")
        self.assertAlmostEqual(manual.width_mm, 1.64)
        self.assertAlmostEqual(manual.axial_clearance_mm, .09)
        self.assertAlmostEqual(self.plan(13).frame.groove.axial_clearance_mm, .07)
        modified = self.plan(15).frame
        self.assertIn("upperFlangeShoulder", modified.roles)
        self.assertAlmostEqual(modified.groove.outer_shoulder_depth_mm - modified.groove.upper_contact_depth_mm, .205)
        self.assertAlmostEqual(self.plan(15).thickness.lower_flange_axial_mm, .20)

    def test_material_openings_and_layer_removal(self):
        initial = self.plan(1)
        thicker = self.plan(26)
        self.assertAlmostEqual(thicker.frame.groove.width_mm, 1.70)
        self.assertAlmostEqual(thicker.openings.leather.z, -2.05)
        self.assertAlmostEqual(thicker.frame.height.maximum_depth - initial.frame.height.maximum_depth, .10)
        self.assertAlmostEqual(self.plan(12).frame.groove.width_mm, 1.70)
        naked = self.plan(20)
        self.assertAlmostEqual(naked.frame.groove.width_mm, 1.05)
        self.assertIsNone(naked.openings.leather)
        self.assertIsNone(naked.openings.outer_adhesive)
        no_liner = self.plan(21)
        self.assertAlmostEqual(no_liner.frame.groove.width_mm, initial.frame.groove.width_mm)
        self.assertIsNone(no_liner.openings.lining)
        self.assertFalse(no_liner.openings.local_lining_trim)

    def test_disabled_frame_has_through_cut_and_no_frame_specific_checks(self):
        plan = self.plan(22)
        self.assertIsNone(plan.frame)
        self.assertIsNone(plan.thickness)
        self.assertIsNone(plan.shell)
        self.assertEqual(plan.openings.tpu_inner.contour, plan.camera.aperture)
        self.assertEqual(plan.openings.tpu_inner.offset, 0.)
        self.assertEqual(plan.openings.leather.offset, 0.)
        self.assertAlmostEqual(plan.openings.lining.offset, .10)
        self.assertTrue({"capture", "minimumPlanarWall", "glassGap"}.isdisjoint(check.id for check in plan.checks))
        with self.assertRaisesRegex(GeometryError, "camera.sectionRole"):
            plan.camera.section("grooveRoot")

    def test_analytic_rounded_rectangle_and_units(self):
        base, large = self.plan(6), self.plan(7)
        self.assertEqual(base.camera.strategy, "roundedRectangle")
        self.assertEqual(large.openings.tpu_inner.method, "analyticParallel")
        self.assertAlmostEqual(base.camera.aperture.segments[0].radius, 3.)
        self.assertAlmostEqual(large.camera.aperture.segments[0].radius, 5.5)
        local = base.frame.section_at(0, .7)
        self.assertAlmostEqual(local.displacement.length, 1.)
        self.assertAlmostEqual(local.bevel_angle_degrees, math.degrees(math.atan2(.16, .55)))
        real = inputs()
        self.assertAlmostEqual(datum_depth(real[0], real[3], "rearGlass"), 0.)
        self.assertAlmostEqual(datum_depth(real[0], real[3], "tpu"), 1.4)
        self.assertAlmostEqual(datum_depth(real[0], real[3], "skin"), 1.95)
        self.assertAlmostEqual(datum_depth(real[0], real[3], "lensTop"), 3.48)

    def test_conflicts_and_unsupported_controls_fail_with_diagnostics(self):
        real, synthetic = inputs(), inputs(3)
        for dataset, controls, code in (
            (real, FrameInputs(local_lining_trim=False), "frame.liningTrimUnsupported"),
            (real, FrameInputs(groove=GrooveInputs(mode="manual", width=1.8)), "frame.grooveWidth"),
            (real, FrameInputs(groove=GrooveInputs(depth=.18)), "frame.grooveDepth"),
            (real, FrameInputs(groove=GrooveInputs(inner_flange_thickness=.30)), "frame.glassGap"),
            (real, FrameInputs(bevel=BevelInputs(width=.1, angle_degrees=20)), "frame.bevelInputs"),
            (real, FrameInputs(height=HeightInputs(maximum=.15)), "frame.upperFlange"),
            (real, FrameInputs(height=replace(REAL_HEIGHT, maximum=.8,
                                             protected_lenses=("rear-camera-1",))), "frame.protectionHeight"),
            (synthetic, FrameInputs(height=HeightInputs(datum="lensTop")), "frame.lensDatum"),
        ):
            with self.subTest(code=code):
                result = candidate(dataset, frame=controls)
                self.assertEqual([item.code for item in result.errors], [code])

    def test_rounded_variable_height_is_deterministic_without_site_packages(self):
        dataset = inputs(3)
        shape = CameraInputs(corner_radius=4.)
        params = FrameInputs(height=HeightInputs(mode="variable", minimum=.30, maximum=.65))
        a = candidate(dataset, frame=params, camera=shape)
        self.assertTrue(a.ok, a.errors)
        self.assertEqual(a, candidate(dataset, frame=params, camera=shape))
        self.assertEqual(a.plan.frame.height.source, "quinticFlashZones")
        self.assertGreater(len(a.plan.frame.height.flash_stations_mm), 0)
        self.assertFalse({"adsk", "numpy", "jsonschema"}.intersection(sys.modules))

    def test_full_nominal_parity_and_archive_replay(self):
        independent, archive = collect()
        self.assertEqual(sum(row.count for row in independent), 17290)
        self.assertEqual(archive.count, 2916)
        self.assertTrue(all(row.passed for row in (*independent, archive)))
