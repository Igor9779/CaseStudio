import copy
import hashlib
import json
from pathlib import Path
from math import pi
from functools import lru_cache
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "fusion-bridge/CaseStudioFusionBridge"))
sys.path.insert(0, str(ROOT / "cad-engine"))

from bridge.coordinates import FusionCoordinates, PHONE_FRAME
from bridge.operations import GraphError, REGISTRY, preflight_operations
from bridge.protocol import PreflightError, check_policy, plan_reference, preflight
from case_studio_contracts import SCHEMAS, validate_contract
from geometry_plan import calculate_geometry_plan
from geometry_plan.canonical import digest
from geometry_plan.graph import check_links


def package_for(request, plan, targets=("TPU_Case", "Camera_Frame")):
    request_id = "build.45f6eb81-0798-4626-b57d-d6b97294af90"
    calculation = "a20bd1c7-8b19-4190-8daa-cd9b7c0953f1"
    pin = plan_reference(plan)
    build = {
        "type": "BuildRequest", "schemaVersion": "1.0.0", "requestId": request_id,
        "projectVersionId": "draft." + calculation, "workspaceId": "local.case-studio",
        "createdAt": "2026-12-01T12:00:00Z", "engineVersion": plan["engineVersion"],
        "mode": "experimental", "configuration": request["configuration"],
        "inputSha256": pin["inputSha256"], "configurationSha256": plan["input"]["configurationSha256"],
        "geometryPlanRef": pin, "requestedStages": ["schema"], "requestedChecks": [],
        "exportTargets": [], "experimentalExceptions": [],
    }
    files = {"build-request.json": json.dumps(build), "geometry-plan.json": json.dumps(plan)}
    manifest = {
        "bridgeProtocol": "1.0.0", "requestId": request_id, "calculationJobId": calculation,
        "calculationRequestSha256": digest(request), "draftRevision": 4, "geometryPlanRef": pin,
        "policy": "experimentalPreflight", "acknowledgement": "experimental-preflight-v1",
        "targetComponents": list(targets), "files": {
            filename: {"bytes": len(value.encode()), "sha256": hashlib.sha256(value.encode()).hexdigest()}
            for filename, value in files.items()
        },
    }
    return {"type": "FusionBuildPackage", "schemaVersion": "1.0.0", "manifest": manifest, "files": files}


def run(package):
    return preflight(json.dumps(package).encode())


@lru_cache(maxsize=1)
def real_case():
    request = json.loads((ROOT / "docs/architecture/examples/geometry-request.json").read_text())
    request["exportIntent"] = [{"format": "json", "targetRole": "assembly"}]
    return request, calculate_geometry_plan(request)


class Coordinates(unittest.TestCase):
    def test_lengths_axes_and_rear_depth(self):
        adapter = FusionCoordinates()
        adapter.require_frame(PHONE_FRAME)
        self.assertEqual(adapter.xy({"x": 74.23, "y": 150.24}), (74.23 / 10, 150.24 / 10))
        self.assertEqual(adapter.point({"x": 10, "y": 20, "z": -3}), (1, 2, -0.3))
        self.assertEqual(adapter.point({"x": 0, "y": 0, "z": 0}), (0, 0, 0))
        self.assertAlmostEqual(adapter.length_cm(adapter.length_mm(151.84)), 151.84)
        # X cross Y points along positive Z with no mirrored model axis.
        x, y, z = tuple(adapter.displacement(dict(zip(("x", "y", "z"), vector))) for vector in (
            (10, 0, 0), (0, 10, 0), (0, 0, 10),
        ))
        cross = (x[1]*y[2] - x[2]*y[1], x[2]*y[0] - x[0]*y[2], x[0]*y[1] - x[1]*y[0])
        self.assertEqual(cross, z)

    def test_planes_angles_and_bounding_box_units(self):
        adapter = FusionCoordinates()
        self.assertEqual(adapter.plane({"origin": {"x": 0, "y": 0, "z": -1.25},
                                        "normal": {"x": 0, "y": 0, "z": -2}}),
                         ((0, 0, -0.125), (0, 0, -1)))
        self.assertEqual(adapter.bounds({"minimum": {"x": -1, "y": 0, "z": -2},
                                         "maximum": {"x": 743, "y": 160, "z": 90}}),
                         ((-.1, 0, -.2), (74.3, 16, 9)))
        self.assertEqual(adapter.angle_rad(pi), pi)
        self.assertAlmostEqual(adapter.angle_deg(180), pi)
        with self.assertRaises(ValueError):
            adapter.normal({"x": 0, "y": 0, "z": 0})
        with self.assertRaises(ValueError):
            adapter.require_frame({**PHONE_FRAME, "outwardDepthSign": 1})


