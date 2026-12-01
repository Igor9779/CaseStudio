from copy import deepcopy
import math
import sys
import unittest

from witnesses_engineering import archived_plan, candidate, inputs
from camera_geometry import FrameInputs, GrooveInputs
from camera_engineering import FdmInputs, validate_camera
from camera_engineering.optics import Meridian, read_meridians, scan_surfaces
from camera_engineering.surfaces import Face
from camera_engineering.keepout import _frame_radials, _round_rect_row
from camera_engineering.report import Finding
from geometry_core import GeometryError, Point3D, Vector3D
from parity import compare


class EngineeringGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.real = inputs()
        cls.synthetic = inputs(3)
        cls.build = archived_plan(cls.real)
        cls.unframed = candidate(cls.synthetic, frame=FrameInputs(enabled=False))
        cls.report = validate_camera(cls.real[0], cls.build, verified_drawing=True)

    def test_nominal_lens_microphone_and_flash_certainty(self):
        report = self.report
        for id_ in ("rear-camera-1", "rear-camera-2"):
            self.assertEqual(report.finding(f"optics.lens.{id_}.physical").status,"pass")
            self.assertEqual(report.finding(f"optics.lens.{id_}").status,"inconclusive")
        self.assertEqual(report.finding("optics.microphone.rear-microphone").status,"pass")
        flash = report.finding("optics.flash.rear-flash")
        self.assertEqual(flash.status, "inconclusive")
        self.assertGreater(flash.measured, .05)
        self.assertIsNotNone(flash.critical)

    def test_piecewise_flash_measured_meridians_and_unresolved_azimuth(self):
        meridians, _ = read_meridians(self.real[0], "rear-flash")
        self.assertEqual(len(meridians),2)
        a,b = meridians
        self.assertAlmostEqual(a.radius(a.origin+1.85), 2.75+1.85*math.tan(math.radians(48.)))
        self.assertNotAlmostEqual(a.radius(1.9), b.radius(1.9), places=3)
        self.assertGreater(a.radius(2.5)-a.radius(2.4), a.radius(.6)-a.radius(.5))
        self.assertEqual(read_meridians(self.synthetic[0], "synthetic-flash"),((),()))

    def test_spatial_refinement_and_critical_ray(self):
        def rails(t):
            # Whole endpoints lie outside the ray envelope. The trough is inside it.
            x = 1.0+4*(t-.5)**2
            return Point3D(x,-1.,-1.),Point3D(x,1.,-1.)
        face = Face("lower-flange","camera-frame",(1.,1.),rails,(4.,4.),(0.,0.))
        axis = Meridian(0.,0.,1.2,((0.,0.),))
        lower, observed, measured, _ = scan_surfaces((face,),(0.,0.),axis.radius,0.,(axis,),budget=150)
        self.assertLessEqual(lower, observed.clearance)
        self.assertAlmostEqual(measured.clearance,-.2)
        self.assertAlmostEqual(measured.azimuth,0.)
        self.assertEqual(measured.details()["outwardDepthMm"],1.)
        self.assertAlmostEqual(measured.details()["penetrationMm"],.2)

    def test_geometry_refuses_closed_mic_and_notRun_or_missing_do_not_pass(self):
        phone = deepcopy(self.synthetic[0])
        feature = phone["microphones"][0]
        feature["center"]["x"] = 75.
        report = validate_camera(phone,self.unframed)
        self.assertEqual(report.finding("optics.microphone.synthetic-mic").status,"fail")
        flash = phone["cameraPlatforms"][0]["flashes"][0]
        flash["center"]["x"] = 75.
        report = validate_camera(phone,self.unframed)
        self.assertEqual(report.finding("optics.flash.synthetic-flash").method,"blockedOpticalAxis")
        self.assertLess(report.finding("optics.flash.synthetic-flash").measured,0.)
        flash["center"]["x"] = self.synthetic[0]["cameraPlatforms"][0]["flashes"][0]["center"]["x"]
        phone["microphones"] = []
        report = validate_camera(phone,self.unframed)
        self.assertEqual(report.finding("optics.microphone-source").status,"inconclusive")
        self.assertEqual(report.finding("optics.flash.synthetic-flash").status,"inconclusive")
        self.assertFalse(report.readiness["offlineEngineeringValidated"])
        self.assertTrue(report.synthetic)

    def test_runtime_uses_thickness_positions_and_limits(self):
        report = self.report
        thickness = report.finding("thickness.normal")
        self.assertEqual(thickness.status,"inconclusive")
        self.assertAlmostEqual(thickness.measured,.68609,places=4)
        self.assertEqual(len(thickness.critical),3)
        self.assertAlmostEqual(report.finding("thickness.radial").measured,.6880669058355,places=9)
        detail = report.details["mechanics"]["thickness"]
        self.assertGreater(detail["sampledOpposedDistanceMm"],0.)
        self.assertEqual(len(detail["opposedSampleXYZmm"]),2)
        self.assertEqual(detail["oppositeSurfaceGlobalDistance"],"inconclusive")

    def test_assembly_glass_extremes_and_rigid_insert(self):
        report = self.report
        self.assertAlmostEqual(report.finding("mechanics.glass").measured,.17)
        self.assertEqual(report.finding("mechanics.fit").status,"pass")
        self.assertEqual(report.finding("mechanics.installation.axial").status,"fail")
        self.assertEqual(report.finding("mechanics.installation").status,"inconclusive")
        self.assertAlmostEqual(report.details["mechanics"]["installation"]["minimumCoaxialOpeningGrowthMm"],.20)
        ends = report.details["mechanics"]["groove"]["extremes"]
        self.assertEqual(len(ends),2)
        for end in ends:
            a,b = end["gapsMm"]
            self.assertAlmostEqual(a+b,.05)
            self.assertAlmostEqual(min(a,b),0.)

    def test_flat_protection_uses_support_area_and_apple_threshold(self):
        report = self.report
        for id_ in ("rear-camera-1","rear-camera-2"):
            proj = report.finding(f"protection.{id_}")
            apple = report.finding(f"protection.{id_}.apple-flat")
            self.assertEqual(proj.status,"pass")
            self.assertEqual(apple.status,"fail")
            self.assertEqual(apple.threshold,.85)
            self.assertAlmostEqual(proj.measured,.20)
            self.assertGreater(report.details["protection"][f"protection.{id_}"]["supportAreaMm2"],0.)

    def test_keepout_stack_witness_and_layer_occupancy(self):
        report = self.report
        self.assertEqual(report.finding("keepout.dielectricThickness").status,"fail")
        self.assertIsNone(report.archive_exception)
        details = report.details["keepout"]["rf.keepout-2"]
        central = details["centralWitness"]
        self.assertAlmostEqual(central["xyzMm"][1],19.92)
        self.assertGreater(central["referenceStockXYZmm"][0],central["xyzMm"][0])
        for role in ("leather.removed","frame.added","dielectric.void","dielectric.replaced","inner-adhesive.removed"):
            r = details["regions"][role]
            self.assertGreater(r["volumeMm3"],0)
            self.assertIsNotNone(r["boundsXYDepthMm"])
        zone = details["footprint"]
        extent = _round_rect_row(zone,zone["center"]["y"],1.5)
        self.assertAlmostEqual(extent[0][1]-extent[0][0],zone["width"]+3)
        frame = self.build.plan.frame
        self.assertIsNone(_frame_radials(frame,3.68,0.))
        self.assertAlmostEqual(_frame_radials(frame,3.68,1.)[1],frame.groove.root_offset_mm)

    def test_fdm_different_nozzle_and_extrusion_and_orientation_validation(self):
        report = self.report
        process = report.details["manufacturing"]
        self.assertNotEqual(process["nozzleMm"],process["extrusionMm"])
        self.assertEqual(report.finding("manufacturing.overhang").status,"warning")
        self.assertEqual(report.finding("manufacturing.layers").status,"warning")
        self.assertEqual(report.finding("manufacturing.process").status,"notRun")
        with self.assertRaisesRegex(GeometryError,"manufacturing.orientation"):
            FdmInputs(build_direction=Vector3D(0.,0.,0.))

    def test_rejected_frame_keeps_its_actual_prior_error(self):
        bad = candidate(self.real,frame=FrameInputs(groove=GrooveInputs(inner_flange_thickness=.30)))
        report = validate_camera(self.real[0],bad)
        self.assertEqual(report.finding("geometry.failure-1").method,"frame.glassGap")
        self.assertEqual(report.finding("optics.not-run").status,"notRun")
        self.assertFalse(report.readiness["geometryCalculated"])

    def test_complete_status_projection_and_repeatability(self):
        row = Finding("test.missing","geometry","unsupported","sourceCoverage","unknown","Data absent.")
        wire = row.record("synthetic.case")
        self.assertEqual(wire["result"]["status"],"notRun")
        self.assertEqual(wire["evidence"]["status"],"unsupported")
        x = validate_camera(self.synthetic[0],self.unframed)
        y = validate_camera(self.synthetic[0],self.unframed)
        self.assertEqual(x,y)
        self.assertFalse(x.readiness["productionReady"])
        self.assertFalse({"adsk","numpy","jsonschema"}.intersection(sys.modules))

    def test_independent_parity_records_do_not_count_replayed_bytes(self):
        data = compare()
        self.assertEqual(len(data["independent"]),9)
        self.assertEqual(len(data["archiveReplay"]),63)
        self.assertTrue(all(row["passed"] for row in data["independent"]+data["archiveReplay"]),data)
        self.assertAlmostEqual(data["independent"][0]["actual"],.143777114406689,places=12)
