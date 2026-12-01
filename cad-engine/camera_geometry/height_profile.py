"""Contour length, physical height zones and the circumferential height law."""

from collections.abc import Mapping
from dataclasses import dataclass
import math

from geometry_core import CircularArc, Contour, CubicBezier, GeometryError, Point2D
from geometry_core.units import finite

from .offsets import periodic_controls
from .optical_profiles import read_meridians


@dataclass(frozen=True, slots=True)
class MeridianHeightPolicy:
    """Fixed construction reference for the inner optical surfaces.

    The projection reach is independent of the live retention flange. The
    complete live frame is still evaluated by the engineering validator.
    """

    projection_mm: float
    radial_padding_mm: float = .24
    flash_reserve_mm: float = .05
    solver_reserve_mm: float = .020
    axial_shift_reserve_mm: float = .025


@dataclass(frozen=True, slots=True)
class HeightInputs:
    mode: str = "uniform"
    datum: str = "skin"
    maximum: float = .55
    minimum: float | None = None
    low_half_length: float = 3.
    transition_length: float = 8.
    protected_lenses: tuple[str, ...] = ()
    protection_half_length: float = 1.
    protection_standoff: float = 0.
    smoothness: str = "G2"
    meridian_policy: MeridianHeightPolicy | None = None


def reference_height_inputs(phone, nominal_skin_depth, dimensions) -> HeightInputs:
    """V6.4 design recipe using documented inputs, with no stored XY or crest."""
    lens_depth = max(lens["glassProtrusion"] for row in phone["cameraPlatforms"] for lens in row["lenses"])
    return HeightInputs(
        mode="meridianLimited", datum="skin",
        maximum=lens_depth+dimensions["lens_standoff"]-nominal_skin_depth,
        # V6.4 candidate headroom above the minimum retaining flange.
        minimum=dimensions["axial_play"]/2+dimensions["minimum_upper_flange"]+.012,
        meridian_policy=MeridianHeightPolicy(dimensions["wall"]+dimensions["fit"]+dimensions["capture"],
                                            axial_shift_reserve_mm=dimensions["validated_shift"]),
    )


@dataclass(frozen=True, slots=True)
class PathSample:
    span: int
    t: float
    length_mm: float


@dataclass(frozen=True, slots=True)
class ContourPath:
    lengths: tuple[tuple[float, ...], ...]
    start_lengths: tuple[float, ...]
    stations: tuple[PathSample, ...]
    length_mm: float

    def at(self, span: int, t: float) -> float:
        table = self.lengths[span]
        position = t * (len(table) - 1)
        index = min(int(position), len(table) - 2)
        fraction = position - index
        return self.start_lengths[span] + table[index] + fraction * (table[index + 1] - table[index])


def contour_path(contour: Contour) -> ContourPath:
    """Use exact arc/line lengths and error-budgeted cubic arc lengths."""
    tables, starts, samples = [], [], []
    total = 0.
    error = contour.tolerance.approximation_mm
    for index, piece in enumerate(contour.segments):
        starts.append(total)
        length = piece.approx_length(error).value
        if isinstance(piece, CubicBezier):
            # Subdivide uniformly in spline parameter, until the summed gap
            # between the chord and control polygon is within the span budget.
            pieces = (piece,)
            while True:
                chords = tuple(c.start.distance_to(c.end) for c in pieces)
                excess = sum(
                    sum(a.distance_to(b) for a, b in zip(c.control_points, c.control_points[1:])) - chord
                    for c, chord in zip(pieces, chords, strict=True)
                )
                if excess <= error / len(contour.segments) and max(chords) <= .65:
                    break
                if len(pieces) >= 1024:
                    raise GeometryError("frame.pathResolution", "Contour arc length exceeded its subdivision budget.")
                pieces = tuple(child for c in pieces for child in c.split())
            increments = chords
        else:
            count = max(1, int(length / .65) + 1)
            if isinstance(piece, CircularArc):
                # Sagitta is bounded by r*angle²/8 for every subarc.
                count = max(count, int(abs(piece.sweep_rad) * (piece.radius / (8 * error)) ** .5) + 1)
            increments = (length / count,) * count
        local = [0.]
        for ds in increments:
            local.append(local[-1] + ds)
        samples.extend(PathSample(index, k / len(increments), total + distance)
                       for k, distance in enumerate(local[:-1]))
        total += local[-1]
        tables.append(tuple(local))
    return ContourPath(tuple(tables), tuple(starts), tuple(samples), total)


def datum_depth(phone: Mapping, body, datum: str) -> float:
    if datum == "rearGlass":
        return 0.
    if datum == "tpu":
        return -body.body.rear_z
    if datum == "skin":
        return -body.materials.outside_surface_z
    if datum == "lensTop":
        lenses = tuple(lens for platform in phone.get("cameraPlatforms", ()) for lens in platform.get("lenses", ()))
        if not lenses or any("glassProtrusion" not in lens for lens in lenses):
            raise GeometryError("frame.lensDatum", "The profile lacks documented lens top heights.")
        return max(finite(lens["glassProtrusion"], "lens protrusion") for lens in lenses)
    raise GeometryError("frame.heightDatum", "Use rearGlass, tpu, skin or lensTop as the height datum.")


