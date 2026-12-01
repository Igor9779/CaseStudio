"""Bounds on the normal strip and offline witnesses for the spatial sweep."""

from collections import defaultdict
from dataclasses import dataclass
import math

from geometry_core import GeometryError, Point3D, Vector3D

from .models import CameraCheck
from .offsets import _split


@dataclass(frozen=True, slots=True)
class FrameThickness:
    nominal_radial_mm: float
    groove_core_lower_mm: float
    bevel_root_web_lower_mm: float
    upper_wall_lower_mm: float
    top_wall_max_mm: float
    lower_flange_axial_mm: float
    upper_flange_axial_lower_mm: float
    sampled_normal_mm: float
    normal_rays: int


@dataclass(frozen=True, slots=True)
class ShellWitness:
    station_count: int
    triangles: int
    euler_characteristic: int
    minimum_triangle_area_mm2: float
    signed_volume_mm3: float
    minimum_normal_start: Point3D | None = None
    minimum_normal_exit: Point3D | None = None


def displacement_lower_bound(sweep) -> float:
    """Certified length lower bound using projected Bezier normal control hulls."""
    minimum = 1.
    for span in sweep.normal_spans:
        chunks = (span,)
        for _ in range(4):
            chunks = tuple(child for chunk in chunks for child in _split(chunk))
        for chunk in chunks:
            outward = (sum(p.x for p in chunk) / 4, sum(p.y for p in chunk) / 4)
            nx, ny = outward
            length = math.hypot(nx, ny)
            if length <= sweep.camera.aperture.tolerance.geometric_mm:
                raise GeometryError("frame.normal", "A displaced section has no resolved outward direction.")
            minimum = min(minimum, min((p.x * nx + p.y * ny) / length for p in chunk))
    return minimum


def _gate(id_, value, minimum, method, eps):
    if value < minimum - eps:
        raise GeometryError("frame." + id_, f"{id_} is {value:.6g} mm, below {minimum:.6g} mm.",
                            measured=value, limit=minimum, unit="mm")
    return CameraCheck(id_, value, minimum, method)


def certify_frame(sweep, body, limits, groove_inputs):
    """Prove the axial/radial ordering for the whole supported height law.

    The existing camera engine provides the common offset strip. In each
    meridian the left boundary is monotone, the groove occupies one axial
    interval, and the upper outer wall is piecewise affine. The inner/outer
    gap therefore attains its minimum at a corner or a bevel breakpoint.
    """
    g, h, b = sweep.groove, sweep.height, sweep.bevel
    eps = sweep.camera.aperture.tolerance.geometric_mm
    if not g.inner_bottom_depth_mm < g.lower_contact_depth_mm < g.upper_contact_depth_mm < h.minimum_depth:
        raise GeometryError("frame.sectionOrder", "The glass, flanges, groove and crest must have distinct ordered heights.")
    if b.start_depth_mm <= g.inner_bottom_depth_mm or g.lower_contact_depth_mm > b.start_depth_mm:
        raise GeometryError("frame.bevelRoot", "The inner bevel cannot enter the lower flange.")
    shoulder = g.outer_shoulder_depth_mm or g.upper_contact_depth_mm
    if shoulder >= h.minimum_depth - eps:
        raise GeometryError("frame.flangeThickness", "Upper flange thickness leaves no crest transition.")
    factor = displacement_lower_bound(sweep)
    if factor <= eps:
        raise GeometryError("frame.normal", "The continuous displacement has a degenerate section.")
    # At the upper groove face, a fixed bevel's greatest cut is at the
    # minimum crest. For angle mode the cut at that depth is crest-independent.
    low = h.minimum_depth
    width_at_contact = b.width_at(low) * max(0., (g.upper_contact_depth_mm - b.start_depth_mm) / (low - b.start_depth_mm))
    core = g.root_offset_mm * factor
    root = (g.root_offset_mm - width_at_contact) * factor
    rim = b.outside_rim_offset_mm - b.maximum_width_mm
    # Above the groove the outer wall never goes inward of the inner edge.
    # With an optional land the middle endpoint may be the local minimum.
    land_cut = b.width_at(low) * max(0., (shoulder - b.start_depth_mm) / (low - b.start_depth_mm))
    upper = min(g.flange_offset_mm - land_cut, rim) * factor
    overlap_at_skin = sweep.camera.section("leatherOpening").offset if body.materials.nominal.outer_finish else g.seat_offset_mm
    capture = (g.flange_offset_mm - overlap_at_skin) * factor
    ratio = 1.
    if b.outside_rim_offset_mm < overlap_at_skin:
        ratio = (g.flange_offset_mm - overlap_at_skin) / (g.flange_offset_mm - b.outside_rim_offset_mm)
    flange_upper = shoulder - g.upper_contact_depth_mm + ratio * (low - shoulder)
    checks = (
        _gate("radialWeb", root, limits.minimum_web, "continuousMeridionalLowerBound", eps),
        _gate("upperWall", upper, limits.minimum_web, "continuousMeridionalLowerBound", eps),
        _gate("capture", capture, g.minimum_capture_mm, "continuousRadialContactLowerBound", eps),
        _gate("upperFlange", flange_upper, groove_inputs.minimum_outer_thickness, "continuousAxialOverlap", eps),
        _gate("glassGap", g.glass_gap_mm, groove_inputs.minimum_glass_gap, "axialWorstTravel", eps),
    )
    return (core, root, upper, rim + b.maximum_width_mm - b.width_at(low),
            g.lower_contact_depth_mm - g.inner_bottom_depth_mm, flange_upper), checks


