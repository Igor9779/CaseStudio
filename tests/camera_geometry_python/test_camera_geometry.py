import os
from pathlib import Path
import subprocess
import sys
import unittest

from camera_fixtures import calculate, inputs, read
from parity_report import collect

from camera_geometry import (
    AsymmetricShape, CameraInputs, ManualOpening, MatingOffsets, RoundedRectangle, SectionRequest,
    mathematical_strategy_support, parameter_support,
)
from camera_geometry.clearance import Boundary
from geometry_core import (
    Contour, DEFAULT_TOLERANCE, GeometryError, LineSegment, Point2D, continuity_at_join,
)


def manual(width,height,center,*,strategy="auto",radius=None):
    return CameraInputs(strategy=strategy,sizing="manual",manual=ManualOpening(width,height,center),
                        corner_radius=radius)


class CameraGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.iphone=inputs()
        cls.two=inputs(2)
        cls.three=inputs(3)
        cls.preview=calculate(cls.iphone,CameraInputs())
        assert cls.preview.ok,cls.preview.errors
        bounds=cls.preview.plan.aperture.bounds()
        cls.w,cls.h=bounds.size.coords
        cls.location=bounds.minimum.lerp(bounds.maximum,.5)

    def plan(self,data,options,offsets=None):
        result=calculate(data,options,offsets)
        self.assertTrue(result.ok,result.errors)
        return result.plan

    def rejects(self,data,options,code,offsets=None):
        result=calculate(data,options,offsets)
        self.assertFalse(result.ok)
        self.assertEqual(result.errors[0].code,code)

    def test_auto_chooses_asymmetric_with_the_published_vertical_seed(self):
        plan=self.preview.plan
        self.assertEqual(plan.strategy,"asymmetric")
        self.assertEqual(plan.applicability,"preliminaryGeometry")
        self.assertEqual(len(plan.spatial.stations),108)
        self.assertAlmostEqual(plan.aperture.bounds().size.x,35.499808790027686)
        self.assertEqual(plan.keepout2,"notRun")
        self.assertIsNone(plan.keepout_exception)
        self.assertIsNone(plan.archived_crest)
        self.assertFalse(plan.production_ready)
        self.assertEqual(plan.optical_verification,"notRun")
        pairs=zip(plan.aperture.segments,plan.aperture.segments[1:]+plan.aperture.segments[:1])
        self.assertTrue(all(continuity_at_join(a,b).g2 for a,b in pairs))

    def test_manual_asymmetric_width_increase_uses_unchanged_left_support(self):
        center=Point2D(self.location.x+.375,self.location.y)
        p=self.plan(self.iphone,manual(self.w+.75,self.h,center))
        box=p.aperture.bounds()
        self.assertAlmostEqual(box.size.x,self.w+.75,places=5)
        self.assertAlmostEqual(box.minimum.x,self.preview.plan.aperture.bounds().minimum.x,places=5)
        self.assertEqual(p.section("freeAperture").offset,0.)

    def test_manual_asymmetric_height_rebuilds_capsule_span(self):
        p=self.plan(self.iphone,manual(self.w,self.h+.55,self.location))
        self.assertAlmostEqual(p.aperture.bounds().size.y,self.h+.55,places=5)
        self.assertAlmostEqual(p.aperture.bounds().size.x,self.w,places=5)

    def test_manual_position_changes_the_aperture_without_editing_factory_data(self):
        target=Point2D(self.location.x+.08,self.location.y+.04)
        p=self.plan(self.iphone,manual(self.w,self.h,target))
        bounds=p.aperture.bounds()
        self.assertLess(bounds.minimum.lerp(bounds.maximum,.5).distance_to(target),1e-12)
        self.assertEqual(self.iphone[0]["cameraPlatforms"][0]["lenses"][0]["center"]["x"],13.62)
        self.assertTrue(any(check.id=="platform" and check.margin_mm>0 for check in p.checks))

    def test_flash_extension_resolves_new_g2_shape_and_station_count(self):
        p=self.plan(self.iphone,CameraInputs(asymmetric=AsymmetricShape(flash_extension=.65,stations=120)))
        self.assertEqual(len(p.spatial.stations),120)
        self.assertGreater(p.aperture.bounds().size.x,self.w+.20)
        self.assertTrue(all(continuity_at_join(a,b).g2 for a,b in
                            zip(p.aperture.segments,p.aperture.segments[1:]+p.aperture.segments[:1])))

    def test_asymmetric_optics_and_native_checks_stay_pending(self):
        self.assertIsNone(self.preview.plan.archived_configuration)
        self.assertEqual(self.preview.plan.native_verification,"notRun")
        self.assertEqual(self.preview.plan.physical_verification,"notRun")
        self.assertIn("camera.keepoutArchive",{item.code for item in self.preview.warnings})
        self.assertGreater(next(c.margin_mm for c in self.preview.plan.checks if c.id=="minimumPlanarWall"),.70)

    def test_independent_exact_rounded_offsets_and_reversed_direction(self):
        shape=RoundedRectangle(Point2D(22,30),20,30,4,DEFAULT_TOLERANCE)
        self.assertEqual(shape.offset(1).contour().bounds().size.coords,(22.,32.))
        self.assertEqual(shape.offset(-1).contour().bounds().size.coords,(18.,28.))
        base,outer=shape.contour(),shape.contour(1)
        for i,(a,b) in enumerate(zip(base.segments,outer.segments,strict=True)):
            for t in (0.,.35,1.):
                self.assertAlmostEqual((b.point(t)-a.point(t)).dot(base.outward_normal(i,t)),1)
        pairs=zip(base.segments,base.segments[1:]+base.segments[:1])
        self.assertTrue(all(continuity_at_join(a,b).g1 for a,b in pairs))
        with self.assertRaisesRegex(GeometryError,"camera.offsetCollapse"):
            shape.offset(-4)

    def test_rounded_square_vertical_horizontal_and_radius_edits(self):
        for data,w,h,r in ((self.two,26,26,3.),(self.two,28,36,4.),
                           (self.three,38,26,3.),(self.three,38,26,5.5)):
            with self.subTest(w=w,h=h,r=r):
                p=self.plan(data,manual(w,h,Point2D(41,28),strategy="roundedRectangle",radius=r))
                self.assertEqual(p.aperture.bounds().size.coords,(w,h))
                self.assertEqual(p.aperture.segments[0].radius,r)
                self.assertEqual(p.section("tpuCutInner").method,"analyticParallel")
                self.assertFalse(p.production_ready)

    def test_auto_for_synthetic_three_lens_platform_uses_footprints(self):
        p=self.plan(self.three,CameraInputs())
        self.assertEqual(p.strategy,"roundedRectangle")
        self.assertEqual(len([check for check in p.checks if check.id.startswith("feature.lens-")]),3)
        self.assertAlmostEqual(p.aperture.bounds().size.x, 24.3471457505)
        self.assertAlmostEqual(p.aperture.bounds().size.y, 24.3471457505)
        self.assertEqual(p,self.plan(self.three,CameraInputs()))
        with_flash=self.plan(self.three,CameraInputs(flash_clearance=5))
        self.assertGreater(with_flash.aperture.bounds().size.x,p.aperture.bounds().size.x)

    def test_spatial_sections_share_stations_and_actual_material_datums(self):
        additional=SectionRequest("engineeringSlice",-.80,.35)
        p=self.plan(self.two,CameraInputs(additional_sections=(additional,)))
        body=self.two[3]
        self.assertEqual(p.section("tpuCutInner").z,body.body.floor_z)
        self.assertEqual(p.section("tpuCutOuter").z,body.body.rear_z)
        self.assertEqual(p.section("leatherOpening").z,body.materials.outside_surface_z)
        self.assertEqual(p.section("linerOpening").z,body.materials.inside_surface_z)
        self.assertEqual(p.section("engineeringSlice").z,-.80)
        self.assertGreater(p.section("engineeringSlice").bounds.size.x,p.aperture.bounds().size.x)
        self.assertTrue(all(len(ring.points)==len(p.spatial.stations) for ring in p.spatial.sections))

    def test_undersized_oversized_and_displaced_reject_geometry(self):
        self.rejects(self.three,manual(14,12,Point2D(41,28)),"camera.feature.lens-0")
        self.rejects(self.three,manual(95,35,Point2D(41,28)),"camera.sidewall")
        self.rejects(self.three,manual(28,28,Point2D(48,28)),"camera.feature.lens-0")
        self.rejects(self.iphone,CameraInputs(strategy="roundedRectangle"),"camera.sidewall")

    def test_camera_and_enabled_magsafe_must_keep_minimum_web(self):
        self.rejects(inputs(2, magnets=True), CameraInputs(), "camera.magsafe.ring")

    def test_invalid_modes_planned_strategies_and_unsafe_offset_reject(self):
        with self.assertRaisesRegex(GeometryError,"camera.sizing"):
            CameraInputs(manual=ManualOpening(30,30,Point2D(41,28)))
        self.rejects(self.three,CameraInputs(strategy="capsule"),"camera.strategyPlanned")
        self.rejects(self.three,CameraInputs(strategy="customContour"),"camera.strategyPlanned")
        self.rejects(self.three,CameraInputs(strategy="asymmetric"),"camera.asymmetricLayout")
        self.rejects(self.three,manual(26,26,Point2D(41,28),strategy="roundedRectangle",radius=14),
                     "camera.cornerRadius")
        self.rejects(self.iphone,CameraInputs(additional_sections=(SectionRequest("bad",-.9,7.),)),
                     "camera.offsetJacobian")
        self.rejects(self.two,CameraInputs(), "camera.wallThickness", MatingOffsets(.5,.05,.20))

    def test_wrong_body_and_conflicting_dimensions_are_rejected(self):
        ref=list(self.two)
        ref[3]=self.iphone[3]
        self.rejects(tuple(ref),CameraInputs(),"camera.body")
        self.rejects(self.iphone,CameraInputs(sizing="manual",manual=ManualOpening(self.w,self.h,self.location),
                     asymmetric=AsymmetricShape(flash_extension=.5)),"camera.sizing")
        self.rejects(self.iphone,CameraInputs(asymmetric=AsymmetricShape(transition_length=50.)),
                     "camera.transitionLength")

    def test_topology_gate_rejects_crossed_flat_loop(self):
        points=tuple(Point2D(*pair) for pair in ((0,0),(4,4),(0,3),(3,0)))
        crossed=Contour(tuple(LineSegment(a,b) for a,b in zip(points,points[1:]+points[:1])))
        with self.assertRaisesRegex(GeometryError,"camera.topology"):
            Boundary.from_contour(crossed)

    def test_existing_parameters_and_reference_strategy_records_remain_pinned(self):
        root="packages/config-schema/src/data/"
        statuses=parameter_support(read(root+"camera-parameter-catalog.json"))
        self.assertEqual(len(statuses),30)
        self.assertEqual(sum(row.mathematics=="supported" for row in statuses),21)
        self.assertEqual(sum(row.mathematics=="supportedWithLimits" for row in statuses),8)
        self.assertTrue(all(row.edit_policy=="readOnly" and "nativeBRep" in row.pending for row in statuses))
        self.assertEqual([row.id for row in statuses if row.mathematics=="planned"], ["camera-system.frameMaterial"])
        strategies=dict(mathematical_strategy_support(read(root+"camera-strategies.json")))
        self.assertEqual(strategies["roundedRectangle"],"supported")
        self.assertEqual(strategies["customContour"],"planned")

    def test_mathematical_parity_from_independent_xy_rebuild(self):
        data=collect()
        self.assertEqual(sum(row.count for row in data),8441)
        for item in data:
            self.assertTrue(item.passed,item)

    def test_import_and_generation_without_site_packages(self):
        command=(
            "import sys; from camera_fixtures import calculate,inputs; "
            "from camera_geometry import CameraInputs; "
            "assert calculate(inputs(3),CameraInputs()).ok; "
            "assert not {'adsk','numpy','jsonschema'}.intersection(sys.modules)"
        )
        outcome=subprocess.run([sys.executable,"-S","-c",command],
                               env={**os.environ,"PYTHONPATH":str(Path(__file__).resolve().parent)},
                               capture_output=True,text=True)
        self.assertEqual(outcome.returncode,0,outcome.stderr)