def height_bounds(phone, body, options: HeightInputs) -> tuple[float, float]:
    if not isinstance(options, HeightInputs) or options.smoothness != "G2":
        raise GeometryError("frame.heightPolicy", "Height transitions use the G2 policy.")
    origin = datum_depth(phone, body, options.datum)
    high = origin + finite(options.maximum, "maximum height")
    if options.mode == "meridianLimited":
        if not isinstance(options.meridian_policy, MeridianHeightPolicy) or options.minimum is None:
            raise GeometryError("frame.opticalHeightPolicy", "Meridian height needs a construction recipe and depth limits.")
        if options.protected_lenses:
            raise GeometryError("frame.opticalHeightPolicy", "Explicit arc-length protection zones require the variable height law.")
        low = origin + finite(options.minimum, "minimum height")
        policy = options.meridian_policy
        controls = (policy.projection_mm, policy.radial_padding_mm, policy.flash_reserve_mm,
                    policy.solver_reserve_mm, policy.axial_shift_reserve_mm)
        if low >= high or any(finite(value) < 0 for value in controls):
            raise GeometryError("frame.opticalHeightPolicy", "Invalid meridian height limits or reserves.")
        return low, high
    if options.meridian_policy is not None:
        raise GeometryError("frame.opticalHeightPolicy", "Only the meridian-limited law consumes a meridian recipe.")
    if options.mode == "uniform" and options.minimum is None and not options.protected_lenses:
        return high, high
    if options.mode != "variable" or options.minimum is None:
        raise GeometryError("frame.heightMode", "Uniform height takes one value and variable height takes a range.")
    low = origin + finite(options.minimum, "minimum height")
    half_length = finite(options.low_half_length, "flash zone half-length")
    length = finite(options.transition_length, "transition length")
    protected_length = finite(options.protection_half_length, "protection zone half-length")
    standoff = finite(options.protection_standoff, "protection zone standoff")
    if low >= high or min(half_length, standoff) < 0 or min(length, protected_length) <= 0:
        raise GeometryError("frame.heightRange", "Height range, transition length or zone dimensions are invalid.")
    return low, high


def _circular_distance(a: float, b: float, length: float) -> float:
    distance = abs(a - b)
    return min(distance, length - distance)


def evaluate_cubic(poles, t):
    a, b, c, d = poles
    u = 1 - t
    return a * u**3 + b * (3*u*u*t) + c * (3*u*t*t) + d * t**3


@dataclass(frozen=True, slots=True)
class HeightLaw:
    minimum_depth: float
    maximum_depth: float
    length_mm: float
    flash_stations_mm: tuple[float, ...] = ()
    protection_stations_mm: tuple[tuple[str, float], ...] = ()
    low_half_length: float = 0.
    transition_length: float = 1.
    controls: tuple[float, ...] = ()
    bezier: tuple[tuple[float, float, float, float], ...] = ()
    source: str = "uniform"

    def by_length(self, length: float) -> float:
        value = 1.
        # Multiplication retains G2 where supported flash transitions overlap.
        for center in self.flash_stations_mm:
            delta = _circular_distance(length, center, self.length_mm)
            u = min(1., max(0., (delta - self.low_half_length) / self.transition_length))
            value *= u**3 * (10 + u * (-15 + 6*u))
        return self.minimum_depth + (self.maximum_depth - self.minimum_depth) * value

    def depth(self, path: ContourPath, span: int, t: float) -> float:
        if self.bezier:
            return evaluate_cubic(self.bezier[span], t)
        return self.by_length(path.at(span, t))


def _from_meridians(phone, stations, limits, policy, axial_play):
    flashes = [flash for row in phone.get("cameraPlatforms", ()) for flash in row.get("flashes", ())]
    if len(flashes) != 1:
        raise GeometryError("frame.opticalHeightSource", "The meridian height recipe needs one documented flash.")
    flash = flashes[0]
    meridians, _ = read_meridians(phone, flash["id"])
    independent = any(abs(math.sin(left.azimuth-right.azimuth)) > 1e-8
                      for left in meridians for right in meridians)
    if not independent or not all(field in flash.get("center", {}) for field in ("x", "y")) or not flash.get("diameter", 0.) > 0:
        raise GeometryError("frame.opticalHeightSource", "Two independent measured meridians and a physical flash radius are required.")
    lower, upper = limits
    shift = max(axial_play/2, policy.axial_shift_reserve_mm)
    source = Point2D(flash["center"]["x"], flash["center"]["y"])
    controls = []
    for i, station in enumerate(stations):
        anchor = Point2D(station.anchor.x, station.anchor.y)
        dx, dy = (source-anchor).coords
        nx, ny, _ = station.normal.coords
        length = max(0., min(policy.projection_mm, dx*nx+dy*ny))
        radial = math.hypot(dx-length*nx, dy-length*ny)
        radial -= policy.flash_reserve_mm+policy.radial_padding_mm
        if radial < max(flash["diameter"]/2, *(m.base_radius for m in meridians)):
            raise GeometryError("frame.opticalHeightRadius", "The construction reach cannot clear the flash entrance radius.", (i,))
        ceiling = min(m.maximum_depth(radial) for m in meridians)-shift-policy.solver_reserve_mm
        # The retained flange sets a hard floor. Report any geometric optical
        # violation from the built surfaces, including where that floor governs.
        controls.append(min(upper, max(lower, ceiling)))
    return tuple(controls)


