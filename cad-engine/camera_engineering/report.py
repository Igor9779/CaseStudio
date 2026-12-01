"""Engineering evidence and lossless status mapping to ValidationResult v1."""

from dataclasses import dataclass
import re


@dataclass(frozen=True, slots=True)
class Finding:
    id: str
    category: str
    status: str
    method: str
    confidence: str
    reason: str
    parts: tuple[str, ...] = ()
    sources: tuple[str, ...] = ()
    measured: float | None = None
    threshold: float | None = None
    unit: str = "mm"
    error: float | None = None
    critical: tuple[float, float, float] | None = None
    parameters: tuple[str, ...] = ()
    followup: tuple[str, ...] = ()
    mandatory: bool = True
    stage: str = "mathematics"

    def record(self, configuration, exception=None):
        evidence_ids = tuple(ref for ref in dict.fromkeys(self.sources)
                             if re.fullmatch(r"[A-Za-z][A-Za-z0-9._-]{0,127}", ref))
        status = self.status if self.status in ("pass", "fail", "notRun", "notApplicable") else "notRun"
        outcome = {"pass": "accepted", "fail": "blocked"}.get(status, "notEvaluated")
        if exception is not None and status == "fail":
            outcome = "allowedExperimental"
        severity = ("error" if status == "fail" and exception is None else
                    "warning" if self.status in ("fail", "warning", "inconclusive", "unsupported") else "info")
        result = {
            "type": "ValidationResult", "schemaVersion": "1.0.0", "checkId": self.id, "stage": self.stage,
            "category": self.category, "status": status, "severity": severity, "policyOutcome": outcome,
            "partRoles": list(self.parts), "evidenceRefs": list(evidence_ids),
            "diagnostic": {"code": self.id, "message": self.reason, "stage": self.stage,
                           "retryable": False},
        }
        if self.measured is not None:
            result.update(measured=self.measured, unit=self.unit)
        if self.threshold is not None:
            result.update(threshold=self.threshold, unit=self.unit)
        if exception is not None and outcome == "allowedExperimental":
            result["exception"] = exception
        return {
            "result": result,
            "evidence": {
                "configuration": configuration, "status": self.status, "method": self.method,
                "confidence": self.confidence, "numericalError": self.error, "criticalXYZmm": self.critical,
                "sources": self.sources,
                "relatedParameters": self.parameters, "followup": self.followup, "mandatory": self.mandatory,
            },
        }


@dataclass(frozen=True, slots=True)
class EngineeringReport:
    configuration: str
    synthetic: bool
    checks: tuple[Finding, ...]
    details: dict
    archive_exception: dict | None = None

    def finding(self, id_):
        return next(row for row in self.checks if row.id == id_)

    @property
    def readiness(self):
        failures = [row.id for row in self.checks if row.mandatory and row.status == "fail"]
        unresolved = [row.id for row in self.checks if row.mandatory and
                      row.status not in ("pass", "notApplicable", "fail")]
        geometry = next(row.status == "pass" for row in self.checks if row.id == "engineering.geometry")
        native = lambda stage: [row.id for row in self.checks if row.stage == stage and row.status == "notRun"]
        pending = native("nativeBRep") + native("physicalFit")
        return {
            "geometryCalculated": geometry,
            "offlineGeometryValidated": geometry,
            "offlineEngineeringValidated": geometry and not self.synthetic and not failures and not unresolved,
            "nativeCadValidationRequired": geometry,
            "experimentalPrototypeCandidate": bool(
                geometry and not self.synthetic and self.archive_exception and
                failures == ["keepout.dielectricThickness"] and not unresolved
            ),
            "physicalValidationRequired": geometry,
            "productionReady": False,
            "health": ("blocked" if failures else "inconclusive" if unresolved or self.synthetic else
                       "offlineChecksComplete"),
            "failedChecks": failures,
            "unresolvedChecks": unresolved,
            "pendingExternalChecks": pending,
        }

    def to_dict(self):
        return {
            "configuration": self.configuration, "syntheticProfile": self.synthetic, "readiness": self.readiness,
            "records": [row.record(self.configuration, self.archive_exception if
                                   row.id == "keepout.dielectricThickness" else None) for row in self.checks],
            "measurements": self.details,
        }
