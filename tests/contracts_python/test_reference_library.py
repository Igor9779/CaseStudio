from copy import deepcopy
import hashlib
import json
import math
from pathlib import Path
import runpy
import shutil
import sys
from tempfile import TemporaryDirectory
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad-engine"))

from reference_library import ReferenceError, load_reference, resolve_camera_strategy


CONFIG = Path("case-configurations/iphone16-v64-experimental/1.0.0.json")
PROFILE = Path("phone-profiles/apple.iphone16/1.0.0.json")
TEMPLATE = Path("case-templates/universal-leather-case/1.0.0.json")
POLICY = TEMPLATE.parent / "validation-policy/1.0.0.json"
DATA = Path("packages/config-schema/src/data")
DRAWING = Path("FusionIPhone16Case/drawing_data.json")


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def ends(segment):
    if segment["kind"] == "line":
        return segment["start"], segment["end"]
    return segment["controlPoints"][0], segment["controlPoints"][-1]


class ReferenceLibrary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.result = load_reference()
        cls.registry = read(ROOT / DATA / "camera-strategies.json")
        cls.geometry_pin = cls.result.configuration["reference"]["geometryProfile"]
        cls.audit_pin = cls.result.configuration["reference"]["engineeringAudit"]

    def test_phone_geometry_matches_trace_and_datum(self):
        profile = self.result.profile
        original = read(ROOT / DRAWING)
        self.assertEqual(profile["sources"][0]["sha256"], original["source_sha256"])
        self.assertEqual(profile["sources"][1]["sha256"], hashlib.sha256((ROOT / DRAWING).read_bytes()).hexdigest())
        body = profile["body"]
        specs = runpy.run_path(str(ROOT / "FusionIPhone16Case/specs.py"))
        defaults = specs["DEFAULTS"]
        self.assertEqual(
            [body["dimensions"][key] for key in ("width", "height", "thickness")],
            [defaults[key] for key in ("phoneWidth", "phoneHeight", "phoneThickness")],
        )
        corner = body["cornerProfiles"][0]["segments"]
        self.assertEqual(
            [[[point["x"], point["y"]] for point in row["controlPoints"]] for row in corner],
            original["bezier_segments_mm"],
        )
        outline = body["outline"]["segments"]
        self.assertEqual(len(outline), 32)
        for first, second in zip(outline, outline[1:] + outline[:1]):
            self.assertEqual(ends(first)[1], ends(second)[0])
        self.assertEqual(len(body["sections"][0]["segments"]), 11)
        self.assertEqual(profile["ports"][0]["center"], {"x": 35.82, "y": 147.64, "z": 3.9})
        self.assertEqual(
            [group["projectedXInterval"] for group in profile["acousticGroups"]],
            [{"start": 15.24, "end": 24.26}, {"start": 47.37, "end": 51.88}],
        )
        flash = next(item for item in profile["opticalEnvelopes"] if item["featureId"] == "rear-flash")
        self.assertEqual(flash["datum"], "frontGlass")
        self.assertEqual(
            [(item["baseOffset"], item["baseRadius"], item["stages"][-1]["startDepth"])
             for item in flash["meridians"]],
            [(7.71, 2.75, 1.85), (7.71, 2.75, 2.05)],
        )
        self.assertNotIn("coilCenter", profile["magSafe"])
        parameters = {name: expression for name, expression, _, _ in specs["PARAMETERS"]}
        plateau = profile["cameraPlatforms"][0]
        first, second = plateau["lenses"]
        rear_flash = plateau["flashes"][0]
        microphone = profile["microphones"][0]
        landmarks = {
            "cameraX": first["center"]["x"],
            "camera1Y": first["center"]["y"],
            "camera2Y": second["center"]["y"],
            "cameraDiameter": first["diameter"],
            "cameraGlassProtrusion": first["glassProtrusion"],
            "plateauProtrusion": plateau["height"],
            "flashX": rear_flash["center"]["x"],
            "flashY": rear_flash["center"]["y"],
            "flashR": rear_flash["diameter"] / 2,
            "rearMicX": microphone["center"]["x"],
            "rearMicY": microphone["center"]["y"],
            "rearMicDiameter": microphone["diameter"],
        }
        self.assertEqual(landmarks, {name: float(parameters[name].removesuffix(" mm")) for name in landmarks})

    def test_v64_offline_section_parity(self):
        geometry, audit = self.result.geometry, self.result.audit
        legacy = runpy.run_path(str(ROOT / "FusionIPhone16CaseV64/specs.py"))
        inputs = runpy.run_path(str(ROOT / "FusionIPhone16Case/specs.py"))["DEFAULTS"]
        air, back = inputs["rearAirGap"], inputs["backThickness"]
        self.assertEqual(legacy["certified_dimensions"](), audit["frame_dimensions_mm"])
        base, normals, crest = (geometry[key] for key in ("base", "normals", "crest"))
        self.assertEqual((len(base), len(normals), len(crest)), (108, 108, 108))
        self.assertTrue(all(math.isclose(math.hypot(*normal), 1, abs_tol=1e-12) for normal in normals))
        self.assertGreater(max(crest) - min(crest), 1)
        self.assertEqual(max(crest), audit["measured"]["maximum_crown_mm"])
        rings = legacy["frame_rings"](base, normals, crest, air, back)
        self.assertEqual(len(rings), 9)
        self.assertTrue(all(len(ring) == len(crest) for ring in rings))
        skin, lower, upper = legacy["low_boundaries"](air, back)
        self.assertAlmostEqual(upper - lower, audit["measured"]["groove_axial_mm"])
        self.assertAlmostEqual(skin - air, audit["measured"]["retained_axial_mm"])
        self.assertAlmostEqual(min(crest) - upper, audit["measured"]["minimum_upper_flange_mm"])
        for index in (0, 29, 67, 107):
            self.assertEqual(rings[2][index][2], crest[index])
            self.assertEqual(rings[3][index][2], crest[index])
            self.assertAlmostEqual(math.dist(rings[4][index][:2], rings[5][index][:2]),
                                   audit["measured"]["groove_radial_mm"])
        self.assertTrue(all(audit["mandatory_geometry"].values()))

    def test_strategy_requires_exact_profile_revision_hash_and_capabilities(self):
        config, profile = self.result.configuration, self.result.profile
        ref = config["profileRef"]
        self.assertEqual(resolve_camera_strategy("auto", profile, ref, self.registry, "experimental"),
                         ("asymmetric", self.geometry_pin))
        self.assertEqual(resolve_camera_strategy("asymmetric", profile, ref, self.registry, "experimental"),
                         ("asymmetric", self.geometry_pin))
        for planned in ("roundedRectangle", "capsule", "customContour"):
            with self.subTest(strategy=planned), self.assertRaises(ReferenceError) as failure:
                resolve_camera_strategy(planned, profile, ref, self.registry, "experimental")
            self.assertEqual(failure.exception.code, "strategy.unsupported")
        for changed_ref in (ref | {"sha256": "0" * 64}, ref | {"revision": "2.0.0"}):
            changed = profile | {"profileRevision": changed_ref["revision"]}
            with self.assertRaisesRegex(ReferenceError, "No vetted camera strategy"):
                resolve_camera_strategy("auto", changed, changed_ref, self.registry, "experimental")
        unknown = deepcopy(profile)
        unknown["capabilities"]["rearFlashMeridians"] = "unknown"
        with self.assertRaisesRegex(ReferenceError, "No vetted camera strategy"):
            resolve_camera_strategy("auto", unknown, ref, self.registry, "experimental")
        with self.assertRaisesRegex(ReferenceError, "audited mode"):
            load_reference(mode="production")

    def test_keeps_reported_rf_failure_and_measurement_bounds(self):
        result = next(item for item in self.result.configuration["reference"]["checks"]
                      if item["checkId"] == "keepout.dielectricThickness")
        rf = self.result.audit["keepout_2"]
        self.assertFalse(rf["uniform_dielectric_thickness_passed"])
        self.assertTrue(rf["no_rf_measurement"])
        self.assertEqual(result["status"], "fail")
        self.assertEqual(result["policyOutcome"], "allowedExperimental")
        self.assertEqual(len(rf["changes"]), 9)
        for change in rf["changes"].values():
            self.assertGreater(change["volume_mm3"], 0)
            self.assertEqual(len(change["bounds_mm"]), 3)
            self.assertTrue(change["section_bounds"])
        self.assertEqual(rf["vertical_missing_stack_max_in_keepout_mm"], 1.675)
        self.assertEqual(rf["vertical_added_stack_max_in_keepout_mm"], 0.275)

    def test_tamper_rejected_before_accepting_reference(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            geometry, audit = Path(self.geometry_pin["path"]), Path(self.audit_pin["path"])
            paths = [
                CONFIG, PROFILE, TEMPLATE, POLICY, DRAWING, geometry, audit,
                DATA / "camera-strategies.json", DATA / "current-parameter-catalog.json",
                DATA / "camera-parameter-catalog.json",
            ]
            for path in paths:
                (root / path).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / path, root / path)
            self.assertEqual(load_reference(root).camera_strategy, "asymmetric")
            for path in (PROFILE, geometry, audit):
                with self.subTest(path=path):
                    original = (root / path).read_bytes()
                    (root / path).write_bytes(original + b"\n")
                    with self.assertRaises(ReferenceError) as failure:
                        load_reference(root)
                    self.assertEqual(failure.exception.code, "reference.hash")
                    (root / path).write_bytes(original)
            config = read(root / CONFIG)
            check = next(item for item in config["reference"]["checks"]
                         if item["checkId"] == "keepout.dielectricThickness")
            check["exception"]["id"] = "unapproved.exception"
            (root / CONFIG).write_text(json.dumps(config))
            with self.assertRaises(ReferenceError) as failure:
                load_reference(root)
            self.assertEqual(failure.exception.code, "reference.exception")
