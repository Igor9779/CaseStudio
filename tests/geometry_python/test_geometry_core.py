from dataclasses import FrozenInstanceError
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest

ENGINE = Path(__file__).resolve().parents[2] / "cad-engine"
sys.path.insert(0, str(ENGINE))

from geometry_core import (
    BoundingBox2D, BoundingBox3D, CircularArc, CircumferentialLaw, Contour, CoordinateTransform,
    CubicBezier, EngineeringTolerances, GeometryError, IntersectionKind, LineSegment, Orientation,
    PeriodicCubicSpline, Point2D, Point3D, REAR_DEPTH_TO_PHONE, SpatialProfile, SpatialSection,
    SpatialStation, TolerancePolicy, Unit, Vector2D, Vector3D, continuity_at_join, convert,
    convert_coordinates, intersect_segments, normal_offset_section, offset_contour, offset_point,
)


def polygon(*coords):
    points = tuple(Point2D(*pair) for pair in coords)
    return Contour(tuple(LineSegment(a, b) for a, b in zip(points, points[1:] + points[:1])))


def line(x, y, u, v):
    return LineSegment(Point2D(x, y), Point2D(u, v))


def quadratic_bezier():
    """Representation of x=t, y=t² in the cubic Bernstein basis."""
    return CubicBezier(Point2D(0, 0), Point2D(1/3, 0), Point2D(2/3, 1/3), Point2D(1, 1))


class CoreTest(unittest.TestCase):
    def assert_code(self, code, operation, *args, **kwargs):
        with self.assertRaises(GeometryError) as raised:
            operation(*args, **kwargs)
        self.assertEqual(raised.exception.diagnostic.code, code)
        return raised.exception.diagnostic

    def assert_point(self, left, right, delta=1e-12):
        self.assertLessEqual(left.distance_to(right), delta)


class UnitsAndFrames(CoreTest):
    def test_converts_only_between_compatible_units(self):
        self.assertEqual(convert(2.25, Unit.CM, Unit.MM), 22.5)
        self.assertEqual(convert(22.5, Unit.MM, Unit.CM), 2.25)
        self.assertEqual(convert(180, Unit.DEG, Unit.RAD), math.pi)
        self.assertEqual(convert(math.tau, Unit.RAD, Unit.DEG), 360)
        self.assert_code("unit.dimension", convert, 1, Unit.CM, Unit.DEG)
        self.assert_code("unit.invalid", convert, 1, "cm", Unit.MM)

    def test_rejects_nonfinite_numbers_at_input_and_output(self):
        for invalid in (math.nan, math.inf, -math.inf, 10 ** 400):
            self.assert_code("number.nonFinite", Point2D, invalid, 0)
        self.assert_code("number.nonFinite", convert, 1e308, Unit.CM, Unit.MM)
        self.assert_code("number.invalid", Point2D, True, 1)
        self.assert_code("number.nonFinite", Vector2D(1e308, 1e308).dot, Vector2D(1e308, -1e308))

    def test_coordinate_boundary_has_explicit_axis_and_units(self):
        canonical = REAR_DEPTH_TO_PHONE.point(Point3D(13.62, 31.34, 3.48))
        self.assertEqual(canonical, Point3D(13.62, 31.34, -3.48))
        cm = convert_coordinates(canonical, Unit.MM, Unit.CM)
        self.assert_point(cm, Point3D(1.362, 3.134, -.348), 3e-16)
        self.assertEqual(convert_coordinates(Point2D(2, 3), Unit.CM, Unit.MM), Point2D(20, 30))
        self.assert_code("unit.dimension", convert_coordinates, canonical, Unit.RAD, Unit.RAD)

    def test_rotation_and_translation_compose_and_invert(self):
        rotation = CoordinateTransform.rotation(Vector3D(0, 0, 4), 90, Unit.DEG)
        translate = CoordinateTransform(translation=Vector3D(10, -2, 8))
        result = rotation.then(translate)
        original = Point3D(3, 0, 1)
        self.assert_point(result.point(original), Point3D(10, 1, 9))
        self.assert_point(result.inverse().point(result.point(original)), original)
        self.assertLess((result.vector(Vector3D(1, 0, 0)) - Vector3D(0, 1, 0)).length, 1e-12)
        self.assert_code("transform.basis", CoordinateTransform, x_axis=Vector3D(2, 0, 0))

    def test_engineering_tolerances_are_separate(self):
        numeric = TolerancePolicy(geometric_mm=2e-7, intersection_mm=1e-4)
        self.assertEqual(numeric.geometric_mm, 2e-7)
        self.assertEqual(numeric.intersection_mm, 1e-4)
        self.assertEqual(EngineeringTolerances(.05, .01).manufacturing_clearance_mm, .05)
        self.assertIsNone(EngineeringTolerances().native_brep_tolerance_mm)
        self.assert_code("tolerance.invalid", TolerancePolicy, approximation_mm=0)
        self.assert_code("tolerance.invalid", EngineeringTolerances, native_brep_tolerance_mm=0)