class RealPlanPreflight(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.request, cls.plan = real_case()
        cls.package = package_for(cls.request, cls.plan)

    def test_contracts_and_all_operation_types(self):
        expected = set(SCHEMAS["GeometryPlan"]["$defs"]["PlanOperation"]["properties"]["kind"]["enum"])
        self.assertEqual(set(REGISTRY), expected)
        report = run(self.package)
        self.assertTrue(validate_contract("BuildRequest", json.loads(self.package["files"]["build-request.json"]))["ok"])
        self.assertTrue(validate_contract("FusionBridgeReport", report)["ok"])
        self.assertTrue(validate_contract("BuildResult", report["result"])["ok"])
        self.assertEqual((report["preflight"], report["nativeBuild"], report["result"]["status"]),
                         ("pass", "notRun", "partial"))
        self.assertEqual(len(report["operations"]), 41)
        self.assertEqual({row["kind"] for row in report["operations"]}, expected)
        self.assertEqual({row["implementation"] for row in report["operations"]}, {"notImplemented"})
        self.assertEqual(report["result"]["components"], [])
        self.assertEqual(report["result"]["exports"], [])
        self.assertEqual(report["result"]["verification"]["nativeBRep"], "notRun")
        self.assertEqual(self.plan["readiness"]["production"], "blocked")

    def test_selecting_the_frame_includes_tpu_dependencies(self):
        report = run(package_for(self.request, self.plan, ("Camera_Frame",)))
        by_id = {op["id"]: op for op in report["operations"]}
        self.assertEqual(by_id["op.case.cameraCut"]["status"], "blocked")
        self.assertEqual(by_id["op.case.component"]["status"], "unsupported")
        self.assertEqual(by_id["op.finish.Outer_Leather"]["status"], "skipped")
        self.assertEqual(set(by_id["op.frame.groove"]["blockedBy"]), {"op.frame.sweep", "op.case.cameraCut"})

    def test_unordered_graph_is_topologically_sorted(self):
        plan = dict(self.plan, operations=list(reversed(self.plan["operations"])))
        ordered = preflight_operations(plan, ["TPU_Case"], check_links)
        seen = set()
        before = {op["id"]: set(op["dependsOn"]) for op in plan["operations"]}
        for row in ordered:
            self.assertTrue(before[row["id"]].issubset(seen))
            seen.add(row["id"])
        self.assertEqual(len(seen), 41)
        self.assertEqual(next(row for row in ordered if row["id"] == "op.frame.sweep")["status"], "skipped")

    def test_missing_duplicate_cycle_and_unsupported_operations(self):
        first, second, *rest = self.plan["operations"]
        cases = [
            ([first, first, second, *rest], "Duplicate"),
            ([{**first, "dependsOn": [second["id"]]}, second, *rest], "cycle"),
            ([first, {**second, "dependsOn": ["op.missing"]}, *rest], "missing operation"),
            ([first, {**second, "kind": "unsupportedCAD"}, *rest], "unsupported operation type"),
            ([first, {**second, "geometryRefs": ["shape.missing"]}, *rest], "missing geometry"),
            ([first, {**second, "componentRef": "Camera_Frame"}, *rest], "another component"),
        ]
        for rows, reason in cases:
            with self.subTest(reason=reason), self.assertRaisesRegex(GraphError, reason):
                preflight_operations(dict(self.plan, operations=rows), ["TPU_Case"], check_links)

    def test_manifest_versions_limits_and_duplicate_json(self):
        for mutate in (
            lambda p: p.update(schemaVersion="2.0.0"),
            lambda p: p["manifest"].update(bridgeProtocol="2.0.0"),
            lambda p: p["files"].pop("geometry-plan.json"),
            lambda p: p["files"].update({"../script.py": "untrusted"}),
        ):
            package = copy.deepcopy(self.package)
            mutate(package)
            with self.assertRaises(PreflightError) as error:
                run(package)
            self.assertEqual(error.exception.code, "package.contract")
        with self.assertRaisesRegex(PreflightError, "Duplicate"):
            preflight(b'{"type":"FusionBuildPackage","type":"FusionBuildPackage"}')
        with self.assertRaisesRegex(PreflightError, "8 MiB"):
            preflight(b" " * (8 * 1024 * 1024 + 1))
        with self.assertRaises(PreflightError):
            preflight(b"\xffbroken")

    def test_byte_hash_and_canonical_identity_detect_changes(self):
        corrupt = copy.deepcopy(self.package)
        corrupt["files"]["geometry-plan.json"] += " "
        with self.assertRaises(PreflightError) as error:
            run(corrupt)
        self.assertEqual(error.exception.code, "package.fileHash")
        plan = copy.deepcopy(self.plan)
        plan["measurements"][0]["value"] += .5
        with self.assertRaises(PreflightError) as error:
            run(package_for(self.request, plan))
        self.assertEqual(error.exception.code, "package.resultHash")

    def test_revision_does_not_replace_the_plan_pins(self):
        other = copy.deepcopy(self.request)
        other["configuration"]["profileRef"]["revision"] = "2.0.0"
        package = package_for(other, self.plan)
        with self.assertRaises(PreflightError) as error:
            run(package)
        self.assertEqual(error.exception.code, "package.configuration")

    def test_archived_exception_and_unavailable_components_are_blocked(self):
        manifest = self.package["manifest"]
        request = json.loads(self.package["files"]["build-request.json"])
        archived = dict(self.plan, provenance=dict(self.plan["provenance"], archivedBinding="reference.v64"))
        with self.assertRaises(PreflightError) as error:
            check_policy(manifest, request, archived)
        self.assertEqual(error.exception.code, "package.archive")
        exceptional = copy.deepcopy(self.plan)
        exceptional["validation"]["records"][0]["result"]["policyOutcome"] = "allowedExperimental"
        with self.assertRaises(PreflightError):
            check_policy(manifest, request, exceptional)
        disabled = dict(self.plan, components=[{**row, "enabled": False} if row["id"] == "Camera_Frame" else row
                                              for row in self.plan["components"]])
        with self.assertRaises(PreflightError) as error:
            check_policy(manifest, request, disabled)
        self.assertEqual(error.exception.code, "package.targets")

    def test_real_partial_material_failure_cannot_prepare(self):
        request = copy.deepcopy(self.request)
        request["calculationPolicy"]["trialInputs"]["v64.LEATHER"] = 0.70
        partial = calculate_geometry_plan(request)
        self.assertEqual(partial["readiness"]["calculation"], "partial")
        with self.assertRaises(PreflightError) as error:
            run(package_for(request, partial))
        self.assertEqual(error.exception.code, "package.readiness")

    def test_registry_rejects_semantically_tampered_plane_binding(self):
        plan = copy.deepcopy(self.plan)
        sketch = next(op for op in plan["operations"] if op["kind"] == "sketchContour")
        planes = [op for op in plan["operations"] if op["kind"] == "createPlane"]
        sketch["dependsOn"] = [planes[1]["id"]]
        with self.assertRaisesRegex(GraphError, "incompatible geometry"):
            preflight_operations(plan, ["TPU_Case"], check_links)
