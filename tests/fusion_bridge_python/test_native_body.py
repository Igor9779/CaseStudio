"""Offline preparation and orchestration tests. No live Autodesk runtime is used."""

from copy import deepcopy
from math import isclose
from types import SimpleNamespace as Box
import unittest

import test_bridge

from bridge.coordinates import FusionCoordinates
from bridge.fusion_runtime import FusionRuntime, resolve_profile
from bridge.native_entities import EntityRegistry, NativeEntities, NativeError
from bridge.native_executor import execute_native
from bridge.native_plan import ROOT, describe, select
from bridge.native_validation import box_measurements, measurement_rows, probe_measurements
from bridge.operations import GraphError
from bridge.sketch_translation import prepare_sketches, primitive, translate
from case_studio_contracts import validate_contract


class Collection:
    def __init__(self, *rows):
        self.rows = rows
        self.count = len(rows)

    def item(self, i):
        return self.rows[i]


class OfflineAdapter:
    """Record orchestration, then stop without supplying any BRep evidence."""

    def __init__(self, fail_at):
        self.fail_at = fail_at
        self.calls = []

    def runtime_info(self):
        return {"fusionVersion": "offline-test", "pythonVersion": "offline-test"}

    def new_document(self, request_id):
        self.calls.append(("document", request_id))
        if self.fail_at == "document":
            raise NativeError("Offline test did not create a CAD document.")
        return object()

    def execute(self, row, deps, spec, request_id):
        self.calls.append((row["id"], tuple(item.primary.id for item in deps)))
        if row["id"] == self.fail_at:
            raise NativeError("Offline adapter stopped before materializing the feature.")
        return NativeEntities(Box(isValid=True, id=row["id"]), request_id=request_id)

    def measure(self, document, body, spec, checks):
        raise NativeError("No BRep observations in offline orchestration tests.")


class NativeBodyPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        request, cls.plan = test_bridge.real_case()
        cls.preflight = test_bridge.run(test_bridge.package_for(request, cls.plan, ["TPU_Case"]))
        cls.spec = describe(cls.plan, ["TPU_Case"])
        cls.prepared = prepare_sketches(deepcopy(cls.spec))

    def test_native_selection_uses_only_the_cut_closure(self):
        ordered, scope = select(self.plan, ["TPU_Case", "Camera_Frame"])
        self.assertEqual((len(ordered), len(scope)), (41, 18))
        self.assertEqual(scope[-1]["id"], ROOT)
        self.assertEqual({row["kind"] for row in scope},
                         {"createComponent", "createPlane", "sketchContour", "loft", "cut"})
        self.assertTrue(all(row["componentRef"] == "TPU_Case" for row in scope))
        with self.assertRaisesRegex(GraphError, "Select TPU_Case"):
            select(self.plan, ["Camera_Frame"])

    def test_reordered_graph_still_resolves_every_predecessor(self):
        ordered, selected = select({**self.plan, "operations": self.plan["operations"][::-1]}, ["TPU_Case"])
        seen = set()
        for row in ordered:
            self.assertTrue(seen.issuperset(row["dependsOn"]))
            seen.add(row["id"])
        self.assertEqual(set(self.spec["selected"]), {o["id"] for o in selected})

    def test_missing_body_object_and_dependency_are_blocking(self):
        plan = deepcopy(self.plan)
        plan["geometry"]["objects"] = [row for row in plan["geometry"]["objects"] if row["id"] != "body.outer"]
        with self.assertRaisesRegex(GraphError, "needs body.outer"):
            describe(plan, ["TPU_Case"])
        plan = deepcopy(self.plan)
        del plan["operations"][3]
        with self.assertRaisesRegex(GraphError, "missing operation"):
            describe(plan, ["TPU_Case"])

    def test_section_planes_and_rim_are_at_actual_plan_coordinates(self):
        outline = self.prepared["slices"]
        self.assertEqual((outline["rear"]["z"], outline["innerTop"]["z"], outline["screen"]["z"]), (-1.4, 8.01, 8.61))
        for row in outline.values():
            origin, normal = FusionCoordinates().plane(row["plane"])
            self.assertEqual(origin, (0, 0, row["z"] / 10))
            self.assertEqual(normal, (0, 0, 1))
        corrupted = deepcopy(self.plan)
        shape = next(row["shape"] for row in corrupted["geometry"]["objects"] if row["id"] == outline["rear"]["planeRef"])
        shape["normal"]["z"] = -1
        with self.assertRaisesRegex(GraphError, r"canonical \+Z"):
            describe(corrupted, ["TPU_Case"])

    def test_verified_curves_close_and_have_matching_spans(self):
        slices = self.prepared["slices"]
        signature = [row["kind"] for row in slices["outerTop"]["curves"]]
        self.assertEqual(set(signature), {"line", "cubicBezier"})
        for row in slices.values():
            self.assertLessEqual(row["offsetBoundMm"] + .0001, .001)
            self.assertGreater(row["area"], 10000)
            curves = row["curves"]
            self.assertEqual([item["kind"] for item in curves], signature)
            for a, b in zip(curves, curves[1:] + curves[:1]):
                self.assertTrue(all(isclose(p, q, abs_tol=1e-8) for p, q in zip(a["points"][-1], b["points"][0])))

    def test_circular_arc_and_exact_cubic_transfer(self):
        arc = primitive({"kind": "arc", "center": {"x": 0, "y": 0}, "radiusMm": 2.,
                         "startRad": 0., "sweepRad": 1.5707963267948966})
        self.assertEqual(translate(arc)["points"][0], (2., 0.))
        p = [{"x": x, "y": y} for x, y in [(0, 0), (1, .5), (2, 3), (3, 4)]]
        self.assertEqual(translate(primitive({"kind": "cubicBezier", "controlPoints": p}))["points"],
                         [(row["x"], row["y"]) for row in p])

    def test_nominal_dimensions_are_for_the_body_and_volume_has_no_target(self):
        measurements = {row["id"]: row for row in self.spec["measurements"]}
        for id_, value in (("body.width", 74.23), ("body.height", 150.24), ("body.depth", 10.01),
                           ("fit.left", .30), ("wall.top", 1.), ("body.backThickness", 1.)):
            self.assertAlmostEqual(measurements[id_]["expected"], value)
            self.assertEqual(measurements[id_]["tolerance"], .03)
        self.assertIsNone(measurements["body.volume"]["expected"])

    def test_partial_native_graph_keeps_error_and_marks_dependents(self):
        adapter = OfflineAdapter(self.spec["cavity"])
        output = execute_native(self.preflight, self.spec, adapter)
        self.assertTrue(validate_contract("FusionNativeBodyReport", output)["ok"])
        rows = {row["id"]: row for row in output["operations"]}
        self.assertEqual(rows[self.spec["exterior"]]["status"], "completed")
        self.assertEqual(rows[self.spec["cavity"]]["status"], "failed")
        self.assertEqual(rows[ROOT], {"id": ROOT, "status": "blocked", "blockedBy": [self.spec["cavity"]]})
        self.assertEqual(rows["op.case.cameraCut"]["status"], "skipped")
        self.assertEqual(output["nativeBuild"], "failed")
        self.assertEqual(output["result"]["verification"]["nativeBRep"], "notRun")
        self.assertEqual(output["result"]["components"], [])

    def test_successful_orchestration_cannot_supply_brep_evidence(self):
        output = execute_native(self.preflight, self.spec, OfflineAdapter(None))
        self.assertEqual(sum(row["status"] == "completed" for row in output["operations"]), 18)
        self.assertEqual(output["nativeBuild"], "failed")
        self.assertEqual(output["nativeBRep"], "inconclusive")
        self.assertEqual(output["stage"], "validation")
        self.assertTrue(all(row["status"] == "notRun" for row in output["measurements"]))
        self.assertTrue(validate_contract("FusionNativeBodyReport", output)["ok"])

    def test_document_failure_never_calls_any_operation(self):
        adapter = OfflineAdapter("document")
        output = execute_native(self.preflight, self.spec, adapter)
        self.assertEqual([x[0] for x in adapter.calls], ["document"])
        self.assertEqual(output["stage"], "preparation")
        self.assertEqual(output["result"]["errors"][0]["code"], "native.document")
        self.assertEqual(output["result"]["exports"], [])
        self.assertTrue(validate_contract("FusionNativeBodyReport", output)["ok"])


