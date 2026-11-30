from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT/"cad-engine"))

from case_body_library import calculate_reference_case
from reference_library import DATA, _read_contract, load_reference
from case_studio_contracts import validate_configuration


class CaseBodyIntegration(unittest.TestCase):
    def test_reference_uses_the_verified_phase_2b_snapshot(self):
        built = calculate_reference_case()
        self.assertTrue(built.ok,built.errors)
        plan = built.plan
        self.assertEqual(plan.case_reference_id,"iphone16-v64-experimental")
        self.assertAlmostEqual(plan.body.bbox.size.x,74.23)
        self.assertAlmostEqual(plan.magnets.local_material_total,1.90)
        self.assertEqual(plan.archived_keepout2,"fail")
        self.assertEqual(plan.native_verification,"notRun")
        self.assertEqual(plan.physical_verification,"notRun")
        self.assertEqual(len(plan.openings),3)

    def test_trial_and_contract_edit_have_distinct_authorization(self):
        snapshot = load_reference()
        config = snapshot.configuration
        catalog,digest = _read_contract(ROOT,DATA/"current-parameter-catalog.json",
                                        "ParameterCatalog",config["catalogRef"])
        public = {**config,"overrides":{"caseBody":{"fusion.wallThickness":1.8}}}
        status = validate_configuration(public,catalog,catalog_sha256=digest)
        self.assertFalse(status["ok"])
        self.assertIn("parameter.readOnly",[issue["code"] for issue in status["issues"]])
        trial = calculate_reference_case(trial_changes={"fusion.wallThickness":1.8})
        self.assertTrue(trial.ok,trial.errors)
        self.assertAlmostEqual(trial.plan.body.wall_thickness,1.8)
        self.assertIn("case.trial",[warning.code for warning in trial.warnings])
        self.assertEqual(config["overrides"],{})
