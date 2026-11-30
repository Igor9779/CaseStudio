"""Independent mathematical comparisons with the published baseline."""

import ast
from dataclasses import asdict, dataclass
from fractions import Fraction
import json
import math
import sys

from witnesses import ROOT, nominal_plan, read

from geometry_core import CubicBezier, LineSegment


@dataclass(frozen=True)
class Comparison:
    name: str
    count: int
    maximum: float
    tolerance: float
    reference: float
    actual: float
    unit: str = "mm"

    @property
    def passed(self):
        return self.maximum <= self.tolerance


def compare(name, pairs, tolerance=1e-10, unit="mm"):
    values = list(pairs)
    ref,actual = max(values,key=lambda pair:abs(pair[0]-pair[1]))
    assert all(math.isfinite(x) and math.isfinite(y) for x,y in values)
    return Comparison(name,len(values),abs(ref-actual),tolerance,ref,actual,unit)


def xy_reference(poles,t):
    a,b,c,d = poles
    u = 1-t
    x,y = (u**3*x0 + 3*u*u*t*x1 + 3*u*t*t*x2 + t**3*x3 for x0,x1,x2,x3 in zip(a,b,c,d))
    dx,dy = (u*u*(x1-x0)+2*u*t*(x2-x1)+t*t*(x3-x2) for x0,x1,x2,x3 in zip(a,b,c,d))
    speed = math.hypot(dx,dy)
    return x,y,dx/speed,dy/speed


def original_contour(params):
    """Use the original Detail A poles and transformations from Builder.outline."""
    raw = read("FusionIPhone16Case/drawing_data.json")["bezier_segments_mm"]
    w,h = params["phoneWidth"],params["phoneHeight"]
    transforms = (lambda a,b:(w-a,b), lambda a,b:(w-b,h-a),
                  lambda a,b:(a,h-b), lambda a,b:(b,a))
    corners = [[tuple(convert(*point) for point in span) for span in raw] for convert in transforms]
    pieces = []
    for i, corner in enumerate(corners):
        pieces.extend(corner)
        pieces.append((corner[-1][-1], corners[(i+1)%4][0][0]))
    return pieces


def contour_cases(body, params):
    original = original_contour(params)
    source = body.factory.outline.source.segments
    points, offsets, thickness = [], [], []
    d = params["fitClearance"]
    w = params["wallThickness"]
    for i,(raw, piece) in enumerate(zip(original,source,strict=True)):
        controls = piece.control_points if isinstance(piece,CubicBezier) else (piece.start,piece.end)
        points.extend((value,actual) for pair,p in zip(raw,controls,strict=True) for value,actual in zip(pair,p.coords))
        for j in range(9):
            t = j/8
            if len(raw) == 4:
                x,y,dx,dy = xy_reference(raw,t)
            else:
                (a,b),(c,e) = raw
                length = math.hypot(c-a,e-b)
                dx,dy = (c-a)/length,(e-b)/length
                x,y = a+(c-a)*t,b+(e-b)*t
            for contour, distance in ((body.cavity,d),(body.outer,d+w),(body.screen_opening,d-params["retentionInset"])):
                expected = x+dy*distance,y-dx*distance
                offsets.extend(zip(expected,contour.point(i,t).coords))
            thickness.append((w,body.outer.point(i,t).distance_to(body.cavity.point(i,t))))
    return (compare("factory-contour-poles",points),
            compare("parallel-cavity-exterior-rim",offsets),compare("normal-wall-thickness",thickness))


def section_cases(body, params):
    section, = body.factory.sections
    pairs = [(0,1.62),(0,2.12),(.02,2.61),(.13,3.09),(.40,3.50),(.81,3.77)]
    reference = [(x,params["phoneThickness"]/2+sign*z)
                 for sign,rows in ((-1,reversed(pairs)),(1,pairs)) for x,z in rows]
    calculated = [section.segments[0].start,*[c.end for c in section.segments]]
    return compare("body-detail-B-sections",(pair for row,point in zip(reference,calculated,strict=True)
                                              for pair in zip(row,point.coords)))


