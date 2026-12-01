"""Axial material stacks, including explicit local layer omissions."""

from dataclasses import dataclass, fields

from geometry_core import GeometryError
from geometry_core.units import finite


@dataclass(frozen=True, slots=True)
class Layers:
    tpu: float
    outer_adhesive: float
    leather: float
    inner_adhesive: float
    lining: float
    magnet_adhesive: float

    @property
    def inner_finish(self):
        return self.inner_adhesive+self.lining

    @property
    def outer_finish(self):
        return self.outer_adhesive+self.leather

    @property
    def finish_stack_total(self):
        return self.tpu+self.outer_finish+self.inner_finish


@dataclass(frozen=True, slots=True)
class StackPlan:
    nominal: Layers
    liner_relief: Layers | None
    air: float
    outside_surface_z: float
    inside_surface_z: float
    bare_glass_gap: float
    local_relief_glass_gap: float | None
    camera_retained_stack: float
    rear_envelope: float


def plan_stack(body, b, m, limits, relief):
    if any(finite(getattr(m,field.name),field.name) < 0 for field in fields(m)):
        raise GeometryError("stack.thickness", "Finish layer thickness must be nonnegative.")
    nominal = Layers(b.back,m.outer_adhesive,m.leather,m.inner_adhesive,m.lining,0.)
    local = Layers(b.back,m.outer_adhesive,m.leather,0.,0.,0.) if relief else None
    air = -body.floor_z
    outer_z = body.rear_z-nominal.outer_finish
    inner_z = body.floor_z+nominal.inner_finish
    if -inner_z <= limits.legacy_coordinate_mm:
        raise GeometryError("stack.glass", "The inner finish reaches the nominal rear glass.")
    if -outer_z > limits.maximum_rear_envelope+limits.legacy_coordinate_mm:
        raise GeometryError("stack.envelope", "Rear cover stack exceeds its authorized envelope.",
                            measured=-outer_z, limit=limits.maximum_rear_envelope, unit="mm")
    return StackPlan(nominal,local,air,outer_z,inner_z,-inner_z,air if local else None,
                     nominal.tpu+nominal.outer_finish,-outer_z)
