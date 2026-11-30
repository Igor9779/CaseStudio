"""Offline JSON Schema validation and override policy for Case Studio v1."""

import json
import math
from pathlib import Path

from jsonschema import Draft202012Validator
from referencing import Registry, Resource


SCHEMA_DIR = Path(__file__).resolve().parents[1] / "packages/config-schema/src/schemas/v1"
SCHEMAS = {
    schema["title"]: schema
    for file in sorted(SCHEMA_DIR.glob("*.schema.json"))
    for schema in [json.loads(file.read_text(encoding="utf-8"))]
}
REGISTRY = Registry().with_resources(
    (schema["$id"], Resource.from_contents(schema)) for schema in SCHEMAS.values()
)
VALIDATORS = {
    name: Draft202012Validator(schema, registry=REGISTRY)
    for name, schema in SCHEMAS.items()
    if name != "Common"
}


def _token(value):
    return str(value).replace("~", "~0").replace("/", "~1")


def _issue(code, path, message, related_ids=None):
    result = {"code": code, "path": path, "message": message}
    if related_ids is not None:
        result["relatedIds"] = related_ids
    return result


def _invalid(issues):
    return {"ok": False, "issues": issues}


def _json_issue(value, path, ancestors):
    if isinstance(value, float) and not math.isfinite(value):
        return _issue("json.nonFinite", path, "Expected a finite JSON number.")
    if value is None or isinstance(value, (str, int, float)):
        return None
    if not isinstance(value, (dict, list)):
        return _issue("json.invalidValue", path, "Expected a JSON value.")
    identity = id(value)
    if identity in ancestors:
        return _issue("json.circular", path, "JSON cannot contain circular references.")
    ancestors.add(identity)
    try:
        for key, child in value.items() if isinstance(value, dict) else enumerate(value):
            if isinstance(value, dict) and not isinstance(key, str):
                return _issue("json.invalidValue", path, "Expected a string JSON property name.")
            issue = _json_issue(child, f"{path}/{_token(key)}", ancestors)
            if issue is not None:
                return issue
    finally:
        ancestors.remove(identity)
    return None


def validate_contract(name, value):
    """Return {ok, value} or {ok, issues}; all schemas are resolved locally."""
    issue = _json_issue(value, "", set())
    if issue is not None:
        return _invalid([issue])
    validator = VALIDATORS.get(name)
    if validator is None:
        return _invalid([_issue("schema.unknown", "", "Unknown contract.")])
    issues = [
        _issue(
            f"schema.{error.validator}",
            "".join(f"/{_token(token)}" for token in error.absolute_path),
            error.message,
        )
        for error in validator.iter_errors(value)
    ]
    return _invalid(issues) if issues else {"ok": True, "value": value}


def _number(value):
    return isinstance(value, (float, int)) and not isinstance(value, bool)


def _equal_json(left, right):
    if _number(left) and _number(right):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, list):
        return len(left) == len(right) and all(_equal_json(a, b) for a, b in zip(left, right))
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(_equal_json(left[key], right[key]) for key in left)
    return left == right


def _condition_holds(condition, values):
    op = condition["op"]
    if op == "all":
        return all(_condition_holds(child, values) for child in condition["conditions"])
    if op == "any":
        return any(_condition_holds(child, values) for child in condition["conditions"])
    if op == "not":
        return not _condition_holds(condition["condition"], values)
    parameter_id = condition["parameterId"]
    if parameter_id not in values:
        return False
    current = values[parameter_id]
    if op == "exists":
        return True
    if op == "in":
        return any(_equal_json(current, choice) for choice in condition["values"])
    target = condition["value"]
    if op == "eq":
        return _equal_json(current, target)
    if op == "ne":
        return not isinstance(current, (dict, list)) and not _equal_json(current, target)
    if not _number(current):
        return False
    if op == "gt":
        return current > target
    if op == "gte":
        return current >= target
    if op == "lt":
        return current < target
    return current <= target


def _condition_ids(condition):
    if condition is None:
        return
    if "conditions" in condition:
        for child in condition["conditions"]:
            yield from _condition_ids(child)
    elif "condition" in condition:
        yield from _condition_ids(condition["condition"])
    else:
        yield condition["parameterId"]


def _value_issue(definition, value, path):
    data_type = definition["dataType"]
    if data_type == "number":
        correct = _number(value) and abs(value) <= 2**53 - 1
    elif data_type == "integer":
        correct = _number(value) and abs(value) <= 2**53 - 1 and value % 1 == 0
    else:
        correct = isinstance(value, {"array": list, "object": dict, "boolean": bool}.get(data_type, str))
    if not correct:
        return _issue("parameter.type", path, "Value does not match the parameter type.")
    if "allowedValues" in definition and not any(
        _equal_json(value, choice) for choice in definition["allowedValues"]
    ):
        return _issue("parameter.allowedValues", path, "Value is not listed for this parameter.")
    limits = definition.get("range", {})
    if _number(value) and (
        ("minimum" in limits and value < limits["minimum"])
        or ("maximum" in limits and value > limits["maximum"])
    ):
        return _issue("parameter.range", path, "Value falls outside the recorded range.")
    return None


