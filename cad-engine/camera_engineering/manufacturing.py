"""Geometric FDM screening with an explicit process and no slicer claims."""

from dataclasses import dataclass
import math

from geometry_core import GeometryError, Vector3D
from geometry_core.units import finite

from .report import Finding


@dataclass(frozen=True, slots=True)
class FdmInputs:
    nozzle_mm: float = .40
    layer_mm: float = .20
    extrusion_mm: float = .45
    material: str | None = None
    build_direction: Vector3D = Vector3D(0., 0., -1.)
    minimum_wall_mm: float = .60
    minimum_flange_mm: float = .20
    support_angle_deg: float = 45.

    def __post_init__(self):
        sizes = (self.nozzle_mm, self.layer_mm, self.extrusion_mm, self.minimum_wall_mm, self.minimum_flange_mm)
        if min(finite(v) for v in sizes) <= 0 or not 0 < finite(self.support_angle_deg) < 90:
            raise GeometryError("manufacturing.inputs", "FDM dimensions and support angle are invalid.")
        if not isinstance(self.build_direction, Vector3D) or not self.build_direction.length > 0:
            raise GeometryError("manufacturing.orientation", "Supply a nonzero build direction.")
        if self.material is not None and (not isinstance(self.material, str) or not self.material.strip()):
            raise GeometryError("manufacturing.material", "Describe the candidate material or leave it unresolved.")


def fdm_checks(plan, sections, fdm):
    if not plan.frame:
        return [Finding("manufacturing.frame", "manufacturing", "notApplicable", "partAbsent", "notApplicable",
                        "No separate frame to screen.", mandatory=False)], {}
    t, g = plan.thickness, plan.frame.groove
    axis = fdm.build_direction.normalized()
    worst, point, role = 0., None, None
    for i, row in enumerate(sections):
        following = sections[(i+1) % len(sections)]
        for j, a in enumerate(row.vertices):
            b = following.vertices[j]
            c = following.vertices[(j+1) % len(row.vertices)]
            n = (b-a).cross(c-a)
            if n.length <= 1e-10:
                continue
            angle = math.degrees(math.asin(max(0., min(1., -n.dot(axis)/n.length))))
            if angle > worst:
                worst, point, role = angle, a.coords, plan.frame.roles[j]
    thin = min(t.lower_flange_axial_mm,t.upper_flange_axial_lower_mm)
    axial_build = abs(abs(axis.z)-1.) < 1e-8
    layer_count = thin/fdm.layer_mm if axial_build else None
    values = (
        ("manufacturing.wall", min(t.bevel_root_web_lower_mm,t.upper_wall_lower_mm), fdm.minimum_wall_mm,
         "radialWallScreen", "mm", None),
        ("manufacturing.flange", thin, fdm.minimum_flange_mm, "axialFlangeScreen", "mm", None),
        ("manufacturing.extrusion", t.bevel_root_web_lower_mm/fdm.extrusion_mm, 1.,
         "nominalExtrusionWidths", "unitless", None),
        ("manufacturing.overhang", worst, fdm.support_angle_deg, "sampledDownFacingFacet", "deg", point),
    )
    findings = [Finding(id_, "manufacturing",
                        "warning" if (mm > threshold if id_.endswith("overhang") else mm < threshold) else "inconclusive",
                        method, "provisional", "Geometric FDM screening. Verify paths, supports and the printed sample independently.",
                        ("camera-frame",), plan.evidence, mm, threshold, unit,
                        critical=critical, mandatory=False,
                        followup=("Evaluate actual extrusion paths, supports and layer adhesion.",))
                for id_, mm, threshold, method, unit, critical in values]
    if layer_count is not None and layer_count < 1.:
        findings.append(Finding("manufacturing.layers", "manufacturing", "warning", "axialFlangeLayerCount", "provisional",
                                "The smallest flange is thinner than one nominal layer in this orientation.",
                                ("camera-frame",), measured=layer_count, threshold=1., unit="count", mandatory=False))
    findings.append(Finding("manufacturing.process", "manufacturing", "notRun", "slicerAndSample", "unknown",
                            "Material, flow, adhesion and print orientation need slicer and physical trials.",
                            ("camera-frame",), mandatory=False, stage="physicalFit"))
    return findings, {"nozzleMm": fdm.nozzle_mm, "extrusionMm": fdm.extrusion_mm, "layerMm": fdm.layer_mm,
                      "material": fdm.material, "orientation": axis.coords, "minimumFlangeLayerRatio": layer_count,
                      "grooveWidthToExtrusionRatio": g.width_mm/fdm.extrusion_mm, "criticalOverhangSurface": role,
                      "unqualifiedMaterial": True}
