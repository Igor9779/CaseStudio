"""Case Studio Build Package verification. This module never imports adsk."""

import hashlib
import json
import re
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from case_studio_contracts import validate_contract
from geometry_plan.canonical import digest
from geometry_plan.graph import check_links

from .coordinates import FusionCoordinates
from .operations import GraphError, preflight_operations

VERSION = "1.0.0"
ENGINE_VERSION = "1.0.0"
MAX_PACKAGE = 8 * 1024 * 1024
MAX_REPORT = 64 * 1024
FILES = {"build-request.json": "BuildRequest", "geometry-plan.json": "GeometryPlan"}
LOCAL_PATH = re.compile(r"""(?:^|[\s"'=:(])(?:/(?:Users|home|private|tmp|var|Volumes|mnt|Applications)/|[A-Za-z]:[/\\])""")


class PreflightError(ValueError):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def require(condition, code, message):
    if not condition:
        raise PreflightError(code, message)


def unique_object(pairs):
    document = {}
    for key, value in pairs:
        require(key not in document, "package.duplicate", "Duplicate JSON property.")
        document[key] = value
    return document


def invalid_constant(_value):
    raise PreflightError("package.json", "The JSON contains a non-finite number.")


def decode(data):
    try:
        return json.loads(data, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except (UnicodeError, json.JSONDecodeError, RecursionError, OverflowError) as error:
        raise PreflightError("package.json", "Expected well-formed JSON.") from error


def contract(name, document):
    checked = validate_contract(name, document)
    if not checked["ok"]:
        issue = checked["issues"][0]
        raise PreflightError("package.contract", f"{name} failed at {issue['path'] or '/'}. ({issue['code']})")
    return checked["value"]


def read_package(raw):
    require(0 < len(raw) <= MAX_PACKAGE, "package.size", "Build Package exceeds 8 MiB or is empty.")
    package = contract("FusionBuildPackage", decode(raw.decode("utf-8", errors="strict")))
    manifest = package["manifest"]
    payload = {}
    for filename, name in FILES.items():
        text = package["files"][filename]
        encoded = text.encode("utf-8")
        pin = manifest["files"][filename]
        require(len(encoded) == pin["bytes"] and hashlib.sha256(encoded).hexdigest() == pin["sha256"],
                "package.fileHash", f"The byte length or hash differs for {filename}.")
        require(not LOCAL_PATH.search(text), "package.localPath", "The package contains a local absolute path.")
        payload[filename] = contract(name, decode(text))
    return manifest, payload["build-request.json"], payload["geometry-plan.json"]


def plan_reference(plan):
    return {
        "schemaVersion": plan["schemaVersion"], "engineVersion": plan["engineVersion"],
        "inputSha256": plan["identity"]["inputSha256"], "resultSha256": plan["identity"]["resultSha256"],
    }


@lru_cache(maxsize=1)
def published_pins():
    root = Path(__file__).resolve().parents[3]
    configuration = contract(
        "CaseConfiguration",
        decode((root / "case-configurations/iphone16-v64-experimental/1.0.0.json").read_text(encoding="utf-8")),
    )
    template = contract(
        "CaseTemplate",
        decode((root / "case-templates/universal-leather-case/1.0.0.json").read_text(encoding="utf-8")),
    )
    return {key: configuration[key] for key in ("profileRef", "templateRef", "catalogRef")} | {
        "validationPolicy": template["validationPolicyRef"],
    }


def verify_binding(manifest, request, plan):
    pin = plan_reference(plan)
    config, inputs = request["configuration"], plan["input"]
    require(
        request["requestId"] == manifest["requestId"] and request["projectVersionId"] == "draft." + manifest["calculationJobId"]
        and request["workspaceId"] == "local.case-studio"
        and request.get("geometryPlanRef") == manifest["geometryPlanRef"] == pin
        and request["engineVersion"] == pin["engineVersion"] == ENGINE_VERSION
        and request["inputSha256"] == plan["validation"]["configuration"] == pin["inputSha256"],
        "package.binding", "BuildRequest is not bound to this GeometryPlan or supported engine.",
    )
    require(
        all(config[key] == inputs[key] for key in ("profileRef", "templateRef", "catalogRef"))
        and digest(config) == inputs["configurationSha256"] == request["configurationSha256"],
        "package.configuration", "The calculated configuration or its references differ.",
    )
    require(all(inputs[key] == value for key, value in published_pins().items()),
            "package.library", "The phone, template, catalog or validation policy differs from the published library.")
    original = {
        "type": "GeometryCalculationRequest", "schemaVersion": plan["schemaVersion"],
        "configuration": config, "calculationPolicy": inputs["calculationPolicy"],
        "validationPolicy": inputs["validationPolicy"],
        "exportIntent": [row["target"] for row in plan["exportIntent"]],
    }
    contract("GeometryCalculationRequest", original)
    require(
        digest(original) == manifest["calculationRequestSha256"]
        and digest({"schemaVersion": plan["schemaVersion"], "engineVersion": plan["engineVersion"],
                    "request": original, "provenance": plan["provenance"]}) == pin["inputSha256"],
        "package.inputHash", "The original calculation request or provenance hash differs.",
    )
    unsigned = {**plan, "identity": {k: v for k, v in plan["identity"].items() if k != "resultSha256"}}
    require(digest(unsigned) == pin["resultSha256"], "package.resultHash", "GeometryPlan result SHA-256 differs.")
    return pin


def check_policy(manifest, request, plan):
    config, readiness = request["configuration"], plan["readiness"]
    require(
        request["mode"] == "experimental" and request["requestedStages"] == ["schema"]
        and not (request["requestedChecks"] or request["exportTargets"] or request["experimentalExceptions"]),
        "package.policy", "Only explicitly acknowledged experimental preflight is supported.",
    )
    require(
        plan["input"]["calculationPolicy"]["mode"] == "engineering" and "reference" not in config
        and not config["overrides"] and plan["provenance"]["archivedBinding"] is None
        and (plan["resolvedConfiguration"] or {}).get("synthetic") is False
        and not any("exception" in row["result"] or row["result"]["policyOutcome"] == "allowedExperimental"
                    for row in plan["validation"]["records"]),
        "package.archive", "Archived, synthetic and exception-bearing calculations are unavailable for preflight.",
    )
    require(
        (readiness["calculation"], readiness["completeness"], readiness["geometry"], readiness["production"])
        == ("complete", "complete", "pass", "blocked") and plan["geometry"]["body"] is not None,
        "package.readiness", "Preflight needs a complete geometry-pass engineering calculation.",
    )
    available = {row["id"] for row in plan["components"] if row["enabled"] and row["kind"] == "physicalPart"}
    require(set(manifest["targetComponents"]).issubset(available), "package.targets", "A selected physical component is disabled.")


def iso_now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def preflight_and_plan(raw):
    started = iso_now()
    try:
        manifest, request, plan = read_package(raw)
        pin = verify_binding(manifest, request, plan)
        check_policy(manifest, request, plan)
        FusionCoordinates.require_frame(plan["coordinateSystem"])
        operations = preflight_operations(plan, manifest["targetComponents"], check_links)
    except PreflightError:
        raise
    except GraphError as error:
        raise PreflightError("package.graph", str(error)) from error
    except (ValueError, RecursionError, OverflowError) as error:
        raise PreflightError("package.invalid", "The package cannot be verified in the canonical coordinate or JSON model.") from error
    not_run = ("mathematics", "nativeBRep", "physicalFit", "export")
    report = contract("FusionBridgeReport", {
        "type": "FusionBridgeReport", "schemaVersion": VERSION, "bridgeVersion": VERSION,
        "manifestSha256": digest(manifest), "geometryPlanRef": pin, "preflight": "pass",
        "nativeBuild": "notRun", "operations": operations,
        "result": {
            "type": "BuildResult", "schemaVersion": VERSION, "requestId": request["requestId"],
            "projectVersionId": request["projectVersionId"], "engineVersion": request["engineVersion"],
            "inputSha256": request["inputSha256"], "mode": request["mode"], "status": "partial",
            "startedAt": started, "finishedAt": iso_now(),
            "stages": [{"stage": "schema", "status": "pass"}] + [{"stage": stage, "status": "notRun"} for stage in not_run],
            "verification": {"schema": "pass", "mathematics": "notRun", "nativeBRep": "notRun", "physicalFit": "notRun"},
            "resolvedParameters": [], "components": [], "checks": [], "exports": [], "errors": [],
            "warnings": [{
                "code": "bridge.nativeNotRun", "stage": "nativeBRep", "retryable": False,
                "message": "Package and graph checked. Phase 5.1 leaves native operations unimplemented.",
            }],
        },
    })
    return report, manifest, plan


def preflight(raw):
    report, _, _ = preflight_and_plan(raw)
    return report
