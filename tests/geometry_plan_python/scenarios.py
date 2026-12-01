"""Phase 2C.3D inputs through the same request path as the local CLI."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import argparse
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from time import perf_counter
import json
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/"cad-engine"))
sys.path.insert(0, str(ROOT/"tests/frame_geometry_python"))

from frame_fixtures import inputs
from camera_fixtures import calculate as footprint
from camera_geometry import CameraInputs
from case_studio_contracts import validate_contract
from geometry_plan import GeometryLibrary, calculate_geometry_plan, verify_identity
from geometry_plan.canonical import digest
from geometry_plan.resolution import InputError


REQUEST = json.loads((ROOT/"docs/architecture/examples/geometry-request.json").read_text())
REGRESSION = json.loads(Path(__file__).with_name("phase-2c3d-findings.json").read_text())
REJECTIONS = {
    "35":"configuration.profileRef","36":"configuration.templateRef","37":"parameter.readOnly",
    "38":"parameter.readOnly","39":"configuration.archiveScope","40":"parameter.readOnly",
    "41":"parameter.unsupported",
}


class SyntheticLibrary(GeometryLibrary):
    """Register a fictitious profile transparently in this test process only."""

    def __init__(self, profile, validation_profile=None):
        super().__init__()
        self.profile = profile
        self.validation_profile = validation_profile
        self.profile_ref = {"id":profile["identity"]["id"],"revision":profile["profileRevision"],
                            "sha256":digest(profile)}
        assert validate_contract("PhoneProfile", profile)["ok"]

    def load(self, configuration, validation_policy):
        assert configuration["profileRef"] == self.profile_ref
        real = deepcopy(configuration)
        real["profileRef"] = REQUEST["configuration"]["profileRef"]
        loaded = super().load(real, validation_policy)
        return replace(loaded, profile=self.profile, synthetic=True, validation_profile=self.validation_profile)


def make_request(trial=None, *, archive=False, library=None):
    request = deepcopy(REQUEST)
    request["calculationPolicy"]["trialInputs"] = trial or {}
    if archive:
        request["calculationPolicy"]["mode"] = "reference"
        request["configuration"] = json.loads((ROOT/"case-configurations/iphone16-v64-experimental/1.0.0.json").read_text())
    if library:
        request["configuration"]["profileRef"] = library.profile_ref.copy()
    return request


def manual(width,height,x,y):
    return {"engineering.manualOpening":{"width":width,"height":height,"center":{"x":x,"y":y}}}


def matrix():
    nominal = footprint(inputs(),CameraInputs())
    bounds = nominal.plan.aperture.bounds()
    width,height = bounds.size.coords
    x,y = bounds.minimum.lerp(bounds.maximum,.5).coords
    fake = inputs(3)[0]
    synthetic = SyntheticLibrary(fake)
    moved, missing = deepcopy(fake), deepcopy(fake)
    moved["microphones"][0]["center"]["x"] = 75.
    missing["microphones"] = []
    missing["cameraPlatforms"][0]["flashes"] = []

    yield "01.archive", make_request(archive=True), None
    yield "02.wider", make_request(manual(width+.75,height,x+.375,y)), None
    yield "03.taller", make_request(manual(width,height+.55,x,y)), None
    yield "04.flash-extension", make_request({"camera-system.asymmetricContour":{"flashExtension":.65,"stations":120}}), None
    yield "05.shift", make_request(manual(width,height,x+.08,y+.04)), None
    for label, radius in (("06.rounded-R3",3.),("07.rounded-R5.5",5.5)):
        trial = manual(38.,26.,41.,28.) | {"camera-system.cornerRadius":radius}
        yield label, make_request(trial,library=synthetic), synthetic
    trials = (
        ("08.wall",{"camera-system.frameWallThickness":.76}),
        ("09.groove-035",{"engineering.grooveDepth":.35}),
        ("10.groove-040",{"engineering.grooveDepth":.40}),
        ("11.leather-070",{"v64.LEATHER":.70}),
        ("12.tpu-110",{"fusion.backThickness":1.10}),
        ("13.axial-play",{"camera-system.axialFitClearance":.07}),
        ("14.groove-manual-too-wide",{"engineering.grooveWidth":1.64}),
        ("15.flanges",{"camera-system.innerFlangeThickness":.20,"camera-system.outerFlangeThickness":.205}),
        ("16.crest-max",{"camera-system.frameHeight":1.83}),
        ("17.crest-min",{"engineering.frameMinimumHeight":.28}),
        ("18.bevel-angle",{"camera-system.bevelAngle":12.}),
        ("19.bevel-off",{"camera-system.innerBevelEnabled":False}),
        ("20.leather-off",{"camera-system.leatherEnabled":False}),
        ("21.lining-off",{"camera-system.liningEnabled":False}),
        ("22.frame-off",{"camera-system.frameEnabled":False}),
        ("23.bevel-web",{"camera-system.bevelWidth":1.50}),
        ("24.groove-too-narrow",{"engineering.grooveWidth":1.50}),
        ("25.strip",{"engineering.additionalSections":[{"role":"unsupportedLargeRing","z":-1.4,"offset":7.0}]}),
        ("26.leather-060",{"v64.LEATHER":.60}),
        ("27.groove-crest",{"engineering.grooveWidth":1.64,"engineering.frameMinimumHeight":.25}),
        ("28.uniform-high",{"camera-system.variableHeightProfile":"uniform","camera-system.frameHeight":3.68,
                            "engineering.heightDatum":"rearGlass"}),
        ("29.lower-flange",{"camera-system.innerFlangeThickness":.30}),
    )
    for label, trial in trials:
        yield label, make_request(trial), None
    for label, profile in (("30.synthetic-mic",moved),("31.synthetic-missing",missing)):
        library = SyntheticLibrary(fake, validation_profile=profile)
        yield label, make_request({"camera-system.frameEnabled":False},library=library), library
    yield "32.dynamic-nominal", make_request(), None
    yield "33.magsafe-off", make_request({"camera-system.magsafeEnabled":False}), None
    yield "34.planned-strategy", make_request({"camera-system.strategy":"capsule"}), None
    request = make_request()
    request["configuration"]["profileRef"]["id"] = "test.unknown"
    yield "35.unknown-phone", request, None
    request = make_request()
    request["configuration"]["templateRef"]["revision"] = "9.0.0"
    yield "36.template-version", request, None
    yield "37.factory-override", make_request({"fusion.phoneWidth":72.}), None
    yield "38.derived-override", make_request({"camera-system.grooveDepth":.35}), None
    yield "39.inherit-exception", make_request({"engineering.grooveDepth":.35},archive=True), None
    request = make_request()
    request["configuration"]["overrides"] = {"caseBody":{"fusion.backThickness":1.10}}
    yield "40.invalid-configuration", request, None
    yield "41.planned-frame-material", make_request({"camera-system.frameMaterial":"PLA"}), None
    yield "42.planned-custom-contour", make_request({"camera-system.strategy":"customContour"}), None


def summary(label, plan, seconds, repeated):
    geometry = plan["geometry"]
    checks = plan["validation"]["records"]
    ids = {row["result"]["checkId"]:row for row in checks}
    details = plan["validation"]["details"]
    flash = details.get("optics", {}).get("optics.flash.rear-flash",{})
    meridian = flash.get("documentedMeridian")
    keepout = ids.get("keepout.dielectricThickness",{})
    return {
        "scenario":label,"seconds":seconds,"sizeBytes":len(json.dumps(plan,ensure_ascii=True,allow_nan=False,
                                                                       separators=(",",":")).encode())+1,
        "identity":plan["identity"],"deterministic":repeated,"readiness":plan["readiness"],
        "components":[row["id"] for row in plan["components"] if row["enabled"]],
        "objects":len(geometry["objects"]),"operations":len(plan["operations"]),
        "measurements":len(plan["measurements"]),"engineeringChecks":len(checks),
        "statuses":dict(Counter(row["evidence"]["status"] for row in checks)),
        "strategy":geometry["camera"]["strategy"] if geometry["camera"] else None,
        "flashLowerMm":flash.get("lowerMm"),"meridianMm":meridian["clearanceMm"] if meridian else None,
        "keepout2":keepout.get("result",{}).get("status"),
        "keepoutOutcome":keepout.get("result",{}).get("policyOutcome"),
        "errors":[row["code"] for row in plan["diagnostics"] if row["severity"]=="error"],
    }


def evaluate(entry):
    label,request,library = entry
    index = label.split(".")[0]
    start = perf_counter()
    try:
        plan = calculate_geometry_plan(request,library=library)
    except InputError as error:
        assert REJECTIONS.get(index) == error.code, label
        try:
            calculate_geometry_plan(request,library=library)
        except InputError as repeated:
            assert (repeated.code, repeated.path, str(repeated)) == (error.code,error.path,str(error))
        else:
            raise AssertionError("Input was accepted on replay.")
        return {"scenario":label,"inputError":error.code,"path":error.path,"deterministic":True}
    elapsed = perf_counter()-start
    assert index not in REJECTIONS, label
    assert verify_identity(plan)
    repeat = calculate_geometry_plan(request,library=library)
    assert plan == repeat, label
    assert any(row["id"]=="TPU_Case" for row in plan["components"])
    assert plan["readiness"]["production"] == "blocked"
    assert plan["readiness"]["nativeCAD"] in ("blocked","pending")
    row = summary(label,plan,elapsed,True)
    if index in REGRESSION:
        assert row["statuses"] == REGRESSION[index]["counts"], label
        assert row["readiness"]["engineering"] == REGRESSION[index]["health"], label
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive.")
    if args.jobs == 1:
        for row in map(evaluate,matrix()):
            print(json.dumps(row,allow_nan=False),flush=True)
    else:
        with ProcessPoolExecutor(args.jobs) as workers:
            for row in workers.map(evaluate,list(matrix())):
                print(json.dumps(row,allow_nan=False),flush=True)


if __name__ == "__main__":
    main()
