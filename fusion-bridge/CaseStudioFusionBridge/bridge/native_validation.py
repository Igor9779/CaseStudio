"""Collect prototype measurements and classify their limited BRep evidence."""

from math import isfinite

from .native_plan import COMPONENT

CHECKS = (
    ("native.topology", "Body validity, one solid in TPU_Case, one BRep lump."),
    ("native.overlap", "Measured positive intersection of the cavity tool and exterior stock."),
    ("native.cavity", "Central floor, empty cavity and unobstructed opening."),
    ("native.dimensions", "Bounds and sampled straight-wall dimensions compared to GeometryPlan."),
    ("native.transitions", "Full-surface continuity, local minimum wall and envelope checks remain open."),
)


def check_row(id_, status, detail):
    return {"id": id_, "status": status, "detail": detail}


def initial_checks():
    return {id_: check_row(id_, "notRun", message) for id_, message in CHECKS}


def measurement_rows(definitions, actuals):
    rows = []
    for definition in definitions:
        id_, expected, tolerance = (definition[k] for k in ("id", "expected", "tolerance"))
        actual = actuals.get(id_)
        if actual is not None and not isfinite(actual):
            actual = None
        deviation = None
        if actual is None:
            status = "notRun"
        elif expected is None:
            status = "measured"
        else:
            deviation = abs(actual - expected)
            status = "pass" if deviation <= tolerance else "fail"
        rows.append({**definition, "actual": actual, "deviation": deviation, "status": status})
    return rows


def box_measurements(lo, hi):
    data = {"body." + name: b - a for name, a, b in
            zip(("width", "height", "depth"), lo, hi)}
    for prefix, values in (("minimum", lo), ("maximum", hi)):
        data.update({"body." + prefix + "." + axis: value for axis, value in zip("xyz", values)})
    return data


def probe_measurements(spec, vertical, along_x, along_y):
    actuals = {}
    phone_lo, phone_hi = spec["phoneBounds"]
    if len(vertical) == 2 and vertical[0] < vertical[1]:
        actuals.update({"body.backThickness": vertical[1] - vertical[0],
                        "body.floorZ": vertical[1], "cavity.rearAirGap": -vertical[1]})
    for axis, hits, size, sides in ((0, along_x, "width", ("left", "right")),
                                   (1, along_y, "height", ("top", "bottom"))):
        if len(hits) != 4 or sorted(set(hits)) != list(hits):
            continue
        outer_lo, inner_lo, inner_hi, outer_hi = hits
        s1, s2 = sides
        actuals.update({"cavity." + size: inner_hi - inner_lo,
                        "wall." + s1: inner_lo - outer_lo, "wall." + s2: outer_hi - inner_hi,
                        "fit." + s1: phone_lo[axis] - inner_lo, "fit." + s2: inner_hi - phone_hi[axis]})
    return actuals


def native_verdict(checks):
    primary = [row["status"] for row in checks if row["id"] != "native.transitions"]
    if "fail" in primary:
        return "fail"
    return "pass" if all(status == "pass" for status in primary) else "inconclusive"


def component_row(count):
    return {"role": COMPONENT, "label": COMPONENT, "bodyCount": count}
