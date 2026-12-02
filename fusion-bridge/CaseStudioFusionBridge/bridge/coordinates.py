"""Use one right-handed Fusion Design frame for all future native handlers."""

from dataclasses import dataclass
from math import isfinite, radians, sqrt

PHONE_FRAME = {
    "frame": "phoneProfile", "length": "mm", "angle": "rad",
    "rearGlassZ": 0, "outwardDepthSign": -1,
    "axes": {"x": "rearViewRight", "y": "rearViewDown", "z": "towardFrontGlass"},
}


def finite(value):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError("Expected a finite coordinate.")
    return float(value)


@dataclass(frozen=True)
class FusionCoordinates:
    """Fusion model axes are parallel to the canonical axes. Lengths scale by 0.1."""

    @staticmethod
    def require_frame(frame):
        if frame != PHONE_FRAME:
            raise ValueError("Bridge requires the versioned right-handed phoneProfile frame.")

    @staticmethod
    def length_mm(value):
        return finite(value) / 10.0

    @staticmethod
    def length_cm(value):
        """Convert a measured Fusion length back to the plan's millimetres."""
        return finite(value) * 10.0

    @staticmethod
    def volume_cm(value):
        return finite(value) * 1000.0

    def xy(self, point):
        return tuple(self.length_mm(point[key]) for key in ("x", "y"))

    def point(self, point):
        return tuple(self.length_mm(point[key]) for key in ("x", "y", "z"))

    def displacement(self, vector):
        return self.point(vector)

    @staticmethod
    def direction(vector):
        return tuple(finite(vector[key]) for key in ("x", "y", "z"))

    def normal(self, vector):
        direction = self.direction(vector)
        length = sqrt(sum(value * value for value in direction))
        if length == 0 or not isfinite(length):
            raise ValueError("A section plane needs a nonzero normal.")
        return tuple(value / length for value in direction)

    @staticmethod
    def angle_rad(value):
        return finite(value)

    @staticmethod
    def angle_deg(value):
        return radians(finite(value))

    def bounds(self, bounds):
        low, high = self.point(bounds["minimum"]), self.point(bounds["maximum"])
        if any(a > b for a, b in zip(low, high)):
            raise ValueError("Inverted bounding box.")
        return low, high

    def plane(self, plane):
        return self.point(plane["origin"]), self.normal(plane["normal"])
