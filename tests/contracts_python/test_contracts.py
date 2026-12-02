import copy
import hashlib
import json
from pathlib import Path
import sys
import unittest

from jsonschema import Draft202012Validator


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "cad-engine"))

from case_studio_contracts import SCHEMAS, REGISTRY, validate_configuration, validate_contract


FIXTURES = json.loads(
    (ROOT / "tests/contracts/fixtures/cases.json").read_text(encoding="utf-8")
)


class Contracts(unittest.TestCase):
    def assert_issue(self, result, expected):
        self.assertFalse(result["ok"], result)
        self.assertIn(
            expected,
            [{"path": issue["path"], "code": issue["code"]} for issue in result["issues"]],
            result,
        )

    def test_meta_schemas_and_local_references(self):
        self.assertTrue(FIXTURES["synthetic"])
        self.assertEqual(21, len(SCHEMAS))
        self.assertTrue({"FusionBuildPackage", "FusionBridgeReport", "FusionNativeBodyReport"}.issubset(SCHEMAS))

        def refs(value):
            if isinstance(value, dict):
                if "$ref" in value:
                    yield value["$ref"]
                for child in value.values():
                    yield from refs(child)
            elif isinstance(value, list):
                for child in value:
                    yield from refs(child)

        for name, schema in SCHEMAS.items():
            with self.subTest(name=name):
                self.assertEqual("https://json-schema.org/draft/2020-12/schema", schema["$schema"])
                Draft202012Validator.check_schema(schema)
                resolver = REGISTRY.resolver(schema["$id"])
                for ref in refs(schema):
                    self.assertIsInstance(resolver.lookup(ref).contents, (dict, bool))

    def test_shared_valid_payloads(self):
        covered_elsewhere = {
            "Common", "CameraStrategyRegistry", "CaseValidationPolicy", "GeometryCalculationRequest",
            "GeometryPlan", "GeometryPlanDiagnostics", "GeometryLibraryManifest",
        }
        # The bridge suite validates both envelopes with a real GeometryPlan and BuildResult.
        covered_elsewhere.update({"FusionBuildPackage", "FusionBridgeReport", "FusionNativeBodyReport"})
        self.assertEqual(set(SCHEMAS) - covered_elsewhere, set(FIXTURES["valid"]))
        for name, value in FIXTURES["valid"].items():
            with self.subTest(contract=name):
                self.assertEqual(validate_contract(name, value), {"ok": True, "value": value})

    def test_shared_invalid_payloads(self):
        for item in FIXTURES["invalid"]:
            with self.subTest(case=item["id"]):
                name = item["contract"]
                value = FIXTURES["valid"][name] | item.get("patch", {})
                for key in item.get("omit", []):
                    del value[key]
                self.assert_issue(validate_contract(name, value), item["issue"])

    def test_shared_override_policy(self):
        for item in FIXTURES["policy"]:
            with self.subTest(case=item["id"]):
                result = validate_configuration(
                    FIXTURES["valid"]["CaseConfiguration"] | {"overrides": item["overrides"]},
                    FIXTURES["valid"]["ParameterCatalog"],
                    trusted_values=item.get("trustedValues"),
                    catalog_sha256=item.get("catalogSha256"),
                )
                if "issue" in item:
                    self.assert_issue(result, item["issue"])
                else:
                    self.assertTrue(result["ok"], result)

    def test_runtime_json_values(self):
        for invalid in (float("nan"), float("inf"), float("-inf")):
            self.assert_issue(
                validate_contract("PhoneProfile", {"x~/y": invalid}),
                {"code": "json.nonFinite", "path": "/x~0~1y"},
            )
        circular = []
        circular.append(circular)
        self.assert_issue(
            validate_contract("PhoneProfile", circular), {"code": "json.circular", "path": "/0"}
        )
        self.assert_issue(
            validate_contract("PhoneProfile", {"field": (1, 2)}),
            {"code": "json.invalidValue", "path": "/field"},
        )

    def test_catalog_cycles_and_duplicate_ids(self):
        catalog = copy.deepcopy(FIXTURES["valid"]["ParameterCatalog"])
        first, second = catalog["definitions"][:2]
        first["dependsOn"] = [second["id"], "synthetic.unknown"]
        catalog["definitions"].append(first | {"level": "advanced"})
        result = validate_configuration(FIXTURES["valid"]["CaseConfiguration"], catalog)
        self.assertFalse(result["ok"], result)
        self.assertEqual(
            {issue["code"] for issue in result["issues"]},
            {"dependency.cycle", "dependency.duplicate", "dependency.unknown"},
        )

    def test_legacy_catalog_source_and_edit_protection(self):
        data_path = ROOT / "packages/config-schema/src/data"
        catalog = json.loads((data_path / "current-parameter-catalog.json").read_text(encoding="utf-8"))
        self.assertTrue(validate_contract("ParameterCatalog", catalog)["ok"])
        audit_bytes = (ROOT / catalog["origin"]["file"]).read_bytes()
        self.assertEqual(catalog["origin"]["sha256"], hashlib.sha256(audit_bytes).hexdigest())
        audit = json.loads(audit_bytes)
        definitions = catalog["definitions"]
        self.assertEqual(166, len(definitions))
        self.assertEqual(
            [(entry["id"], entry["source"]) for entry in audit["parameters"]],
            [(entry["source"]["legacyId"], entry["source"]["location"]) for entry in definitions],
        )
        self.assertTrue(all(entry["editPolicy"] == "readOnly" for entry in definitions))
        configuration = FIXTURES["valid"]["CaseConfiguration"] | {
            "catalogRef": {"id": catalog["id"], "revision": catalog["revision"], "sha256": "a" * 64},
            "overrides": {"caseBody": {"fusion.wallThickness": 1.8}},
        }
        self.assert_issue(
            validate_configuration(configuration, catalog),
            {"code": "parameter.readOnly", "path": "/overrides/caseBody/fusion.wallThickness"},
        )
        planned = json.loads((data_path / "planned-features.json").read_text(encoding="utf-8"))
        self.assertTrue(validate_contract("PlannedFeatureCatalog", planned)["ok"])
        self.assertEqual(3, len(planned["features"]))


if __name__ == "__main__":
    unittest.main()
