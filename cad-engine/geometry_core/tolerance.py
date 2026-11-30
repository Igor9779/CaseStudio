"""Distinct numerical tolerances for different geometric decisions."""

from dataclasses import dataclass, fields
import math

from .diagnostics import GeometryError
from .units import finite


@dataclass(frozen=True, slots=True)
class TolerancePolicy:
    floating_relative: float = 1e-12
    geometric_mm: float = 1e-8
    intersection_mm: float = 1e-8
    approximation_mm: float = 1e-3
    angular_rad: float = 1e-7
    curvature_per_mm: float = 1e-8

    def __post_init__(self):
        for field in fields(self):
            value = finite(getattr(self, field.name), field.name)
            if value <= 0:
                raise GeometryError("tolerance.invalid", f"{field.name} must be positive.")
            object.__setattr__(self, field.name, value)
        if self.floating_relative >= 1 or self.angular_rad >= math.pi / 2:
            raise GeometryError("tolerance.invalid", "Relative and angular tolerances are too large.")

    def roundoff_mm(self, *coordinates: float) -> float:
        """Guard against representation error at a translated coordinate origin."""
        return 8 * max((math.ulp(value) for value in coordinates), default=0.0)


DEFAULT_TOLERANCE = TolerancePolicy()


@dataclass(frozen=True, slots=True)
class EngineeringTolerances:
    """Explicit downstream inputs. Neither participates in core algorithms."""

    manufacturing_clearance_mm: float | None = None
    native_brep_tolerance_mm: float | None = None

    def __post_init__(self):
        for field in fields(self):
            value = getattr(self, field.name)
            if value is not None:
                value = finite(value, field.name)
                if value < 0 or (value == 0 and field.name == "native_brep_tolerance_mm"):
                    raise GeometryError("tolerance.invalid", f"Invalid {field.name}.")
                object.__setattr__(self, field.name, value)
