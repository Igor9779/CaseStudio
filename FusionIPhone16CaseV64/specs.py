"""Dimensions of the separate, experimental V6.4 camera frame (mm)."""
MODEL_NAME = 'iPhone_16_Leather_MagSafe_V6_4_Experimental'
CASE_NAME = 'TPU_Case'
FRAME_NAME = 'Camera_Frame'
LEATHER = .50
LINING = .25
ADHESIVE = .05
WALL = .72
FIT = .05
CAPTURE = .20
BEVEL = .16
LOWER_FLANGE = .18
LINER_RELIEF = .10
AXIAL_PLAY = .05
VALIDATED_SHIFT = .025
LENS_STANDOFF = .20
MIN_UPPER_FLANGE = .20
SECTION_TOLERANCE = .01
SEAT = WALL+FIT
FLANGE = SEAT+CAPTURE
LINER_CUT = FLANGE+LINER_RELIEF


def certified_dimensions():
    return {
        'leather':LEATHER, 'lining':LINING, 'adhesive':ADHESIVE, 'wall':WALL,
        'fit':FIT, 'capture':CAPTURE, 'bevel':BEVEL, 'axial_play':AXIAL_PLAY,
        'lower_flange':LOWER_FLANGE, 'liner_relief':LINER_RELIEF, 'validated_shift':VALIDATED_SHIFT,
        'lens_standoff':LENS_STANDOFF, 'minimum_upper_flange':MIN_UPPER_FLANGE,
        'section_tolerance':SECTION_TOLERANCE,
    }


def low_boundaries(air, back):
    skin = air+back+ADHESIVE+LEATHER
    lower_contact = air-AXIAL_PLAY/2
    upper_contact = skin+AXIAL_PLAY/2
    return skin, lower_contact, upper_contact


def frame_rings(base, normal, crest, air, back):
    """Closed section, starting at the glass-facing inner edge.

    The section is swept in the plane of each spline normal. Ring tuples
    contain (x, y, depth), with depth positive outside the rear glass.
    """
    skin, lower, upper = low_boundaries(air, back)
    rim_wall = WALL+.045
    rows = (
        (0., lower-LOWER_FLANGE), (0., skin),
        (BEVEL, None), (BEVEL+rim_wall, None),
        (FLANGE, upper), (WALL, upper), (WALL, lower),
        (FLANGE, lower), (FLANGE, lower-LOWER_FLANGE),
    )
    return [[(x+offset*nx, y+offset*ny, crown if depth is None else depth)
             for (x, y), (nx, ny), crown in zip(base, normal, crest)]
            for offset, depth in rows]


def section_ring(base, normal, offset, depth=0.):
    return [(x+offset*nx, y+offset*ny, depth)
            for (x, y), (nx, ny) in zip(base, normal)]


def periodic_span(points, index):
    """Exact cubic Bézier segment of the periodic uniform cubic B-spline."""
    a, b, c, d = (points[i % len(points)] for i in range(index-1, index+3))
    return [
        tuple((w+4*x+y)/6 for w,x,y in zip(a,b,c)),
        tuple((2*x+y)/3 for x,y in zip(b,c)),
        tuple((x+2*y)/3 for x,y in zip(b,c)),
        tuple((x+4*y+z)/6 for x,y,z in zip(b,c,d)),
    ]


def spline_patches(points, per_patch):
    """Return clamped groups with shared C2 joins; the last wraps to the first."""
    patches = []
    for start in range(0, len(points), per_patch):
        stop = min(start+per_patch, len(points))
        poles = periodic_span(points,start)
        for i in range(start+1,stop):
            poles.extend(periodic_span(points,i)[1:])
        knots = [0.]*4+[float(i) for i in range(1,stop-start) for _ in range(3)]+[float(stop-start)]*4
        patches.append((poles,knots))
    return patches
