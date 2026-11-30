"""Explicit unit conversions. Geometry objects use mm and kernel angles use rad."""

from enum import Enum
import math

from .diagnostics import GeometryError


class Unit(Enum):
    MM = "mm"
    CM = "cm"
    DEG = "deg"
    RAD = "rad"


def finite(value: float, name: str = "value") -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise GeometryError("number.invalid", f"{name} must be a real number.")
    try:
        number = float(value)
    except OverflowError as error:
        raise GeometryError("number.nonFinite", f"{name} exceeds binary64.") from error
    if not math.isfinite(number):
        raise GeometryError("number.nonFinite", f"{name} must be finite.")
    return number


_CONVERSIONS = {
    (Unit.MM, Unit.CM): lambda value: value / 10,
    (Unit.CM, Unit.MM): lambda value: value * 10,
    (Unit.DEG, Unit.RAD): math.radians,
    (Unit.RAD, Unit.DEG): math.degrees,
}


def convert(value: float, source: Unit, target: Unit) -> float:
    number = finite(value)
    if not isinstance(source, Unit) or not isinstance(target, Unit):
        raise GeometryError("unit.invalid", "Specify source and target units explicitly.")
    if source is target:
        return number
    transform = _CONVERSIONS.get((source, target))
    if transform is None:
        raise GeometryError("unit.dimension", f"Cannot convert {source.value} to {target.value}.")
    return finite(transform(number), "converted value")


def length_unit(unit: Unit) -> None:
    if unit not in (Unit.MM, Unit.CM):
        raise GeometryError("unit.dimension", "A length unit is required for coordinates.")


def angle_radians(angle: float, unit: Unit) -> float:
    return convert(angle, unit, Unit.RAD)