def _dependency_issues(definitions):
    issues = []
    edges = {}
    for index, definition in enumerate(definitions):
        parameter_id = definition["id"]
        path = f"/definitions/{index}"
        if parameter_id in edges:
            issues.append(
                _issue("dependency.duplicate", f"{path}/id", "Duplicate parameter ID.", [parameter_id])
            )
            continue
        prereqs = list(definition["dependsOn"])
        for field in ("visibleWhen", "availableWhen", "requires"):
            prereqs.extend(_condition_ids(definition.get(field)))
        edges[parameter_id] = list(dict.fromkeys(prereqs))
        limits = definition.get("range", {})
        if "minimum" in limits and "maximum" in limits and limits["minimum"] > limits["maximum"]:
            issues.append(_issue("parameter.rangeOrder", f"{path}/range", "Minimum exceeds maximum."))
        if "defaultValue" in definition:
            issue = _value_issue(definition, definition["defaultValue"], f"{path}/defaultValue")
            if issue is not None:
                issues.append(issue)

    route = []
    active = set()
    visited = set()

    def visit(parameter_id):
        active.add(parameter_id)
        route.append(parameter_id)
        for other in edges[parameter_id]:
            if other not in edges:
                issues.append(
                    _issue(
                        "dependency.unknown", "/definitions", "Unknown prerequisite ID.",
                        [parameter_id, other],
                    )
                )
            elif other in active:
                cycle = route[route.index(other):]
                issues.append(
                    _issue("dependency.cycle", "/definitions", "Parameter dependency cycle.", cycle)
                )
            elif other not in visited:
                visit(other)
        route.pop()
        active.remove(parameter_id)
        visited.add(parameter_id)

    for parameter_id in edges:
        if parameter_id not in visited:
            visit(parameter_id)
    return issues


def validate_configuration(configuration, trusted_catalog, *, trusted_values=None, catalog_sha256=None):
    """Apply catalog policy after resolving the catalog from a trusted source."""
    result = validate_contract("CaseConfiguration", configuration)
    if not result["ok"]:
        return result
    catalog_result = validate_contract("ParameterCatalog", trusted_catalog)
    if not catalog_result["ok"]:
        return _invalid([
            {**issue, "path": f"/catalog{issue['path']}"} for issue in catalog_result["issues"]
        ])

    reference = configuration["catalogRef"]
    if (
        reference["id"] != trusted_catalog["id"]
        or reference["revision"] != trusted_catalog["revision"]
        or (catalog_sha256 is not None and reference.get("sha256") != catalog_sha256)
    ):
        return _invalid([_issue("configuration.catalogRef", "/catalogRef", "Catalog identity differs.")])
    definitions = trusted_catalog["definitions"]
    issues = _dependency_issues(definitions)
    if issues:
        return _invalid(issues)

    by_id = {definition["id"]: definition for definition in definitions}
    values = {
        parameter_id: definition["defaultValue"]
        for parameter_id, definition in by_id.items()
        if "defaultValue" in definition
    }
    values.update(trusted_values or {})
    edits = []
    for group, group_values in configuration["overrides"].items():
        for parameter_id, value in group_values.items():
            path = f"/overrides/{_token(group)}/{_token(parameter_id)}"
            definition = by_id.get(parameter_id)
            if definition is None:
                issues.append(_issue("parameter.unknown", path, "Unknown parameter ID."))
            elif (
                definition["classification"] != "userEditable" or definition["editPolicy"] == "readOnly"
            ):
                issues.append(_issue("parameter.readOnly", path, "Parameter cannot be overridden."))
            elif definition["category"] != group:
                issues.append(
                    _issue("parameter.category", path, "Override belongs to a different category.")
                )
            else:
                issue = _value_issue(definition, value, path)
                if issue is not None:
                    issues.append(issue)
                else:
                    values[parameter_id] = value
                    edits.append((definition, path))

    for definition, path in edits:
        available = definition["implementation"] in {"implemented", "partial"} and (
            "availableWhen" not in definition or _condition_holds(definition["availableWhen"], values)
        )
        if not available:
            issues.append(
                _issue("parameter.unavailable", path, "Parameter is unavailable for the current inputs.")
            )
        elif "requires" in definition and not _condition_holds(definition["requires"], values):
            issues.append(
                _issue("dependency.requirement", path, "A prerequisite is unmet.", [definition["id"]])
            )
    return _invalid(issues) if issues else result