class PointsVectorsAndBounds(CoreTest):
    def test_points_vectors_and_angles(self):
        point, other = Point2D(3, 2), Point2D(6, 6)
        direction = other - point
        self.assertEqual(direction, Vector2D(3, 4))
        self.assertEqual(other - direction, point)
        self.assertEqual(point + direction, other)
        self.assertEqual(point.distance_to(other), 5)
        self.assertEqual(direction.normalized(), Vector2D(.6, .8))
        self.assertEqual(direction.dot(direction.left_normal()), 0)
        self.assertAlmostEqual(direction.angle_to(direction.left_normal()), math.pi / 2)
        self.assertEqual(point.lerp(other, .5), Point2D(4.5, 4))
        with self.assertRaises(FrozenInstanceError):
            point.x = 0

    def test_3d_cross_product_and_degenerate_directions(self):
        a, b = Vector3D(2, 0, 0), Vector3D(0, 3, 0)
        self.assertEqual(a.cross(b), Vector3D(0, 0, 6))
        self.assertAlmostEqual(a.angle_to(b), math.pi / 2)
        self.assert_code("geometry.zeroVector", Vector3D(0, 0, 0).normalized)
        self.assert_code("geometry.dimension", a.dot, Vector2D(0, 1))
        self.assert_code("geometry.dimension", Point2D(0, 0).distance_to, Point3D(0, 0, 0))

    def test_bounds_preserve_dimension_and_extrema(self):
        box = BoundingBox3D.from_points([Point3D(-1, 5, 2), Point3D(2, -3, 0), Point3D(.1, 0, 1)])
        self.assertEqual(box.minimum, Point3D(-1, -3, 0))
        self.assertEqual(box.size, Vector3D(3, 8, 2))
        self.assertTrue(box.contains(Point3D(-1, -3, 0)))
        self.assertFalse(box.contains(Point3D(-1, -3, 3)))
        self.assert_code("bounds.empty", BoundingBox2D.from_points, [])
        self.assert_code("bounds.order", BoundingBox2D, Point2D(4, 0), Point2D(2, 2))

    def test_translated_and_sign_crossing_interpolation(self):
        a, b = Point2D(1e12, 1e12), Point2D(1e12 + 1, 1e12 + 4)
        self.assertEqual(a.lerp(b, .25), Point2D(1e12 + .25, 1e12 + 1))
        self.assertEqual(Point2D(-1e308, 0).lerp(Point2D(1e308, 0), .5), Point2D(0, 0))


