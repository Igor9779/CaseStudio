"""Read the pinned Phase 2B library and resolve its vetted offline camera reference."""

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from case_studio_contracts import validate_configuration, validate_contract


ROOT = Path(__file__).resolve().parents[1]
DATA = Path("packages/config-schema/src/data")
REFERENCE_ID = "iphone16-v64-experimental"
REFERENCE_REVISION = "1.0.0"
TEMPLATE_ID = "universal-leather-case"


class ReferenceError(ValueError):
    def __init__(self, code, message):
        self.code = code
        super().__init__(message)


@dataclass(frozen=True)
class ResolvedReference:
    profile: dict
    template: dict
    configuration: dict
    camera_strategy: str
    geometry: dict
    audit: dict


def _read(root, path, sha256=None):
    path = root / path
    if not path.resolve().is_relative_to(root):
        raise ReferenceError("reference.path", f"File is outside the library: {path.name}")
    try:
        raw = path.read_bytes()
    except OSError as error:
        raise ReferenceError("reference.missing", f"Library file unavailable: {path.name}") from error
    digest = hashlib.sha256(raw).hexdigest()
    if sha256 is not None and digest != sha256:
        raise ReferenceError("reference.hash", f"SHA-256 differs for {path.name}.")
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError) as error:
        raise ReferenceError("reference.shape", f"Invalid JSON in {path.name}.") from error
    if not isinstance(data, dict):
        raise ReferenceError("reference.shape", f"Expected a JSON object in {path.name}.")
    return data, digest


def _checked(name, data):
    result = validate_contract(name, data)
    if not result["ok"]:
        first = result["issues"][0]
        raise ReferenceError("reference.schema", f"{name} {first['path']}: {first['code']}")
    return data


def _read_contract(root, path, name, reference=None):
    data, digest = _read(root, path, reference["sha256"] if reference else None)
    _checked(name, data)
    if reference:
        if name == "PhoneProfile":
            identity, revision = data["identity"]["id"], data["profileRevision"]
        else:
            identity, revision = data["id"], data["revision"]
        if identity != reference["id"] or revision != reference["revision"]:
            raise ReferenceError("reference.identity", f"Identity or revision differs for {name}.")
    return data, digest


def _unique(items, field):
    result = {item[field]: item for item in items}
    if len(result) != len(items):
        raise ReferenceError("reference.duplicate", f"Repeated {field} in the library.")
    return result


def _check_profile_evidence(root, profile):
    sources = _unique(profile["sources"], "id")
    evidence = _unique(profile["evidence"], "id")
    for item in sources.values():
        if "file" in item:
            _read(root, item["file"], item["sha256"])

    def visit(value):
        if isinstance(value, dict):
            if "evidenceRef" in value and value["evidenceRef"] not in evidence:
                raise ReferenceError("reference.evidence", "Phone geometry references unknown evidence.")
            if "sourceId" in value and value["sourceId"] not in sources:
                raise ReferenceError("reference.evidence", "Phone evidence references an unknown source.")
            for child in value.values():
                visit(child)
        elif isinstance(value, list):
            for child in value:
                visit(child)

    visit(profile)
    return sources


def resolve_camera_strategy(requested, profile, profile_ref, registry, mode):
    """Select only a strategy with a pinned reference for this exact profile."""
    if (
        profile["identity"]["id"] != profile_ref["id"]
        or profile["profileRevision"] != profile_ref["revision"]
    ):
        raise ReferenceError("reference.identity", "Camera strategy received a different phone profile.")
    entries = _unique(registry["strategies"], "id")
    if requested not in entries:
        raise ReferenceError("strategy.unknown", f"Unknown camera strategy {requested}.")
    candidates = entries.values() if requested == "auto" else [entries[requested]]
    matches = []
    for entry in candidates:
        if entry["implementation"] != "implemented":
            continue
        if any(profile["capabilities"].get(key) != "present" for key in entry["requiredCapabilities"]):
            continue
        matches.extend(
            (entry["id"], binding["geometryProfile"])
            for binding in entry["references"]
            if binding["profileRef"] == profile_ref and binding["mode"] == mode
        )
    if not matches:
        raise ReferenceError("strategy.unsupported", "No vetted camera strategy for this profile and mode.")
    if len(matches) > 1:
        raise ReferenceError("strategy.ambiguous", "Multiple camera references match. Select a strategy.")
    return matches[0]


