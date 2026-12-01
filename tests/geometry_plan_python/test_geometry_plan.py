"""Contract, graph, numerical parity and the CLI execution boundary."""

import json
import os
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from scenarios import ROOT, REQUEST, make_request, matrix
from case_body_library import calculate_reference_case
from case_studio_contracts import validate_contract
from geometry_core import CubicBezier, Point2D

from geometry_plan import (
    calculate_geometry_plan, describe_geometry_library, diagnostics_for_plan, reference_for_plan, verify_identity,
)
from geometry_plan.canonical import digest
from geometry_plan.graph import check_links
from geometry_plan.resolution import InputError
from geometry_plan.serialization import curve


def find(plan, id_):
    return next(row for row in plan["validation"]["records"] if row["result"]["checkId"] == id_)


def geometry(plan, id_):
    return next(row["shape"] for row in plan["geometry"]["objects"] if row["id"] == id_)


def measurements(plan):
    return {row["id"]:row["value"] for row in plan["measurements"]}


def read_json(file):
    return json.loads(file.read_text())


class GeometryPipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nominal = calculate_geometry_plan(REQUEST)
        cls.archived = calculate_geometry_plan(make_request(archive=True))

    def test_generated_contracts_accept_plan_and_diagnostics(self):
        self.assertTrue(validate_contract("GeometryPlan", self.nominal)["ok"])
        self.assertTrue(validate_contract("GeometryPlanDiagnostics", diagnostics_for_plan(self.nominal))["ok"])
        malformed = deepcopy(self.nominal)
        malformed["geometry"]["objects"][0]["shape"]["segments"][0]["controlPoints"] = []
        self.assertFalse(validate_contract("GeometryPlan",malformed)["ok"])
        self.assertFalse(validate_contract("GeometryPlan",self.nominal | {"bRep":"pass"})["ok"])

    def test_component_and_stage_graph(self):
        plan = self.nominal
        solids = [row["id"] for row in plan["components"] if row["kind"] == "physicalPart"]
        self.assertEqual(["TPU_Case","Camera_Frame"],solids)
        check_links(plan)
        self.assertEqual(9,len(plan["components"]))
        self.assertTrue(all(row["nativeChecks"] or row["resultKind"] in (
            "component","plane","guide") for row in plan["operations"]))
        self.assertIn("unresolved", {row["status"] for row in plan["operations"]})
        stage = {row["id"]:row for row in plan["stages"]}["camera"]
        self.assertEqual(["strategy"],stage["dependsOn"])

    def test_graph_rejects_dangling_geometry_and_wrong_object_kind(self):
        bad = deepcopy(self.nominal)
        bad["operations"][0]["geometryRefs"] = ["missing"]
        with self.assertRaisesRegex(ValueError,"Unknown geometry"):
            check_links(bad)
        bad = deepcopy(self.nominal)
        geometry(bad,"body.profile.cavityTop")["planeRef"] = "phone.outline"
        with self.assertRaisesRegex(ValueError,"Unexpected geometry kind"):
            check_links(bad)

    def test_graph_rejects_operation_and_component_cycles(self):
        bad = deepcopy(self.nominal)
        bad["operations"][0]["dependsOn"] = [bad["operations"][-1]["id"]]
        with self.assertRaisesRegex(ValueError,"previous operation"):
            check_links(bad)
        bad = deepcopy(self.nominal)
        bad["components"][-1]["dependencies"] = ["Camera_Frame"]
        with self.assertRaisesRegex(ValueError,"cycle"):
            check_links(bad)

    def test_body_parity_with_existing_body_api(self):
        body = calculate_reference_case().plan
        dims = measurements(self.nominal)
        for index, suffix in enumerate(("width","height","depth")):
            self.assertEqual(body.body.bbox.size.coords[index],dims[f"body.{suffix}"])
        self.assertEqual(body.body.cavity.distance,geometry(self.nominal,"body.cavity")["distanceMm"])
        self.assertEqual(body.magnets.depth,dims["magsafe.depth"])
        self.assertEqual(body.magnets.rear_skin,dims["magsafe.rear_skin"])
        self.assertEqual(len(body.openings),len(self.nominal["geometry"]["body"]["openings"]))

    def test_contours_have_one_shared_source_and_explicit_primitive(self):
        plan = self.nominal
        obj = geometry(plan,"camera.aperture")
        self.assertTrue(obj["closed"])
        self.assertTrue(all(piece["kind"]=="cubicBezier" for piece in obj["segments"]))
        first = obj["segments"][0]
        cell = CubicBezier(*(Point2D(**p) for p in first["controlPoints"]))
        self.assertEqual(first,curve(cell))
        self.assertEqual("camera.aperture",geometry(plan,"camera.section.freeAperture")["contourRef"])
        self.assertEqual(geometry(plan,"camera.section.tpuCutInner")["contourRef"],
                         geometry(plan,"camera.section.tpuCutOuter")["contourRef"])
        self.assertEqual("camera.aperture",geometry(plan,"frame.surface")["apertureRef"])
        self.assertEqual("camera.stations",geometry(plan,"frame.surface")["stationProfileRef"])

    def test_v64_recomputed_rails_and_keepout_exception(self):
        archive, dynamic = self.archived,self.nominal
        old, new = (geometry(plan,"frame.surface") for plan in (archive,dynamic))
        self.assertEqual("pinnedV64Crest",old["heightLaw"]["source"])
        self.assertEqual("meridianLimitedCrest",new["heightLaw"]["source"])
        for ar, dy in zip(old["heightLaw"]["spanBezierDepthMm"],new["heightLaw"]["spanBezierDepthMm"],strict=True):
            for a,b in zip(ar,dy,strict=True):
                self.assertAlmostEqual(a,b,delta=1e-10)
        for plan,status in ((archive,"allowedExperimental"),(dynamic,"blocked")):
            flash = find(plan,"optics.flash.rear-flash")
            self.assertEqual("inconclusive",flash["evidence"]["status"])
            self.assertEqual("notRun",flash["result"]["status"])
            self.assertEqual("inconclusive",find(plan,"optics.lens.rear-camera-1")["evidence"]["status"])
            sub = find(plan,"keepout.dielectricThickness")
            self.assertEqual(("fail",status),(sub["result"]["status"],sub["result"]["policyOutcome"]))
            self.assertEqual("blocked",plan["readiness"]["experimental"])
            self.assertEqual("notRun",plan["readiness"]["physical"])
            self.assertEqual("blocked",plan["readiness"]["production"])
        self.assertNotEqual(reference_for_plan(archive),reference_for_plan(dynamic))

    def test_optical_parity_across_groove_depths(self):
        dynamic = self.nominal
        nominal = geometry(dynamic,"frame.surface")
        expected = {0.25:.08614897694729073,.35:.08586546894737879,.40:.08558714527888256}
        for depth,clearance in expected.items():
            with self.subTest(depth=depth):
                plan = dynamic if depth == .25 else calculate_geometry_plan(make_request({"engineering.grooveDepth":depth}))
                surface = geometry(plan,"frame.surface")
                self.assertEqual(nominal["heightLaw"],surface["heightLaw"])
                self.assertEqual(nominal["bevelLaw"],surface["bevelLaw"])
                self.assertEqual(geometry(dynamic,"camera.aperture"),geometry(plan,"camera.aperture"))
                self.assertAlmostEqual(depth,measurements(plan)["groove.depth"],delta=1e-10)
                screen = find(plan,"optics.flash.rear-flash.outer-screen")
                self.assertAlmostEqual(clearance,screen["result"]["measured"],delta=1e-9)
                self.assertEqual(["frame.surface"],screen["geometryRefs"])
                self.assertEqual("blocked",find(plan,"keepout.dielectricThickness")["result"]["policyOutcome"])
                self.assertEqual("notRun",find(plan,"verification.brep")["result"]["status"])

    def test_finish_and_magnets_can_be_independently_disabled(self):
        result = calculate_geometry_plan(make_request({
            "camera-system.magsafeEnabled":False,"camera-system.leatherEnabled":False,"camera-system.liningEnabled":False,
        }))
        enabled = {row["id"] for row in result["components"] if row["enabled"]}
        self.assertEqual({"TPU_Case","Camera_Frame","Phone_Reference"},enabled)
        self.assertEqual({row["id"] for row in result["components"] if row["buildStatus"]=="disabled"},{
            "MagSafe_Ring","MagSafe_Alignment","Outer_Leather","Inner_Lining","Outer_Adhesive","Inner_Adhesive",
        })
        self.assertIsNone(result["geometry"]["magSafe"])
        self.assertFalse(any(row["kind"] in ("formMagneticPocket","formFinishOpening") for row in result["operations"]))
        provenance = result["resolvedConfiguration"]["values"]["v64.LEATHER"]
        self.assertEqual(0.,provenance["value"])
        self.assertEqual("engineeringTrial",provenance["source"])
        self.assertIsNone(result["geometry"]["camera"]["liningOpeningRef"])

    def test_no_frame_dependencies_or_export_when_frame_disabled(self):
        request = make_request({"camera-system.frameEnabled":False})
        request["exportIntent"].append({"format":"stl","targetRole":"Camera_Frame"})
        result = calculate_geometry_plan(request)
        self.assertIsNone(result["geometry"]["camera"]["frameSurfaceRef"])
        self.assertIsNone(result["geometry"]["camera"]["frameOuterRef"])
        self.assertNotIn("Camera_Frame",{row["componentRef"] for row in result["operations"]})
        self.assertEqual("blocked",result["exportIntent"][-1]["state"])
        self.assertTrue(any(row["id"]=="op.case.cameraCut" for row in result["operations"]))

    def test_partials_retained_and_unavailable_dependencies_skip(self):
        for changes,stage,error in (
            ({"v64.LEATHER":.70},"materials","stack.envelope"),
            ({"camera-system.bevelWidth":1.5},"frame","frame.radialWeb"),
            ({"camera-system.strategy":"capsule"},"strategy","camera.strategyPlanned"),
        ):
            with self.subTest(stage=stage):
                plan = calculate_geometry_plan(make_request(changes))
                self.assertEqual("partial",plan["readiness"]["calculation"])
                self.assertIsNotNone(plan["geometry"]["body"])
                self.assertEqual("failed",{row["id"]:row["status"] for row in plan["stages"]}[stage])
                self.assertTrue(any(row["code"]==error for row in plan["diagnostics"]))
                self.assertFalse(any(row["id"] in ("op.case.cameraCut","op.frame.sweep") for row in plan["operations"]))
                self.assertIsNotNone(plan["geometry"]["magSafe"] if stage != "materials" else plan["geometry"]["body"])
                self.assertEqual("availableAsJson",plan["exportIntent"][0]["state"])
                self.assertEqual("blocked",plan["exportIntent"][1]["state"])
        bad = calculate_geometry_plan(make_request({"fusion.backThickness":.2}))
        self.assertEqual([],bad["operations"])
        self.assertEqual("failed",bad["readiness"]["calculation"])

    def test_material_stack_sources_and_local_finish_geometry(self):
        plan = self.nominal
        rows = {row["componentRef"]:row for row in plan["geometry"]["materials"]}
        self.assertEqual(.50,rows["Outer_Leather"]["thicknessMm"])
        self.assertEqual(.25,rows["Inner_Lining"]["thicknessMm"])
        self.assertIsNone(rows["Camera_Frame"]["thicknessMm"])
        self.assertEqual(rows["Outer_Leather"]["outerZMm"],-1.95)
        self.assertEqual(rows["Inner_Lining"]["geometryRefs"],rows["Inner_Adhesive"]["geometryRefs"])
        self.assertTrue(plan["geometry"]["camera"]["localLiningTrim"])

    def test_evidence_and_diagnostics_are_linked_to_findings(self):
        plan = self.nominal
        flash = find(plan,"optics.flash.rear-flash")
        self.assertIn("surfaceTU",flash["evidence"]["criticalSurface"])
        self.assertIn("validation.optics.flash.rear-flash",flash["measurementRefs"])
        self.assertEqual(plan["identity"]["inputSha256"],flash["evidence"]["configuration"])
        advisory = next(row for row in plan["diagnostics"] if row["code"]=="keepout.dielectricThickness")
        self.assertEqual("geometryPlan.keepout.dielectricThickness",advisory["messageKey"])
        coverage = {row["checkId"]:row["findingRefs"] for row in plan["validation"]["policyCoverage"]}
        self.assertIn("optics.flash.rear-flash",coverage["camera.flash"])
        self.assertEqual(["verification.brep"],coverage["camera.connectivity"])
        self.assertTrue({"geometry","optical","mechanical","spatialThickness","keepout","magSafe",
                        "manufacturing","nativeCAD","physical","rf"} <= {row["domain"] for row in plan["validation"]["records"]})

    def test_drawing_availability_changes_input_hash_and_cannot_grant_exception(self):
        with patch("geometry_plan.reference_drawing_evidence",return_value=(False,{"status":"inconclusive"})):
            plan = calculate_geometry_plan(make_request(archive=True))
        self.assertEqual("unavailable",plan["provenance"]["drawing"]["status"])
        keepout = find(plan,"keepout.dielectricThickness")
        self.assertEqual("fail",keepout["result"]["status"])
        self.assertNotIn("exception",keepout["result"])
        self.assertNotEqual(self.archived["identity"]["inputSha256"],plan["identity"]["inputSha256"])

    def test_semantic_replay_and_forged_plan_reference(self):
        request = dict(reversed(list(REQUEST.items())))
        request["calculationPolicy"] = {"mode":"engineering"}
        plan = calculate_geometry_plan(request)
        self.assertEqual(self.nominal,plan)
        self.assertTrue(verify_identity(plan))
        self.assertFalse(verify_identity(plan | {"diagnostics":[]}))
        with self.assertRaises(ValueError):
            reference_for_plan(plan | {"components":[]})

    def test_build_request_can_pin_plan_using_existing_contract(self):
        fixture = read_json(ROOT/"tests/contracts/fixtures/cases.json")["valid"]["BuildRequest"]
        result = fixture | {"geometryPlanRef":reference_for_plan(self.nominal)}
        self.assertTrue(validate_contract("BuildRequest",result)["ok"])
        result["geometryPlanRef"]["resultSha256"] = "bad"
        self.assertFalse(validate_contract("BuildRequest",result)["ok"])