def access_cases(plan, witness):
    source = ast.parse((ROOT/"FusionIPhone16Case/FusionIPhone16Case.py").read_text(encoding="utf-8"))
    fn = next(node for node in ast.walk(source) if isinstance(node,ast.FunctionDef) and node.name=="wall_opening_profile")
    controls = next(ast.literal_eval(node.value) for node in fn.body if isinstance(node,ast.Assign) and
                    any(target.id=="segments" for target in node.targets))
    layout, shoulder, sections = [], [], []
    p = witness["parameters"]
    for old, opening in zip(witness["access"],plan.openings,strict=True):
        assert (old["wall"],old["name"]) == (opening.side,opening.name)
        fields = (
            ("low_mm",opening.low),("high_mm",opening.high),("start_mm",opening.start),
            ("end_mm",opening.end),("depth_mm",opening.cut_depth),("floor_mm",opening.floor_z),
            ("lip_top_mm",opening.lip_z),("minimum_clearance_above_lip_mm",opening.minimum_clearance),
        )
        layout.extend((old[k],value) for k,value in fields)
        base = {"left":0.,"right":p["phoneWidth"],"bottom":p["phoneHeight"]}[opening.side]
        layout.append((old["outer_mm"],base+opening.tool_outward))
        if "corner_projection_mm" in old:
            layout.append((old["corner_projection_mm"],opening.corner_projection))
        high = p["caseTop"]
        for boundary, sign, arm in ((old["low_mm"],1,opening.transitions.approach),
                                      (old["high_mm"],-1,tuple(s.reversed() for s in reversed(opening.transitions.departure)))):
            for row, span in zip(controls,arm,strict=True):
                for (u,z),point in zip(row,span.control_points,strict=True):
                    u,z = float(Fraction(u)),float(Fraction(z))
                    expected = boundary+sign*(u-1)*old["transition_mm"],(1-z)*high+z*old["lip_top_mm"]
                    shoulder.extend(zip(expected,point.coords))
        bends = witness["bends"]
        rx,rz = bends["outer_bend_normal_mm"],bends["outer_bend_vertical_mm"]
        radii = ((p["outerFillet"],)*2,(rx,rz),(rx,rz),(p["outerFillet"],)*2)
        dims = (old["start_mm"],old["low_mm"],old["high_mm"],old["end_mm"])
        external = p["fitClearance"]+p["wallThickness"]
        for bend,(nx,nz),station in zip(opening.transitions.exterior_sections,radii,dims,strict=True):
            z = -p["rearStandOff"]
            rows = ((external-nx,z),(external-.4477152501692066*nx,z),
                    (external,z+.4477152501692066*nz),(external,z+nz))
            sections.extend((expected,actual) for row,point in zip(rows,bend.curve.control_points,strict=True)
                            for expected,actual in zip(row,point.coords))
            sections.extend(((station,bend.station),(nx,bend.radial_radius),(nz,bend.vertical_radius)))
        inner = opening.transitions.inner
        sections.extend(((bends["inner_bend_mm"],inner.end.y-inner.start.y),
                         (bends["inner_bend_mm"],inner.end.x-inner.start.x)))
    return (
        compare("access-intervals-and-lips",layout),
        compare("longitudinal-G2-shoulder-poles",shoulder),
        compare("transverse-sections",sections),
    )


def magsafe_cases(plan,witness):
    old, actual = witness["magnets"],plan.magnets
    keys = {
        "outer_radius_mm":actual.ring.radius, "inner_radius_mm":actual.ring.inner.segments[0].radius,
        "ring_width_mm":actual.ring_width, "alignment_radius_mm":actual.alignment.radius,
        "alignment_length_mm":actual.alignment.outline.bounds().size.y,
        "alignment_straight_mm":actual.alignment.core.size.y,
        "edge_gap_mm":actual.edge_gap, "center_offset_mm":actual.alignment_center.y-actual.center.y,
        "exterior_z_mm":plan.body.rear_z, "interior_z_mm":actual.pocket_face_z,
        "pocket_floor_z_mm":actual.pocket_floor_z, "depth_mm":actual.depth,
        "remaining_back_mm":actual.rear_skin, "insert_protrusion_without_glue_mm":actual.insert_protrusion,
        "gap_to_glass_without_glue_mm":actual.glass_gap_without_finish,
    }
    pairs = [(old[key],new) for key,new in keys.items()]
    pairs.extend(zip(old["center_mm"],actual.center.coords))
    pairs.extend(zip(old["alignment_center_mm"],actual.alignment_center.coords))
    for box, pocket in zip(old["bounds_mm"],(actual.ring,actual.alignment),strict=True):
        b = pocket.outline.bounds()
        pairs.extend(zip(box,(*b.minimum.coords,*b.maximum.coords)))
    return compare("magsafe-positions-pockets-and-layers",pairs)


def collect():
    b = nominal_plan()
    data = read("tests/case_geometry_python/fixtures/v64_nominal_witnesses.json")
    params = data["parameters"]
    archive = read("analysis/V6_4_experimental_geometry.json")
    f = archive["frame_dimensions_mm"]
    m = archive["measured"]
    metrics = [
        (params["bodyTop"],b.body.wall_top_z), (params["caseTop"],b.body.rim_top_z),
        (-params["rearAirGap"],b.body.floor_z), (-params["rearStandOff"],b.body.rear_z),
        (params["wallThickness"],b.body.wall_thickness),(params["backThickness"],b.body.back_thickness),
        (params["fitClearance"],b.body.fit_x),(params["fitClearance"],b.body.fit_y),
        (params["innerFillet"],b.body.inner_transition_radius),
        (params["outerFillet"],b.body.outer_transition_radius),
        (params["lipFillet"],b.body.screen_lip_radius),
    ]
    material = [
        (f["leather"],b.materials.nominal.leather),(f["adhesive"],b.materials.nominal.outer_adhesive),
        (f["adhesive"],b.materials.nominal.inner_adhesive),(f["lining"],b.materials.nominal.lining),
        (m["retained_axial_mm"],b.materials.camera_retained_stack),
        (m["lining_to_glass_mm"],b.materials.bare_glass_gap),
        (m["no_extra_adhesive_magsafe_glass_gap_mm"],b.magnets.glass_gap_with_finish),
    ]
    return (
        *contour_cases(b.body,params),section_cases(b.body,params),
        compare("nominal-bounds-and-datums",[*zip(data["bounds"],b.body.bbox.size.coords),*metrics]),
        compare("archived-native-bbox",zip(data["measuredBounds"],b.body.bbox.size.coords),.03),
        *access_cases(b,data),magsafe_cases(b,data),compare("material-stack",material),
    )


if __name__=="__main__":
    checks = collect()
    print(json.dumps([asdict(c)|{"passed":c.passed} for c in checks],indent=2))
    sys.exit(not all(c.passed for c in checks))