class Curves(CoreTest):
    def test_line_projection_clamps_and_supports_3d(self):
        segment = LineSegment(Point3D(0, 0, 0), Point3D(0, 0, 4))
        self.assertEqual(segment.nearest_point(Point3D(3, 2, 9)), segment.end)
        self.assertEqual(segment.nearest_point(Point3D(3, 2, 2)), Point3D(0, 0, 2))
        self.assertEqual(segment.second_derivative(.1), Vector3D(0, 0, 0))
        self.assert_code("curve.degenerate", line, 0, 0, 0, 0)

    def test_arc_through_three_points_selects_signed_route(self):
        start, mid, end = Point2D(1, 0), Point2D(0, -1), Point2D(-1, 0)
        arc = CircularArc.through(start, mid, end)
        self.assertEqual(arc.center, Point2D(0, 0))
        self.assertAlmostEqual(arc.sweep_rad, -math.pi)
        self.assert_point(arc.point(.5), mid)
        self.assertAlmostEqual(arc.curvature(.6), -1)
        self.assertEqual(arc.bounds(), BoundingBox2D(Point2D(-1, -1), Point2D(1, 0)))
        self.assertAlmostEqual(arc.reversed().curvature(.5), 1)
        self.assert_code("curve.degenerate", CircularArc.through, start, Point2D(0, 0), end)

    def test_arc_chord_sagitta_matches_error_bound(self):
        curve = CircularArc(Point2D(3, 6), 10, .2, math.tau)
        limit = .002
        chords = curve.discretize(limit)
        count = len(chords) - 1
        self.assertEqual(chords[0], chords[-1])
        for i, (a, b) in enumerate(zip(chords, chords[1:])):
            midpoint_on_arc = curve.point((i + .5) / count)
            self.assertLessEqual(midpoint_on_arc.distance_to(a.lerp(b, .5)), limit)
        self.assert_code("curve.approximationLimit", curve.discretize, 1e-40)

    def test_cubic_point_differentials_and_normal(self):
        curve = quadratic_bezier()
        for t in (0, .1, .5, .9, 1):
            self.assert_point(curve.point(t), Point2D(t, t*t))
            self.assertLess((curve.derivative(t) - Vector2D(1, 2*t)).length, 1e-12)
            self.assertLess((curve.second_derivative(t) - Vector2D(0, 2)).length, 1e-12)
            self.assertAlmostEqual(curve.curvature(t), 2 / (1 + 4*t*t)**1.5)
            self.assertAlmostEqual(curve.principal_normal(t).dot(curve.tangent(t)), 0)

    def test_fractional_split_agrees_with_global_curve(self):
        curve = quadratic_bezier()
        k = .37
        left, right = curve.split(k)
        for t in (.0, .12, .69, 1):
            self.assert_point(left.point(t), curve.point(k*t))
            self.assert_point(right.point(t), curve.point(k + (1 - k)*t))
        self.assertTrue(continuity_at_join(left, right).g2)
        self.assert_code("geometry.parameter", curve.split, 0)

    def test_cubic_length_estimate_and_polyline_approximation_are_bounded(self):
        curve = quadratic_bezier()
        threshold = .0005
        exact = math.sqrt(5)/2 + math.asinh(2)/4
        measure = curve.approx_length(threshold)
        self.assertLessEqual(measure.error_bound, threshold)
        self.assertLessEqual(abs(measure.value - exact), measure.error_bound)
        samples = curve.discretize(threshold)
        chords = tuple(LineSegment(a, b) for a, b in zip(samples, samples[1:]))
        for t in (i / 128 for i in range(129)):
            p = curve.point(t)
            self.assertLessEqual(min(p.distance_to(chord.nearest_point(p)) for chord in chords), threshold)
        self.assertEqual(samples, curve.discretize(threshold))

    def test_cubic_analytic_bounds_and_stationary_tangent(self):
        arc = CubicBezier(Point2D(0, 0), Point2D(0, 2), Point2D(2, 2), Point2D(2, 0))
        self.assertEqual(arc.bounds().maximum, Point2D(2, 1.5))
        stationary = CubicBezier(Point2D(0, 0), Point2D(0, 0), Point2D(1, 2), Point2D(2, 0))
        self.assert_code("geometry.zeroVector", stationary.tangent, 0)
        self.assert_code("curve.degenerate", CubicBezier, *(Point2D(0, 0) for _ in range(4)))
        self.assert_code("geometry.parameter", arc.point, 1.0001)
        shifted = CubicBezier(*(Point2D(p.x + 1e12, p.y + 1e12) for p in arc.control_points))
        self.assert_code("curve.approximationLimit", shifted.discretize, 1e-5)

    def test_join_distinguishes_g0_g1_and_g2(self):
        a = line(0, 0, 1, 0)
        corner = continuity_at_join(a, line(1, 0, 1, 1))
        self.assertEqual((corner.g0, corner.g1, corner.g2), (True, False, False))
        smooth = continuity_at_join(a, line(1, 0, 17, 0))
        self.assertEqual((smooth.g0, smooth.g1, smooth.g2), (True, True, True))
        disconnected = continuity_at_join(a, line(1.01, 0, 17, 0))
        self.assertFalse(disconnected.g0)
        arc = CircularArc(Point2D(0, 0), 1, 0, math.pi/2)
        bend = continuity_at_join(line(1, -4, 1, 0), arc)
        self.assertEqual((bend.g0, bend.g1, bend.g2), (True, True, False))
        self.assertAlmostEqual(bend.curvature_gap_per_mm, 1)

    def test_spatial_g2_distinguishes_curvature_direction(self):
        first = CubicBezier(Point3D(0, 1, 0), Point3D(1, .5, 0), Point3D(2, 0, 0), Point3D(3, 0, 0))
        second = CubicBezier(Point3D(3, 0, 0), Point3D(4, 0, 0), Point3D(5, 0, .5), Point3D(6, 0, 1))
        self.assertAlmostEqual(first.curvature(1), second.curvature(0))
        self.assertTrue(continuity_at_join(first, second).g1)
        self.assertFalse(continuity_at_join(first, second).g2)
        self.assert_code("curve.normalPlane", first.left_normal, .5)


