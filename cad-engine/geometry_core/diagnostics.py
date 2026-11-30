"""Structured errors for unusable geometry or unsupported operations."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class GeometryDiagnostic:
    code: str
    message: str
    indices: tuple[int, ...] = ()


class GeometryError(ValueError):
    def __init__(self, code: str, message: str, indices: tuple[int, ...] = ()):
        self.diagnostic = GeometryDiagnostic(code, message, indices)
        super().__init__(f"{code}: {message}")