class RuntimePreparation(unittest.TestCase):
    def test_profile_must_match_single_boundary_and_area(self):
        profile = Box(isValid=True, profileLoops=Collection(Box(isOuter=True, profileCurves=Collection(1, 2))),
                      areaProperties=lambda accuracy: Box(area=12.5))
        self.assertIs(resolve_profile(Box(profiles=Collection(profile)), 1250, 2, 1), profile)
        with self.assertRaisesRegex(NativeError, "exactly one"):
            resolve_profile(Box(profiles=Collection(profile, profile)), 1250, 2, 1)
        with self.assertRaisesRegex(NativeError, "intended single"):
            resolve_profile(Box(profiles=Collection(profile)), 1250, 3, 1)
        with self.assertRaisesRegex(NativeError, "area deviates"):
            resolve_profile(Box(profiles=Collection(profile)), 1300, 2, 1)

    def test_registry_resolves_only_live_and_unconsumed_handles(self):
        registry = EntityRegistry("build.local")
        body = Box(isValid=True)
        with self.assertRaisesRegex(NativeError, "another run"):
            registry.record("tool", NativeEntities(body, request_id="build.foreign"))
        registry.record("tool", NativeEntities(body, request_id="build.local"))
        self.assertIs(registry.resolve("tool").primary, body)
        with self.assertRaisesRegex(NativeError, "Duplicate"):
            registry.record("tool", NativeEntities(body))
        body.isValid = False
        with self.assertRaisesRegex(NativeError, "no longer valid"):
            registry.resolve("tool")
        registry.consume("tool")
        with self.assertRaisesRegex(NativeError, "no longer valid"):
            registry.resolve("tool")

    def test_document_target_comes_from_new_document_products(self):
        design = Box(isValid=True, rootComponent=Box(occurrences=Collection(), bRepBodies=Collection()))
        new_doc = Box(isValid=True, products=Box(itemByProductType=lambda role: design))
        user_doc = Box(name="My open design")
        app = Box(documents=Box(add=lambda kind: new_doc), activeDocument=user_doc, activeProduct=object())
        core = Box(DocumentTypes=Box(FusionDesignDocumentType=1))
        fusion = Box(Design=Box(cast=lambda item: item), DesignTypes=Box(ParametricDesignType=2))
        adapter = FusionRuntime(app, core, fusion)
        self.assertIs(adapter.new_document("build.current"), new_doc)
        self.assertIs(adapter.design, design)
        self.assertEqual(design.designType, 2)
        self.assertIn("Experimental [build.current]", new_doc.name)
        self.assertEqual(vars(user_doc), {"name": "My open design"})
        self.assertNotIn("name", vars(design.rootComponent))

    def test_exterior_loft_prepares_corresponding_spans_and_explicit_rim_extension(self):
        class RecordLoft(FusionRuntime):
            def loft_segment(self, a, b, label, request, op):
                calls.append(("loft", a["section"]["reference"], b["section"]["reference"]))
                return label, label

            def extend_to_rim(self, outer, rim, label, request, op):
                calls.append(("extent", outer["section"]["z"], rim["z"]))
                return label, label

            def combine(self, target, tools, operation, label, request, op):
                calls.append(("combine", operation, len(tools)))
                return label, Box(isValid=True)

        calls = []
        runtime = RecordLoft(None, None, Box(FeatureOperations=Box(JoinFeatureOperation="join")))
        runtime.component = Box(bRepBodies=Collection("result"))
        slices = {name: {"reference": name, "z": z} for name, z in
                  (("rear", -1.4), ("outerLow", -1.), ("outerTop", 8.01), ("screen", 8.61))}
        deps = [NativeEntities(None, {"section": slices[name]}) for name in ("rear", "outerLow", "outerTop")]
        runtime.build_loft("outer", deps, {"slices": slices, "exterior": "outer"}, "test")
        self.assertEqual(calls, [("loft", "rear", "outerLow"), ("loft", "outerLow", "outerTop"),
                                 ("extent", 8.01, 8.61), ("combine", "join", 2)])

    def test_cut_preflight_never_calls_combine_if_overlap_is_empty(self):
        class RecordCut(FusionRuntime):
            def require_owned_solid(self, body, label):
                pass

            def combine(self, *args):
                raise AssertionError("Cut must be blocked before the Combine call")

        manager = Box(copy=lambda body: object(), booleanOperation=lambda *args: False)
        fusion = Box(TemporaryBRepManager=Box(get=lambda: manager),
                     BooleanTypes=Box(IntersectionBooleanType=1))
        runtime = RecordCut(None, None, fusion)
        with self.assertRaisesRegex(NativeError, "Cannot evaluate"):
            runtime.cut(object(), object(), "test")

    def test_measurement_arithmetic_and_unavailable_hits(self):
        spec = {"phoneBounds": [(0., 0.), (71.63, 147.64)]}
        values = probe_measurements(spec, [-1.4, -.4], [-1.3, -.3, 71.93, 72.93], [])
        self.assertAlmostEqual(values["body.backThickness"], 1.)
        self.assertAlmostEqual(values["wall.left"], 1.)
        self.assertAlmostEqual(values["fit.right"], .3)
        self.assertNotIn("cavity.height", values)
        xyz = box_measurements((-1.3, -1.3, -1.4), (72.93, 148.94, 8.61))
        self.assertAlmostEqual(xyz["body.depth"], 10.01)
        self.assertAlmostEqual(FusionCoordinates().volume_cm(1.5), 1500)
        definitions = [{"id": "wall", "expected": 1., "tolerance": .03}]
        self.assertEqual(measurement_rows(definitions, {"wall": 1.029})[0]["status"], "pass")
        self.assertEqual(measurement_rows(definitions, {"wall": 1.031})[0]["status"], "fail")
        self.assertEqual(measurement_rows(definitions, {})[0]["status"], "notRun")


if __name__ == "__main__":
    unittest.main()