class GeometryInputs(unittest.TestCase):
    def test_trusted_manifest_keeps_catalog_read_only(self):
        library = describe_geometry_library()
        self.assertTrue(validate_contract("GeometryLibraryManifest",library)["ok"])
        self.assertEqual("apple.iphone16",library["phones"][0]["reference"]["id"])
        self.assertEqual("universal-leather-case",library["template"]["id"])
        self.assertEqual("planned",library["mathematicalSupport"]["strategies"]["capsule"])
        self.assertEqual("planned",library["mathematicalSupport"]["strategies"]["customContour"])
        self.assertEqual(45,len(library["mathematicalSupport"]["bodyParameterIds"]))
        for catalog in ("parameterCatalog","cameraCatalog"):
            self.assertTrue(all(row["editPolicy"]=="readOnly" for row in library[catalog]["definitions"]))
        self.assertNotIn("fusion.phoneWidth",library["engineeringTrialInputs"])
        self.assertNotIn("camera-system.grooveDepth",library["engineeringTrialInputs"])
        self.assertIn("engineering.grooveDepth",library["engineeringTrialInputs"])

    def test_reference_identity_and_policy_forgery(self):
        codes = {
            "35":"configuration.profileRef","36":"configuration.templateRef","37":"parameter.readOnly",
            "38":"parameter.readOnly","39":"configuration.archiveScope","40":"parameter.readOnly",
            "41":"parameter.unsupported",
        }
        for label,request,library in matrix():
            key = label.split(".")[0]
            if key in codes:
                with self.subTest(label=label), self.assertRaises(InputError) as issue:
                    calculate_geometry_plan(request,library=library)
                self.assertEqual(codes[key],issue.exception.code)
        req = make_request()
        req["validationPolicy"]["sha256"] = "0"*64
        with self.assertRaisesRegex(InputError,"pinned template"):
            calculate_geometry_plan(req)

    def test_missing_and_moved_for_validation_keep_the_same_synthetic_geometry(self):
        select = [(req,lib) for label,req,lib in matrix() if label.startswith(("30.","31."))]
        moved, missing = [calculate_geometry_plan(req,library=lib) for req,lib in select]
        self.assertEqual(moved["geometry"],missing["geometry"])
        self.assertNotEqual(moved["identity"]["inputSha256"],missing["identity"]["inputSha256"])
        self.assertEqual("fail",find(moved,"optics.microphone.synthetic-mic")["evidence"]["status"])
        self.assertEqual("inconclusive",find(missing,"optics.microphone-source")["evidence"]["status"])
        self.assertEqual("inconclusive",find(missing,"optics.flash-source")["evidence"]["status"])

    def test_nonfinite_schema_values_and_nonboolean_flags(self):
        for value in (float("nan"),"on",1):
            with self.subTest(value=value), self.assertRaises(InputError):
                calculate_geometry_plan(make_request({"camera-system.frameEnabled":value}))
        invalid = make_request()
        invalid["schemaVersion"] = "2.0.0"
        with self.assertRaisesRegex(InputError,"was expected"):
            calculate_geometry_plan(invalid)

    def test_canonical_unicode_and_binary64_witness(self):
        fixture = read_json(ROOT/"tests/contracts/fixtures/geometry-identity.json")
        self.assertEqual(fixture["sha256"],digest(fixture["input"]))
        self.assertEqual(digest({"b":-0.0,"a":1}),digest({"a":1.0,"b":0}))
        self.assertNotEqual(digest(.1),digest(.10000000000000002))


