"""Orchestrate only the base-body closure. All document and BRep work is adapter-owned."""

from datetime import datetime, timezone
import re

from .native_entities import EntityRegistry, NativeError
from .native_plan import COMPONENT, EXECUTOR_VERSION, ROOT
from .native_validation import component_row, initial_checks, measurement_rows, native_verdict
from .operations import NativeAdapter


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def safe_detail(error):
    message = " ".join(str(error).split())
    message = re.sub(r"(?:/(?:Users|home|private|tmp|var|Volumes|mnt|Applications)/|[A-Za-z]:[\\/])\S+", "[local path]", message)
    return message[:800] or type(error).__name__


def states_for(spec, states):
    rows = []
    selected = set(spec["selected"])
    for op in spec["operations"]:
        id_ = op["id"]
        executed = states.get(id_)
        blockers = [ref for ref in op["dependsOn"] if states.get(ref) in ("failed", "blocked")]
        if executed is None:
            executed = "blocked" if id_ in selected else "skipped"
        states[id_] = executed
        rows.append({"id": id_, "status": executed,
                     "blockedBy": blockers if executed == "blocked" else []})
    return rows


def execute_native(report, spec, adapter: NativeAdapter):
    request_id = report["result"]["requestId"]
    registry = EntityRegistry(request_id)
    errors = []
    states = {}
    actuals = {}
    checks = initial_checks()
    stage = "preparation"
    validation = "notRun"
    failed = "document"
    count = None
    try:
        document = adapter.new_document(request_id)
        stage = "document"
        for operation in spec["operations"]:
            id_ = operation["id"]
            if id_ not in spec["selected"]:
                continue
            failed = id_
            deps = [registry.resolve(key) for key in operation["dependsOn"]]
            binding = adapter.execute(operation, deps, spec, request_id)
            registry.record(id_, binding)
            if id_ == ROOT:
                registry.consume(spec["cavity"])
            states[id_] = "completed"
            stage = id_
        failed = "validation"
        stage = "validation"
        final = registry.resolve(ROOT)
        count, actuals, checks = adapter.measure(document, final.primary, spec, checks)
        validation = native_verdict(checks.values())
        if validation == "fail":
            raise NativeError("One or more primary BRep or comparison checks failed.")
    except (RuntimeError, ValueError, AttributeError, TypeError) as error:
        if failed in spec["selected"]:
            states[failed] = "failed"
        errors.append({"code": "native." + failed, "stage": "nativeBRep",
                       "message": safe_detail(error), "retryable": True})
        if failed == "validation" and validation != "fail":
            validation = "inconclusive"

    rows = states_for(spec, states)
    canonical_validation = "notRun" if validation == "inconclusive" else validation
    result = dict(report["result"])
    result.update({
        "finishedAt": now(), "status": "failed" if errors else "partial",
        "stages": [{**row, "status": canonical_validation} if row["stage"] == "nativeBRep" else row
                   for row in result["stages"]],
        "verification": {**result["verification"], "nativeBRep": canonical_validation},
        "components": [] if count is None else [component_row(count)],
        "errors": errors,
        "warnings": [{
            "code": "native.prototypeScope", "stage": "nativeBRep", "retryable": False,
            "message": "Base TPU body only. Engineering checks remain attached to the calculated plan.",
        }],
    })
    return {
        "type": "FusionNativeBodyReport", "schemaVersion": "1.0.0",
        "bridgeVersion": "1.1.0", "executorVersion": EXECUTOR_VERSION, "mode": "nativeBodyPrototype",
        "preflight": report, "nativeBuild": (
            "failed" if errors else "bodyBuilt" if validation == "pass" else "bodyBuiltUnverified"
        ),
        "nativeBRep": validation, "production": "blocked", "component": COMPONENT, "stage": stage,
        "runtime": adapter.runtime_info(), "operations": rows, "checks": list(checks.values()),
        "measurements": measurement_rows(spec["measurements"], actuals), "result": result,
    }