class ContoursAndOffsets(CoreTest):
    def test_composite_line_arc_cubic_geometry(self):
        contour = Contour((
            line(0, 0, 2, 0),
            CircularArc(Point2D(2, 1), 1, -math.pi/2, math.pi),
            CubicBezier(Point2D(2, 2), Point2D(1.4, 2), Point2D(.6, 2), Point2D(0, 2)),
            line(0, 2, 0, 0),
        ))
        self.assertAlmostEqual(contour.signed_area(), 4 + math.pi / 2)
        self.assertAlmostEqual(contour.perimeter().value, 6 + math.pi)
        self.assertEqual(contour.bounds().maximum, Point2D(3, 2))
        self.assertEqual(contour.orientation(), Orientation.COUNTERCLOCKWISE)
        self.assertEqual(contour.outward_normal(0, .5), Vector2D(0, -1))
        result = contour.self_intersections()
        self.assertEqual(result.hits, ())
        self.assertEqual(result.approximation_mm, contour.tolerance.approximation_mm)
        reverse = contour.reversed()
        self.assertAlmostEqual(reverse.signed_area(), -contour.signed_area())
        self.assertEqual(reverse.orientation(), Orientation.CLOCKWISE)
        self.assertEqual(contour.discretize()[0], contour.discretize()[-1])

    def test_exact_bezier_area_and_perimeter_budget(self):
        curve = quadratic_bezier()
        body = Contour((curve, line(1, 1, 1, 0), line(1, 0, 0, 0)))
        self.assertAlmostEqual(body.signed_area(), -1/3)
        self.assertLessEqual(body.perimeter(1e-4).error_bound, 1e-4)

    def test_open_and_degenerate_contours(self):
        error = self.assert_code("contour.open", Contour, (line(0, 0, 2, 0), line(2, 0, 1, 1)))
        self.assertEqual(error.indices, (1, 0))
        self.assert_code("contour.degenerate", Contour, (line(0, 0, 1e-12, 0),))
        self.assert_code("contour.degenerateArea", polygon((0, 0), (1, 0), (2, 0)).orientation)

    def test_separate_intersection_outcomes(self):
        horizontal = line(0, 0, 3, 0)
        for second, expected in (
            (line(2, -1, 2, 1), IntersectionKind.CROSSING),
            (line(3, 0, 5, 1), IntersectionKind.TOUCH),
            (line(1, 0, 4, 0), IntersectionKind.OVERLAP),
            (line(1, .1, 4, .1), IntersectionKind.NONE),
            (line(3 + 1e-9, 0, 4, 0), IntersectionKind.TOUCH),
            (line(3 + 1e-6, 0, 4, 0), IntersectionKind.NONE),
        ):
            with self.subTest(kind=expected):
                self.assertEqual(intersect_segments(horizontal, second).kind, expected)

    def test_self_intersections_include_retracing_and_cubic_screen(self):
        bow = polygon((0, 0), (2, 2), (0, 2), (2, 0))
        screen = bow.self_intersections()
        self.assertIsNone(screen.approximation_mm)
        hit, = screen.hits
        self.assertEqual((hit.segment_indices, hit.hit.kind), ((0, 2), IntersectionKind.CROSSING))
        self.assertFalse(hit.approximated)
        self.assertEqual(hit.hit.points[0], Point2D(1, 1))
        path = Contour((CubicBezier(Point2D(0, 0), Point2D(.5, .4), Point2D(1.5, 1.8), Point2D(2, 2)),
                        *bow.segments[1:]))
        self.assertTrue(any(entry.approximated for entry in path.self_intersections().hits))
        self.assertEqual(Contour((line(0, 0, 1, 0), line(1, 0, 0, 0))).self_intersections().hits[0].hit.kind,
                         IntersectionKind.OVERLAP)

    def test_offset_is_parallel_in_either_winding_and_rejects_collapse(self):
        square = polygon((1, 2), (5, 2), (5, 6), (1, 6))
        for original in (square, square.reversed()):
            grown, shrunk = offset_contour(original, .5), offset_contour(original, -.5)
            self.assertEqual(grown.bounds(), BoundingBox2D(Point2D(.5, 1.5), Point2D(5.5, 6.5)))
            self.assertAlmostEqual(abs(grown.signed_area()), 25)
            self.assertAlmostEqual(abs(shrunk.signed_area()), 9)
            self.assertEqual(shrunk.orientation(), original.orientation())
            self.assert_code("offset.collapsed", offset_contour, original, -2)
            self.assert_code("offset.collapsed", offset_contour, original, -4)

    def test_oblique_offset_preserves_support_line_distances(self):
        triangle = polygon((0, 0), (4, 1), (1, 4))
        grown = offset_contour(triangle, .36)
        for i, (before, after) in enumerate(zip(triangle.segments, grown.segments)):
            normal = triangle.outward_normal(i, .5)
            self.assertAlmostEqual((after.start - before.start).dot(normal), .36)
            self.assertAlmostEqual((after.end - before.end).dot(normal), .36)
            self.assertAlmostEqual(before.tangent(.5).cross(after.tangent(.5)), 0.0)

    def test_circle_and_unsupported_cases(self):
        circle = Contour((CircularArc(Point2D(2, 3), 4, .1, -math.tau),))
        outer, = offset_contour(circle, 1.5).segments
        self.assertEqual(outer.radius, 5.5)
        self.assertEqual(outer.center, Point2D(2, 3))
        self.assertEqual(outer.sweep_rad, -math.tau)
        self.assert_code("offset.collapsed", offset_contour, circle, -4)
        concave = polygon((0, 0), (4, 0), (2, 1), (4, 4), (0, 4))
        self.assert_code("offset.unsupported", offset_contour, concave, .1)
        mixed = Contour((line(-1, 0, 1, 0), CircularArc(Point2D(0, 0), 1, 0, math.pi)))
        self.assert_code("offset.unsupported", offset_contour, mixed, .1)
        crossed = polygon((0, 0), (3, 3), (0, 3), (3, 0))
        self.assert_code("offset.selfIntersection", offset_contour, crossed, .1)
        self.assert_code("offset.normal", offset_point, Point2D(1, 2), Vector2D(2, 0), .15)

    def test_geometry_is_stable_at_translated_origin(self):
        p = 1e12
        square = polygon((p, p), (p + 10, p), (p + 10, p + 10), (p, p + 10))
        self.assertEqual(square.signed_area(), 100)
        self.assertEqual(offset_contour(square, 1).signed_area(), 144)
        self.assert_code("offset.resolution", offset_contour, square, 1e-8)
        hit = intersect_segments(line(p, p, p + 10, p + 10), line(p, p + 10, p + 10, p))
        self.assertEqual(hit.kind, IntersectionKind.CROSSING)
        self.assertEqual(hit.points, (Point2D(p + 5, p + 5),))


