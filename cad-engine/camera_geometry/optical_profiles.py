"""Documented optical meridians in outward depth from the rear glass."""

from dataclasses import dataclass
import math


@dataclass(frozen=True, slots=True)
class Meridian:
    azimuth: float
    origin: float
    base_radius: float
    stages: tuple[tuple[float, float], ...]

    def radius(self, depth):
        length = max(0., depth-self.origin)
        return self.base_radius + sum(
            max(0., min(length, self.stages[i+1][0] if i+1 < len(self.stages) else length)-start)*slope
            for i, (start, slope) in enumerate(self.stages)
        )

    def maximum_depth(self, radius):
        """Invert the piecewise radial law on its outward domain."""
        remaining = radius-self.base_radius
        if remaining < 0:
            raise ValueError("Radius is below the optical entrance radius.")
        for (start, slope), (following, _) in zip(self.stages,self.stages[1:]):
            difference = (following-start)*slope
            if remaining <= difference:
                return self.origin+start+remaining/slope
            remaining -= difference
        start, slope = self.stages[-1]
        return self.origin+start+remaining/slope


def read_meridians(phone, feature_id):
    source = next((row for row in phone.get("opticalEnvelopes", ()) if row["featureId"] == feature_id), None)
    if source is None or source.get("datum") not in ("frontGlass", "rearGlass"):
        return (), ()
    datum = phone["body"]["dimensions"]["thickness"] if source["datum"] == "frontGlass" else 0.
    meridians = []
    for row in source.get("meridians", ()):
        stages = tuple((stage["startDepth"], math.tan(math.radians(stage["fullAngle"]/2)))
                       for stage in row["stages"] if 0. < stage["fullAngle"] < 180.)
        if (len(stages) != len(row["stages"]) or not stages or stages[0][0] != 0 or
                any(a[0] >= b[0] for a, b in zip(stages, stages[1:]))):
            return (), ()
        azimuth = math.radians(row["azimuth"])
        meridians.append(Meridian(azimuth, row["baseOffset"]-datum, row["baseRadius"], stages))
    return tuple(meridians), (source["evidenceRef"],)
