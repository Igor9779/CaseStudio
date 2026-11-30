"""Read the already verified V6.4 artifact in canonical PhoneProfile coordinates."""

from collections.abc import Mapping

from geometry_core import (
    CircumferentialLaw,
    GeometryError,
    Point3D,
    REAR_DEPTH_TO_PHONE,
    SpatialProfile,
    SpatialSection,
    SpatialStation,
    Vector3D,
)


def read_v64_sweep(geometry: Mapping[str, object]) -> SpatialProfile:
    """Adapt the pinned base / normal / crest arrays supplied by reference_library.

    This adapter checks representation. Byte integrity and engineering status
    are the responsibility of the existing reference loader.
    """
    base, normals, crest = (geometry.get(key) for key in ("base", "normals", "crest"))
    if not all(isinstance(array, (list, tuple)) for array in (base, normals, crest)):
        raise GeometryError("v64.array", "V6.4 needs base, normals and crest arrays.")
    if not len(base) == len(normals) == len(crest) >= 4:
        raise GeometryError("v64.correspondence", "V6.4 arrays must share the station count.")
    stations, projection, crown = [], [], []
    for i, (xy, normal, depth) in enumerate(zip(base, normals, crest)):
        if not all(isinstance(pair, (list, tuple)) and len(pair) == 2 for pair in (xy, normal)):
            raise GeometryError("v64.planarPair", "Expected pairs for XY poles and normals.", (i,))
        datum = Point3D(*xy, 0)
        stations.append(SpatialStation(datum, REAR_DEPTH_TO_PHONE.vector(Vector3D(*normal, 0))))
        projection.append(datum)
        crown.append(REAR_DEPTH_TO_PHONE.point(Point3D(*xy, depth)))
    return SpatialProfile(
        tuple(stations),
        (SpatialSection("rearGlassProjection", tuple(projection)), SpatialSection("crest", tuple(crown))),
        circumferential_law=CircumferentialLaw.PERIODIC_UNIFORM_CUBIC,
    )
