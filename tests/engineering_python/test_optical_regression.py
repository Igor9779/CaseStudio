from copy import deepcopy
import math
import unittest

from witnesses_engineering import inputs, candidate
from frame_fixtures import audited_height
from regression_d import collect
from camera_geometry import FrameInputs
from camera_geometry.optical_profiles import read_meridians
from camera_engineering.optics import scan_surfaces
from camera_engineering.ray_trace import trace_shell_ray
from camera_engineering.surfaces import Face
from geometry_core import Point3D, Vector3D, REAR_DEPTH_TO_PHONE, Unit, convert_coordinates


class OpticalRegression(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = collect()
        cls.cases = cls.result["cases"]

    def test_nominal_dynamic_faces_match_the_archive_by_length_and_control_bound(self):
        match = self.result["surfacePairs"]["A:B"]
        self.assertEqual(match["arcStations"],256)
        self.assertLess(max(match["maxByPhysicalLength"].values()),1e-9)
        self.assertLess(max(match["pairedRailControlUpperBoundsMm"].values()),1e-10)
        self.assertEqual(self.cases["B"]["heightLaw"],"meridianLimitedCrest")
        self.assertIsNone(self.cases["B"]["archivedException"])
        self.assertIsNotNone(self.cases["A"]["archivedException"])
        self.assertEqual(self.cases["A"]["keepoutBeforeValidation"],"fail")

    def test_legacy_and_current_metrics_agree_only_in_their_own_columns(self):
        a,b = (self.cases[i] for i in ("A","B"))
        self.assertAlmostEqual(a["legacyNetMm"],.14377711440668933,places=12)
        self.assertAlmostEqual(a["legacyNetMm"],b["legacyNetMm"],places=11)
        self.assertAlmostEqual(a["engineLowerMm"],b["engineLowerMm"],places=10)
        self.assertGreater(b["engineLowerMm"],.05)
        self.assertGreater(b["meridian"]["clearanceMm"],0.)
        old = self.cases["B-before"]
        self.assertAlmostEqual(old["meridian"]["clearanceMm"],-6.935357218,places=6)
        self.assertLess(old["legacyNetMm"],-6.)

    def test_groove_only_cannot_change_the_inner_optical_surfaces(self):
        for case,depth in (("C",.35),("D",.40)):
            with self.subTest(case=case):
                row = self.cases[case]
                self.assertAlmostEqual(row["grooveWidthMm"],1.6)
                self.assertAlmostEqual(row["grooveDepthMm"],depth)
                self.assertAlmostEqual(row["liningOffsetMm"],1.07+depth-.25)
                errors = self.result["surfacePairs"][f"B:{case}"]["maxByPhysicalLength"]
                for role in ("crestDepth","innerBottom","bevelRoot","tpuCutInner","leatherOpening"):
                    self.assertLess(errors[role],1e-10)
                self.assertAlmostEqual(errors["linerOpening"],depth-.25)
                self.assertAlmostEqual(errors["outerBottom"],depth-.25)
                self.assertGreater(row["meridian"]["clearanceMm"],0.)
                self.assertIsNone(row["archivedException"])

    def test_critical_witness_roundtrips_without_mirroring_or_double_shift(self):
        item = self.cases["B-before"]["meridian"]
        point = Point3D(*item["xyzMm"])
        self.assertAlmostEqual(point.x,30.010,places=7)
        self.assertAlmostEqual(point.y,15.00000664,places=7)
        self.assertAlmostEqual(point.z,-3.705,places=9)
        self.assertAlmostEqual(item["documentedPlaneDeg"],90.)
        self.assertAlmostEqual(item["azimuthDeg"],270.,places=7)
        self.assertLess(item["planeResidualMm"],1e-8)
        depth = REAR_DEPTH_TO_PHONE.inverse().point(point)
        self.assertEqual(depth.x,point.x)
        self.assertEqual(depth.y,point.y)
        self.assertAlmostEqual(depth.z,3.705,places=9)
        self.assertEqual(REAR_DEPTH_TO_PHONE.point(depth),point)
        cm = convert_coordinates(point,Unit.MM,Unit.CM)
        self.assertLess(convert_coordinates(cm,Unit.CM,Unit.MM).distance_to(point),1e-12)
        ray = self.result["shiftedRayWitnessBefore"]
        self.assertEqual(ray["status"],"sampledIntersections")
        self.assertAlmostEqual(ray["localCrestMm"],3.68,places=10)
        self.assertAlmostEqual(ray["localBevelMm"],.16)
        for interval in ray["intervals"]:
            self.assertLess(interval["lengthMm"],self.cases["B-before"]["meridian"]["penetrationMm"])
            self.assertGreater(interval["lengthMm"],0.)
        self.assertEqual(ray["localStation"],item["span"])

    def test_finite_ray_excludes_free_space_and_unsupported_open_intervals(self):
        rows = tuple((
            Point3D(x,y,0.), Point3D(x,y,-1.), Point3D(2*x,2*y,-1.), Point3D(2*x,2*y,0.),
        ) for x,y in ((1,-1),(1,1),(-1,1),(-1,-1)))
        direction = Vector3D(1.,0.,0.)
        origin = Point3D(0.,.2,-.5)
        r = trace_shell_ray(rows,origin,direction,3.)
        self.assertEqual(r.status,"sampledIntersections")
        self.assertEqual(r.intervals,((Point3D(1.,.2,-.5),Point3D(2.,.2,-.5)),))
        self.assertEqual(trace_shell_ray(rows,origin,direction,.7).status,"sampledClear")
        self.assertEqual(trace_shell_ray(rows,origin,direction,1.5).status,"inconclusive")
        self.assertEqual(trace_shell_ray(rows,Point3D(3.,.2,-.5),direction,4.).status,"sampledClear")

    def test_source_datum_and_piecewise_inverse_use_measured_meridians(self):
        phone = inputs()[0]
        meridians,_ = read_meridians(phone,"rear-flash")
        for row in meridians:
            self.assertAlmostEqual(row.origin,-.10)
            for depth in (0.,1.75,1.95,3.705):
                self.assertAlmostEqual(row.maximum_depth(row.radius(depth)),depth,places=13)

    def test_unknown_source_returns_diagnostic_instead_of_falling_back_to_zone_law(self):
        dataset = list(inputs())
        height = audited_height(dataset)
        dataset[0] = deepcopy(dataset[0])
        dataset[0]["opticalEnvelopes"] = []
        result = candidate(tuple(dataset),frame=FrameInputs(height=height))
        self.assertFalse(result.ok)
        self.assertEqual(result.errors[0].code,"frame.opticalHeightSource")

    def test_surfaces_outside_launch_depth_do_not_create_meridian_obstructions(self):
        meridian = read_meridians(inputs()[0],"rear-flash")[0][0]
        face = Face("below-launch","camera-frame",(-2.,-1.),
                    lambda t:(Point3D(1.,t,2.),Point3D(1.,t,1.)),(1.,1.),(0.,0.))
        lower, observed, contact, _ = scan_surfaces((face,),(0.,0.),meridian.radius,meridian.origin,(meridian,))
        self.assertIsNone(lower)
        self.assertIsNone(observed)
        self.assertIsNone(contact)
