"""Keep archival parsing separate from computed parity."""

from copy import deepcopy
import json
import unittest

from parity_cases import V64, collect

from geometry_core import GeometryError, Point3D, Vector3D
from legacy_v64_geometry import read_v64_sweep


class LegacyParity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.comparisons = collect()

    def test_independent_computations_match_archives(self):
        self.assertEqual(len(self.comparisons), 23)
        for case in self.comparisons:
            with self.subTest(calculation=case.name):
                self.assertGreater(case.count, 0)
                self.assertLessEqual(case.maximum, case.tolerance, case)

    def test_reference_comparisons_are_deterministic(self):
        self.assertEqual(self.comparisons, collect())


class AdapterLoading(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = json.loads((V64 / "frame_profile_v64.json").read_text(encoding="utf-8"))

    def test_retains_rows_and_canonical_coordinate_datum(self):
        raw = self.raw
        profile = read_v64_sweep(raw)
        self.assertEqual(len(profile.stations), 108)
        self.assertEqual(
            profile.section("crest").points,
            tuple(Point3D(*pair, -depth) for pair, depth in zip(raw["base"], raw["crest"], strict=True)),
        )
        self.assertEqual(tuple(station.normal for station in profile.stations),
                         tuple(Vector3D(*normal, 0) for normal in raw["normals"]))
        self.assertEqual(profile, read_v64_sweep(raw))

    def test_rejects_invalid_spatial_input_without_repair(self):
        missing_station = deepcopy(self.raw)
        missing_station["crest"].pop()
        nonunit_normal = deepcopy(self.raw)
        nonunit_normal["normals"][0] = [20, 0]
        wrong_dimension = deepcopy(self.raw)
        wrong_dimension["base"][0] = [0, 0, 0]
        for payload, code in ((missing_station, "v64.correspondence"),
                              (nonunit_normal, "section.normal"),
                              (wrong_dimension, "v64.planarPair"),
                              ({}, "v64.array")):
            with self.subTest(code=code), self.assertRaises(GeometryError) as raised:
                read_v64_sweep(payload)
            self.assertEqual(raised.exception.diagnostic.code, code)