def _validate_audit(reference, geometry, audit, sources):
    gates = audit["mandatory_geometry"]
    known_drawing = {
        source["sha256"] for source in sources.values() if source["kind"] == "manufacturerDrawing"
    }
    if (
        geometry["model"] != reference["legacyModelId"] or audit["model"] != reference["legacyModelId"]
        or geometry["report_sha256"] != reference["engineeringAudit"]["sha256"]
        or geometry["source_sha256"] != audit["source_sha256"]
        or audit["source_sha256"] not in known_drawing
        or audit["status"] != "offline_mandatory_pass_native_pending"
        or audit["fusion_executed"] or geometry["gates"] != gates
        or not gates or any(value is not True for value in gates.values())
    ):
        raise ReferenceError("reference.audit", "Legacy profile and mandatory audit disagree.")
    shape = {key: geometry[key] for key in ("base", "normals", "crest", "plateau_radius")}
    digest = hashlib.sha256(json.dumps(shape, separators=(",", ":"), allow_nan=False).encode()).hexdigest()
    if digest != audit["geometry_sha256"]:
        raise ReferenceError("reference.audit", "Numerical camera profile does not match the audit.")
    if not len(shape["base"]) == len(shape["normals"]) == len(shape["crest"]) >= 4:
        raise ReferenceError("reference.geometry", "Camera sweep rows do not share one station index.")


def _validate_policy(reference, policy, audit):
    checks = _unique(reference["checks"], "checkId")
    required = _unique(policy["requiredChecks"], "id")
    exceptions = _unique(policy["experimentalExceptions"], "id")
    gates = audit["mandatory_geometry"]
    legacy_gates = [row["legacyGate"] for row in required.values() if "legacyGate" in row]
    if set(checks) != set(required) or sorted(legacy_gates) != sorted(gates):
        raise ReferenceError("reference.checks", "The reference must report all checks and legacy gates.")
    for check_id, result in checks.items():
        rule = required[check_id]
        if rule["category"] != result["category"] or result["policyOutcome"] == "blocked":
            raise ReferenceError("reference.checks", f"Invalid result for {check_id}.")
        if "legacyGate" in rule and (result["stage"], result["status"]) != ("mathematics", "pass"):
            raise ReferenceError("reference.checks", f"Missing archived result for {check_id}.")
        if "legacyGate" not in rule and result["status"] == "pass":
            raise ReferenceError("reference.checks", f"No archived evidence for passing {check_id}.")
        waived = result.get("exception")
        if waived:
            policy_exception = exceptions.get(waived["id"])
            if (
                policy_exception is None or waived["checkId"] != check_id
                or policy_exception["checkId"] != check_id
                or policy_exception["mode"] != reference["mode"]
                or policy_exception["referenceConfigurationId"] != reference["id"]
                or policy_exception["evidence"] != reference["engineeringAudit"]
            ):
                raise ReferenceError("reference.exception", f"Unapproved exception for {check_id}.")
    rf = audit["keepout_2"]
    dielectric = checks["keepout.dielectricThickness"]
    if (
        rf["status"] != "violated_advisory_only" or rf["uniform_dielectric_thickness_passed"] is not False
        or dielectric["status"] != "fail" or dielectric["policyOutcome"] != "allowedExperimental"
        or "v64.engineering-audit" not in dielectric["exception"]["evidenceRefs"]
    ):
        raise ReferenceError("reference.exception", "Keepout 2 failure and its evidence must remain visible.")