def _cell_bounds(points, size):
    return tuple((math.floor(min(getattr(p, axis) for p in points) / size),
                  math.floor(max(getattr(p, axis) for p in points) / size)) for axis in ("x", "y"))


@dataclass(frozen=True, slots=True)
class _Triangle:
    origin: Point3D
    edge_a: Vector3D
    edge_b: Vector3D

    def hit(self, origin, normal, epsilon):
        # Ray/triangle intersection, two-sided. Origin is on a known facet.
        cross = normal.cross(self.edge_b)
        det = self.edge_a.dot(cross)
        if abs(det) < epsilon:
            return math.inf
        delta = origin - self.origin
        u = delta.dot(cross) / det
        if not -epsilon <= u <= 1 + epsilon:
            return math.inf
        q = delta.cross(self.edge_a)
        v = normal.dot(q) / det
        if v < -epsilon or u + v > 1 + epsilon:
            return math.inf
        distance = self.edge_b.dot(q) / det
        return distance if distance > epsilon else math.inf


def sample_shell(sweep):
    """Build a periodic indexed mesh and measure discrete 3D normals into it."""
    samples = []
    last = -math.inf
    for station in sweep.path.stations:
        # Keep all span boundaries. Dense arc-length tables are useful for
        # positioning zones but need not all be mesh vertices.
        if station.t == 0 or station.length_mm - last >= .10:
            samples.append(station)
            last = station.length_mm
    rows = tuple(sweep.section_at(s.span, s.t).vertices for s in samples)
    columns = len(sweep.roles)
    n = len(rows)
    count = 0
    minimum_area = math.inf
    volume_terms = []
    triangles = []
    grid = defaultdict(list)
    rays = []
    epsilon = sweep.camera.aperture.tolerance.geometric_mm
    width = max(sweep.bevel.outside_rim_offset_mm, sweep.groove.flange_offset_mm)
    cell_size = max(1., width)
    ray_stride = max(1, n // 72)
    root = rows[0][0]
    for i, (row, next_row) in enumerate(zip(rows, rows[1:] + rows[:1])):
        for j in range(columns):
            k = (j + 1) % columns
            a, b, c, d = row[j], next_row[j], next_row[k], row[k]
            for points in ((a, b, c), (a, c, d)):
                p, q, r = points
                volume_terms.append((p - root).dot((q - root).cross(r - root)) / 6)
                triangle = _Triangle(p, q - p, r - p)
                outward = triangle.edge_a.cross(triangle.edge_b)
                area = outward.length / 2
                minimum_area = min(area, minimum_area)
                (x0, x1), (y0, y1) = _cell_bounds(points, cell_size)
                for x in range(x0, x1 + 1):
                    for y in range(y0, y1 + 1):
                        grid[x, y].append(count)
                if j in (0, 1) and i % ray_stride == 0 and points[1] is b and area > epsilon**2:
                    rays.append((count, p + (triangle.edge_a + triangle.edge_b) / 3, -outward / (2 * area)))
                count += 1
                triangles.append(triangle)
    volume = math.fsum(volume_terms)
    # The two wrapped axes share the same vertices and oppositely oriented
    # edges by construction. The chosen diagonal gives exactly 3*n*m edges.
    if minimum_area <= epsilon**2 or volume <= epsilon**3:
        raise GeometryError("frame.shell", "The sampled sweep is degenerate or has inverted orientation.")
    minimum = math.inf
    critical = (None, None)
    ray_limit = width + sweep.height.maximum_depth - sweep.groove.inner_bottom_depth_mm + cell_size
    for face, origin, direction in rays:
        end = origin + direction * ray_limit
        (x0, x1), (y0, y1) = _cell_bounds((origin, end), cell_size)
        candidates = {idx for x in range(x0, x1 + 1) for y in range(y0, y1 + 1) for idx in grid[x, y]}
        hit = min((triangles[idx].hit(origin, direction, epsilon) for idx in candidates if idx != face),
                  default=math.inf)
        if not math.isfinite(hit) or hit > ray_limit:
            raise GeometryError("frame.normalProbe", "A local inner-face normal did not exit the sampled shell.")
        if hit < minimum:
            minimum = hit
            critical = (origin, origin + direction*hit)
    if not rays:
        raise GeometryError("frame.normalProbe", "No usable local spatial normal was sampled.")
    witness = ShellWitness(n, count, n * columns - 3 * n * columns + count, minimum_area, volume, *critical)
    return witness, minimum, len(rays)