def make_height(phone, contour, path, bounds, options, *, periodic: bool, archived=(), stations=(),
                axial_play=0.) -> HeightLaw:
    low, high = bounds
    if archived:
        controls = tuple(archived)
        source = "pinnedV64Crest"
        law = HeightLaw(min(controls), max(controls), path.length_mm)
    elif options.mode == "meridianLimited":
        if not periodic or len(stations) != len(contour.segments):
            raise GeometryError("frame.opticalHeightStrategy", "This meridian recipe needs the shared periodic station controls.")
        controls = _from_meridians(phone, stations, bounds, options.meridian_policy, axial_play)
        source = "meridianLimitedCrest"
        law = HeightLaw(min(controls), max(controls), path.length_mm)
    else:
        if options.mode == "uniform":
            flash_stations = ()
            protection = ()
        else:
            platforms = phone.get("cameraPlatforms", ())
            lights = [entry for platform in platforms for entry in platform.get("flashes", ())]
            lenses = {entry["id"]: entry for platform in platforms for entry in platform.get("lenses", ())}
            if not lights:
                raise GeometryError("frame.flashZone", "Variable height requires a documented flash position.")
            if any(id_ not in lenses for id_ in options.protected_lenses):
                raise GeometryError("frame.protectionZone", "A requested lens has no documented position.")
            for id_ in options.protected_lenses:
                lens = lenses[id_]
                if ("glassProtrusion" not in lens or high + contour.tolerance.geometric_mm <
                        lens["glassProtrusion"] + options.protection_standoff):
                    raise GeometryError("frame.protectionHeight", "A requested high zone lacks the specified lens standoff.")
            samples = tuple((contour.segments[s.span].point(s.t), s.length_mm) for s in path.stations)

            def nearest(feature):
                center = Point2D(feature["center"]["x"], feature["center"]["y"])
                return min(samples, key=lambda sample: sample[0].distance_to(center))[1]

            flash_stations = tuple(nearest(light) for light in lights)
            protection = tuple((id_, nearest(lenses[id_])) for id_ in options.protected_lenses)
            if options.low_half_length + options.transition_length >= path.length_mm / 2:
                raise GeometryError("frame.heightZones", "Flash transitions must reach a plateau before the opposite arc.")
            if any(_circular_distance(value, light, path.length_mm) <=
                   options.low_half_length + options.transition_length + options.protection_half_length
                   for _, value in protection for light in flash_stations):
                raise GeometryError("frame.heightZones", "Requested high protection and low flash zones overlap.")
        source = "quinticFlashZones" if flash_stations else "uniform"
        law = HeightLaw(low, high, path.length_mm, flash_stations, protection,
                        options.low_half_length, options.transition_length, source=source)
        controls = tuple(law.by_length(s) for s in path.start_lengths) if periodic else ()
        if flash_stations:
            if max(law.by_length(s.length_mm) for s in path.stations) < high - contour.tolerance.geometric_mm:
                raise GeometryError("frame.heightZones", "No high plateau remains after combining the flash zones.")
            if controls:
                knots = tuple(periodic_controls(controls, i)[0] for i in range(len(controls)))
                if min(knots) > low + contour.tolerance.geometric_mm or max(knots) < high - contour.tolerance.geometric_mm:
                    raise GeometryError("frame.heightZones", "Spline stations are too sparse to resolve both plateaus.")
            if controls and protection:
                # Cubic support spans extend up to two nodes beyond a protected interval.
                max_span = max(table[-1] for table in path.lengths)
                for _, value in protection:
                    if any(_circular_distance(value, light, path.length_mm) <=
                           options.low_half_length + options.transition_length +
                           options.protection_half_length + 2 * max_span for light in flash_stations):
                        raise GeometryError("frame.heightZones", "Spline support would lower a requested protection zone.")
    if not periodic:
        return law
    if len(controls) != len(contour.segments):
        raise GeometryError("frame.heightStations", "Cubic height controls must match the common contour spans.")
    return HeightLaw(law.minimum_depth, law.maximum_depth, law.length_mm, law.flash_stations_mm,
                     law.protection_stations_mm, law.low_half_length, law.transition_length, controls,
                     tuple(periodic_controls(controls, i) for i in range(len(controls))), source)
