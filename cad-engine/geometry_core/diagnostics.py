"""Structured errors for unusable geometry or unsupported operations."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GeometryDiagnostic:
    code: str
    message: str
    indices: tuple[int, ...] = ()
    measured: float | None = None
    limit: float | None = None
    unit: str | None = None


class GeometryError(ValueError):
    def __init__(self, code: str, message: str, indices: tuple[int, ...] = (), *,
                 measured: float | None = None, limit: float | None = None, unit: str | None = None):
        self.diagnostic = GeometryDiagnostic(code, message, indices, measured, limit, unit)
        super().__init__(f"{code}: {message}")