class SpatialProfiles(CoreTest):
    def test_spatial_normals_variable_thickness_and_explicit_sections(self):
        diagonal = Vector3D(0, 1, 1).normalized()
        stations = (
            SpatialStation(Point3D(0, 0, 0), diagonal),
            SpatialStation(Point3D(1, 0, 6), Vector3D(0, 1, 0)),
            SpatialStation(Point3D(2, 1, 0), Vector3D(1, 0, 0)),
        )
        section = normal_offset_section(stations, "inner", (.25, .5, 1), anchor_z_mm=(1, 2, 3))
        self.assert_point(section.points[0], Point3D(0, diagonal.y/4, 1 + diagonal.z/4))
        self.assertEqual(section.points[1:], (Point3D(1, .5, 2), Point3D(3, 1, 3)))
        profile = SpatialProfile(stations, (section,), closed=False)
        self.assertEqual(profile.section("inner").bounds().maximum, Point3D(3, 1, 3))
        self.assert_code("section.law", profile.periodic_spline, "inner")
        self.assert_code("section.correspondence", normal_offset_section, stations, "bad", [.2, .3])
        self.assert_code("section.normal", SpatialStation, stations[0].anchor, Vector3D(0, 0, 2))
        self.assert_code("section.correspondence", SpatialProfile, stations,
                         (SpatialSection("bad", section.points[:2]),))

    def test_periodic_spline_closes_in_three_dimensions_with_g2(self):
        spline = PeriodicCubicSpline(tuple(Point3D(*xyz) for xyz in ((0, 0, 0), (4, 0, 1), (4, 4, 3), (0, 4, 1))))
        for i in range(4):
            before, after = spline.span(i), spline.span(i + 1)
            self.assertEqual(before.end, after.start)
            self.assertTrue(continuity_at_join(before, after).g2)
        self.assertEqual(spline.span(-1), spline.span(3))
        self.assertEqual([len(p.control_points) for p in spline.patches(3)], [10, 4])
        self.assert_code("spline.patchSize", spline.patches, 0)
        self.assert_code("section.law", SpatialProfile,
                         tuple(SpatialStation(p, Vector3D(0, 0, 1)) for p in spline.poles),
                         (SpatialSection("s", spline.poles),), False, CircumferentialLaw.PERIODIC_UNIFORM_CUBIC)

    def test_import_and_calculation_without_site_packages(self):
        command = (
            "import sys; from geometry_core import Point2D, LineSegment; "
            "assert LineSegment(Point2D(0, 0), Point2D(3, 4)).approx_length().value == 5; "
            "assert not any(name.split('.')[0] in {'adsk','numpy','jsonschema'} for name in sys.modules)"
        )
        result = subprocess.run([sys.executable, "-S", "-c", command],
                                env={**os.environ, "PYTHONPATH": str(ENGINE)},
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
