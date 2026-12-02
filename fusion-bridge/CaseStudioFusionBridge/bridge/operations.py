"""Validate declarations and report the native work which remains unavailable."""

from dataclasses import dataclass
from enum import Enum
from heapq import heappop, heappush
from typing import Protocol


class GraphError(ValueError):
    pass


class OperationState(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    UNSUPPORTED = "unsupported"
    BLOCKED = "blocked"


class NativeAdapter(Protocol):
    """Interface between the ordered graph and the isolated native runtime."""

    def new_document(self, request_id) -> object:
        ...

    def execute(self, operation, dependencies, preparation, request_id) -> object:
        ...

    def measure(self, document, body, preparation, checks) -> tuple:
        ...

    def runtime_info(self) -> dict:
        ...


@dataclass(frozen=True)
class OperationSpec:
    results: tuple
    role: str
    implementation: str = "notImplemented"


REGISTRY = {
    "createComponent": OperationSpec(("component",), "physicalPart"),
    "createPlane": OperationSpec(("plane",), "physicalPart"),
    "sketchContour": OperationSpec(("sketch",), "physicalPart"),
    "createGuide": OperationSpec(("guide",), "physicalPart"),
    "extrude": OperationSpec(("bodyFeature",), "physicalPart"),
    "loft": OperationSpec(("bodyFeature", "tool"), "physicalPart"),
    "cut": OperationSpec(("bodyFeature",), "physicalPart"),
    "formFunctionalOpening": OperationSpec(("bodyFeature",), "physicalPart"),
    "formMagneticPocket": OperationSpec(("bodyFeature",), "physicalPart"),
    "formCameraFrame": OperationSpec(("bodyFeature",), "physicalPart"),
    "formRetentionGroove": OperationSpec(("bodyFeature",), "physicalPart"),
    "formFinishOpening": OperationSpec(("outline",), "finishMaterial"),
}


def index(rows, label):
    indexed = {}
    for row in rows:
        key = row["id"]
        if key in indexed:
            raise GraphError(f"Duplicate {label} {key}.")
        indexed[key] = row
    return indexed


def sort_operations(ops):
    positions = {key: position for position, key in enumerate(ops)}
    outgoing = {key: [] for key in ops}
    pending = {}
    ready = []
    for key, op in ops.items():
        dependencies = op["dependsOn"]
        if len(set(dependencies)) != len(dependencies):
            raise GraphError(f"{key} repeats a dependency.")
        pending[key] = len(dependencies)
        if not dependencies:
            heappush(ready, (positions[key], key))
        for dependency in dependencies:
            if dependency not in ops:
                raise GraphError(f"{key} references missing operation {dependency}.")
            outgoing[dependency].append(key)
    ordered = []
    while ready:
        _, key = heappop(ready)
        ordered.append(ops[key])
        for dependent in outgoing[key]:
            pending[dependent] -= 1
            if pending[dependent] == 0:
                heappush(ready, (positions[dependent], dependent))
    if len(ordered) != len(ops):
        raise GraphError("CAD operation graph contains a dependency cycle.")
    return ordered


def check_operation(op, objects, components, ops):
    key, kind, part = (op[field] for field in ("id", "kind", "componentRef"))
    spec = REGISTRY.get(kind)
    if spec is None:
        raise GraphError(f"{key} uses unsupported operation type {kind}.")
    component = components.get(part)
    if not component or not component["enabled"] or component["kind"] != spec.role:
        raise GraphError(f"{key} has no enabled target of kind {spec.role}.")
    if op["resultKind"] not in spec.results:
        raise GraphError(f"{key} declares an incompatible result.")
    refs = op["geometryRefs"]
    if any(ref not in objects for ref in refs):
        raise GraphError(f"{key} references missing geometry.")
    shapes = [objects[ref]["shape"] for ref in refs]
    kinds = [shape["kind"] for shape in shapes]
    parents = [ops[ref] for ref in op["dependsOn"]]
    results = [parent["resultKind"] for parent in parents]
    same_part = all(parent["componentRef"] == part for parent in parents)
    if not same_part and kind not in ("formRetentionGroove", "formFinishOpening"):
        raise GraphError(f"{key} depends on an operation from another component.")

    def input_shapes(*allowed):
        return bool(kinds) and all(value in allowed for value in kinds)

    if kind == "createComponent":
        valid = not refs and not parents
    elif kind in ("createPlane", "createGuide"):
        valid = kinds == ["plane" if kind == "createPlane" else "guide"] and results == ["component"]
    elif kind == "sketchContour":
        valid = kinds == ["section"] and results == ["plane"] and parents[0]["geometryRefs"] == [shapes[0]["planeRef"]]
    elif kind == "loft":
        valid = len(refs) >= 2 and input_shapes("section") and results == ["sketch"] * len(refs) and all(
            parent["geometryRefs"] == [ref] for parent, ref in zip(parents, refs)
        )
    elif kind == "cut":
        valid = (
            kinds == ["normalOffset"] and results == ["bodyFeature", "tool"]
            or len(refs) >= 2 and input_shapes("section")
            and results == ["bodyFeature"] + ["sketch"] * len(refs)
            and all(parent["geometryRefs"] == [ref] for parent, ref in zip(parents[1:], refs))
        )
    elif kind == "extrude":
        valid = input_shapes("bounds") and results == ["bodyFeature"] and op["status"] == "unresolved"
    elif kind == "formFunctionalOpening":
        valid = kinds == ["transitionProfile"] and results == ["bodyFeature", "guide"] and (
            parents[1]["geometryRefs"] == [shapes[0]["longitudinalRef"]]
        )
    elif kind == "formMagneticPocket":
        valid = len(kinds) >= 3 and all(x == "contour" for x in kinds[:-2]) and kinds[-2:] == ["plane", "plane"] and results == ["bodyFeature"]
    elif kind == "formCameraFrame":
        valid = part == "Camera_Frame" and kinds == ["ruledSurface", "stationProfile"] and (
            shapes[0]["stationProfileRef"] == refs[1] and results == ["sketch"]
        )
    elif kind == "formRetentionGroove":
        valid = part == "Camera_Frame" and kinds == ["ruledSurface"] and (
            [parent["kind"] for parent in parents] == ["formCameraFrame", "cut"]
            and parents[0]["geometryRefs"][0] == refs[0]
            and [parent["componentRef"] for parent in parents] == ["Camera_Frame", "TPU_Case"]
        )
    else:  # formFinishOpening
        valid = input_shapes("section") and len(parents) == 1 and (
            parents[0]["kind"], parents[0]["componentRef"]
        ) == ("cut", "TPU_Case")
    if not valid:
        raise GraphError(f"{key} has incompatible geometry or dependencies for {kind}.")


def preflight_operations(plan, targets, verify_links):
    rows = plan["operations"]
    if not 1 <= len(rows) <= 256:
        raise GraphError("Expected 1–256 declarative operations.")
    ops = index(rows, "operation")
    parts = index(plan["components"], "component")
    objects = index(plan["geometry"]["objects"], "geometry object")
    ordered = sort_operations(ops)
    for op in ordered:
        check_operation(op, objects, parts, ops)
    root_roles = [item["componentRef"] for item in ordered if item["kind"] == "createComponent"]
    if len(root_roles) != len(set(root_roles)):
        raise GraphError("Physical components must have unique native roots.")
    if not set(targets).issubset(root_roles):
        raise GraphError("A target component has no operation graph.")
    try:
        verify_links({**plan, "operations": ordered})
    except (KeyError, ValueError, RecursionError) as error:
        raise GraphError(f"GeometryPlan reference integrity failed: {error}") from error

    scope = {op["id"] for op in ordered if op["componentRef"] in targets}
    for op in reversed(ordered):
        if op["id"] in scope:
            scope.update(op["dependsOn"])
    states = {}
    report = []
    for op in ordered:
        id_ = op["id"]
        blocking = [key for key in op["dependsOn"] if states[key] in ("unsupported", "blocked")] if id_ in scope else []
        state = OperationState.SKIPPED if id_ not in scope else (
            OperationState.BLOCKED if blocking else OperationState.UNSUPPORTED
        )
        states[id_] = state.value
        report.append({
            "id": id_, "kind": op["kind"], "componentRef": op["componentRef"],
            "plannedStatus": op["status"], "implementation": REGISTRY[op["kind"]].implementation,
            "status": state.value, "blockedBy": blocking,
        })
    return report