def load_reference(root=ROOT, *, mode="experimental"):
    """Validate and return one immutable-by-hash snapshot. No Fusion APIs are imported."""
    root = Path(root).resolve()
    config, _ = _read_contract(
        root, Path("case-configurations") / REFERENCE_ID / f"{REFERENCE_REVISION}.json",
        "CaseConfiguration",
    )
    reference = config.get("reference")
    if not reference or (reference["id"], reference["revision"]) != (REFERENCE_ID, REFERENCE_REVISION):
        raise ReferenceError("reference.identity", "Reference configuration identity differs.")
    phone_ref, template_ref = config["profileRef"], config["templateRef"]
    if template_ref["id"] != TEMPLATE_ID:
        raise ReferenceError("reference.identity", "Reference does not use the universal template.")
    profile, _ = _read_contract(
        root, Path("phone-profiles") / phone_ref["id"] / f"{phone_ref['revision']}.json",
        "PhoneProfile", phone_ref,
    )
    sources = _check_profile_evidence(root, profile)
    template_dir = Path("case-templates") / template_ref["id"]
    template, _ = _read_contract(
        root, template_dir / f"{template_ref['revision']}.json", "CaseTemplate", template_ref,
    )
    if mode != reference["mode"] or mode not in template["supportedModes"]:
        raise ReferenceError("reference.mode", "This reference is available only in its audited mode.")
    if any(profile["capabilities"].get(key) != "present" for key in template["requiredCapabilities"]):
        raise ReferenceError("reference.capability", "The profile lacks a required template capability.")
    if config["catalogRef"] != template["catalogRef"] or config["overrides"]:
        raise ReferenceError("reference.inputs", "Published V6.4 uses the fixed audited inputs.")
    catalog, catalog_digest = _read_contract(
        root, DATA / "current-parameter-catalog.json", "ParameterCatalog", template["catalogRef"],
    )
    if not validate_configuration(config, catalog, catalog_sha256=catalog_digest)["ok"]:
        raise ReferenceError("reference.inputs", "Configuration is incompatible with the trusted catalog.")
    registry, _ = _read_contract(
        root, DATA / "camera-strategies.json", "CameraStrategyRegistry", template["cameraStrategyRegistryRef"],
    )
    controls, _ = _read_contract(
        root, DATA / "camera-parameter-catalog.json", "ParameterCatalog", template["cameraParameterCatalogRef"],
    )
    control_ids = _unique(controls["definitions"], "id")
    if any(control not in control_ids for item in registry["strategies"] for control in item["controls"]):
        raise ReferenceError("reference.controls", "Strategy references an unknown camera control.")
    if reference["requestedCameraStrategy"] != template["strategies"]["camera"]:
        raise ReferenceError("reference.strategy", "Reference and template request different strategies.")
    strategy, geometry_pin = resolve_camera_strategy(
        reference["requestedCameraStrategy"], profile, phone_ref, registry, mode
    )
    if strategy != reference["resolvedCameraStrategy"] or geometry_pin != reference["geometryProfile"]:
        raise ReferenceError("reference.strategy", "Selected camera reference does not match the snapshot.")
    if set(reference["features"]) != {"magsafe", "leather", "lining", "camera-frame"}:
        raise ReferenceError("reference.features", "This feature combination has no vetted camera reference.")
    if reference["verification"] != {
        "schema": "pass", "mathematics": "pass", "nativeBRep": "notRun", "physicalFit": "notRun",
    }:
        raise ReferenceError("reference.verification", "The imported audit only certifies offline results.")
    policy_ref = template["validationPolicyRef"]
    policy, _ = _read_contract(
        root, template_dir / "validation-policy" / f"{policy_ref['revision']}.json",
        "CaseValidationPolicy", policy_ref,
    )
    geometry, _ = _read(root, geometry_pin["path"], geometry_pin["sha256"])
    audit_pin = reference["engineeringAudit"]
    audit, _ = _read(root, audit_pin["path"], audit_pin["sha256"])
    _validate_audit(reference, geometry, audit, sources)
    _validate_policy(reference, policy, audit)
    return ResolvedReference(profile, template, config, strategy, geometry, audit)


if __name__ == "__main__":
    reference = load_reference()
    model = reference.configuration["reference"]
    print(
        f"{reference.profile['identity']['id']} / {reference.template['id']} / "
        f"{model['id']}: {reference.camera_strategy}, "
        f"{len(reference.geometry['crest'])} sweep stations, "
        f"{len(reference.audit['mandatory_geometry'])} archived offline gates, Keepout 2 failed."
    )