class GeometryPlanCli(unittest.TestCase):
    def invoke(self, *arguments, input_=None):
        env = dict(os.environ,PYTHONPATH=str(ROOT/"cad-engine"))
        return subprocess.run([sys.executable,"-m","geometry_plan",*map(str,arguments)],cwd=ROOT,env=env,
                              input=input_,capture_output=True,text=True,check=False)

    def test_partial_geometry_still_returns_exit_zero_and_json(self):
        run = self.invoke("-",input_=json.dumps(make_request({"fusion.backThickness":.20})))
        self.assertEqual((0,""),(run.returncode,run.stderr))
        self.assertEqual("failed",json.loads(run.stdout)["readiness"]["calculation"])

    def test_cli_stdout_and_atomic_explicit_file(self):
        with TemporaryDirectory() as temp:
            output = Path(temp)/"diagnostics.json"
            run = self.invoke("-","--diagnostics-only","--output",output,
                              input_=json.dumps(make_request({"fusion.backThickness":.20})))
            self.assertEqual((0,"",""),(run.returncode,run.stdout,run.stderr))
            result = read_json(output)
            self.assertTrue(validate_contract("GeometryPlanDiagnostics",result)["ok"])
            self.assertEqual([output],list(Path(temp).iterdir()))

    def test_cli_structured_error_exit_codes(self):
        with TemporaryDirectory() as temp:
            for args,payload,expected,code in (
                (("-",),"{",2,"request.json"),
                (("-",),'{"x":0,"x":1}',2,"request.json"),
                (("--bogus",),None,2,"request.arguments"),
                ((Path(temp)/"absent",),None,3,"execution.failed"),
            ):
                with self.subTest(code=code):
                    run = self.invoke(*args,input_=payload)
                    self.assertEqual((expected,""),(run.returncode,run.stdout))
                    self.assertEqual(code,json.loads(run.stderr)["error"]["code"])

    def test_cli_describes_library_without_building(self):
        run = self.invoke("--describe")
        self.assertEqual((0,""),(run.returncode,run.stderr))
        self.assertEqual("GeometryLibraryManifest",json.loads(run.stdout)["type"])


if __name__ == "__main__":
    unittest.main()
