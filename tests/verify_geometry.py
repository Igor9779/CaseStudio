"""Independent mathematical checks. These do NOT replace a native Fusion run."""
from pathlib import Path
import hashlib
import json
import math
import sys
import numpy as np
import pymupdf

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'FusionIPhone16Case'))
from specs import expected
from tools.iphone16_drawing import drawing_pdf


def line_distances(points, poly):
    a,b = poly[:-1],poly[1:]
    v = b-a
    good = np.sum(v*v,axis=1)>1e-20
    a,v = a[good],v[good]
    result=[]
    for start in range(0,len(points),128):
        block=points[start:start+128]
        t = np.clip(((block[:,None]-a)*v).sum(axis=2)/(v*v).sum(axis=1),0,1)
        result.extend(np.sqrt((((block[:,None]-a-t[:,:,None]*v)**2).sum(axis=2)).min(axis=1)))
    return np.array(result)


def nn_plateau_section(pdf, panel_depth):
    """Recover X of the right plateau slope at this Z from hashed Apple page 4."""
    with pymupdf.open(pdf) as drawing:
        items = drawing[3].get_drawings()[120]['items']
    # N–N linework. Item 521 is the 5.50 mm cone base. Items 393–404
    # follow the plateau's right slope to the adjacent rear-glass line 392.
    _, flash_right, flash_left = items[521]
    glass_y = items[392][1].y
    flash_x = (flash_right.x+flash_left.x)/2
    units_per_mm = (flash_right.x-flash_left.x)/5.50
    y = glass_y-panel_depth*units_per_mm
    for _,a,b in items[393:405]:
        if a.y<=y<=b.y:
            cross_x = a.x+(b.x-a.x)*(y-a.y)/(b.y-a.y)
            return 30.01+(cross_x-flash_x)/units_per_mm
    raise AssertionError('Panel plane misses the traced plateau transition in N–N')


def verify():
    d = json.loads((ROOT/'FusionIPhone16Case/drawing_data.json').read_text())
    pdf = drawing_pdf(d['source'])
    assert hashlib.sha256(pdf.read_bytes()).hexdigest()==d['source_sha256']
    curves = np.array(d['bezier_segments_mm'])
    anchors = np.array(d['anchors_mm'])
    assert np.max(abs(curves[:,0]-anchors[:-1])) < 1e-12
    assert np.max(abs(curves[:,-1]-anchors[1:])) < 1e-12
    t = np.linspace(0,1,2001)[:,None]
    dense = np.concatenate([(1-t)**3*c[0]+3*(1-t)**2*t*c[1]+3*(1-t)*t*t*c[2]+t**3*c[3] for c in curves])
    assert dense.min()>=-1e-10 and dense.max()<=17.4+1e-10, 'Nominal phone size must not bulge'
    assert np.all(np.diff(dense[:,0])<=1e-10) and np.all(np.diff(dense[:,1])>=-1e-10)
    # No reverse curvature: normal offsets of a convex contour remain regular.
    curvature_cross=[]
    for c in curves:
        dt=3*((1-t)**2*(c[1]-c[0])+2*(1-t)*t*(c[2]-c[1])+t*t*(c[3]-c[2]))
        ddt=6*((1-t)*(c[2]-2*c[1]+c[0])+t*(c[3]-2*c[2]+c[1]))
        cross=dt[:,0]*ddt[:,1]-dt[:,1]*ddt[:,0]
        curvature_cross.extend(cross)
    assert max(curvature_cross)<1e-7, 'Corner must be convex'
    for c,n in zip(curves[:-1],curves[1:]):
        a,b=c[3]-c[2],n[1]-n[0]
        assert abs(a[0]*b[1]-a[1]*b[0])<1e-8 and np.dot(a,b)>0, 'Tangent continuity'
    trace=np.array(d['pdf_trace_mm'])
    deviation=float(max(line_distances(dense,trace)))
    trace_samples=np.concatenate([a+(b-a)*np.linspace(0,1,101)[:,None] for a,b in zip(trace[:-1],trace[1:])])
    reverse=float(max(line_distances(trace_samples,dense)))
    assert max(deviation,reverse)<.02
    p=expected({"cameraClearance":.50})
    assert np.allclose([p['width'],p['height'],p['depth']],[74.23,150.24,10.01])
    assert p['rear_standoff']<=2.1
    trace_plateau=d['plateau_envelope_check']
    traced_r=trace_plateau['maximum_distance_to_camera_center_segment_mm']
    assert traced_r<12.55
    # Test both flash branches against the final cylindrical opening at EVERY
    # layer, including the thin H outer-cone part that begins at 1.75 mm outside.
    optical=[]
    for depth in np.linspace(-.1,p['rear_standoff'],501):
        distance=depth+.1
        h=2.75+min(distance,1.85)*math.tan(math.radians(48))+max(0,distance-1.85)*math.tan(math.radians(78.5))
        v=2.75+min(distance,2.05)*math.tan(math.radians(56))+max(0,distance-2.05)*math.tan(math.radians(78.5))
        optical.append(max(h,v))
    assert p['flash_opening_radius']-max(optical)>=.5-1e-9
    optical_r = max(optical)
    raw_clearance = 30.01-13.62-12.55-optical_r
    seat_r = 12.55+.20+.60+.10
    flange_r = 12.55+.20+.60+.35
    seat_clearance = 30.01-13.62-seat_r-p['flash_opening_radius']
    flange_clearance = 30.01-13.62-flange_r-p['flash_opening_radius']
    side_inner_x = nn_plateau_section(pdf,.40)
    side_outer_x = nn_plateau_section(pdf,1.40)
    bare_local_space = 30.01-optical_r-side_inner_x
    assert math.isclose(seat_clearance,-2.533841452769109,abs_tol=1e-9)
    assert raw_clearance < 0 and flange_clearance < 0
    assert .61<bare_local_space<.64
    # Even omitting the conservative whole plateau bound, the N–N section
    # cannot cover the preliminary frame allowances and the minimum web.
    assert bare_local_space < .20+.60+.10+.60
    # Page 5's uniform-dielectric keepout 2 starts at X=51.39-25.86/2.
    rf_left=51.39-25.86/2
    assert 30.01+p['flash_opening_radius']<rf_left
    # 55 degrees is referenced to the surface, so flare is cot(55), not tan(55).
    assert abs(p['control_flare']-1.2603735688)<1e-8
    # Evaluate dimensional sweeps independently of Fusion's expressions.
    sweep=[]
    for key,val in [('wallThickness',1.8),('fitClearance',.4),('phoneWidth',72),
                    ('phoneHeight',148),('phoneThickness',8),('backThickness',1.6)]:
        q=expected({"cameraClearance":.50,key:val})
        assert q['rear_standoff']<=2.1
        sweep.append(dict(parameter=key,value=val,expected=q))
    report=dict(status='offline_geometry_checks_passed_factory_v5_layout_blocked',
                native_fusion_run='NOT EXECUTED — user requested offline-only work',
                physical_fit='NOT TESTED',sha256=d['source_sha256'],
                deviation_spline_to_pdf_mm=deviation,deviation_pdf_to_spline_mm=reverse,
                expected_dimensions_mm=p,
                plateau_check=dict(source_page=2,source_detail='D',
                                   sampled_boundary_points=trace_plateau['sampled_boundary_points'],
                                   maximum_distance_to_camera_center_segment_mm=traced_r,
                                   chosen_envelope_radius_mm=12.55,frame_inner_clearance_mm=.20),
                camera_v5=dict(stadium_radius_mm=seat_r,width_mm=2*seat_r,length_mm=17.72+2*seat_r,
                               flash_center_mm=[30.01,22.48],flash_diameter_mm=2*p['flash_opening_radius'],
                               signed_seat_to_flash_mm=seat_clearance,minimum_tpu_web_mm=.60,
                               signed_plateau_envelope_to_optical_flash_mm=raw_clearance,
                               signed_frame_flange_to_flash_mm=flange_clearance,
                               nn_plateau_inner_panel_x_mm=side_inner_x,
                               nn_plateau_outer_panel_x_mm=side_outer_x,
                               raw_section_gap_to_round_flash_mm=bare_local_space),
                flash_minimum_radial_margin_mm=p['flash_opening_radius']-max(optical),
                flash_to_uniform_dielectric_region_x_margin_mm=rf_left-30.01-p['flash_opening_radius'],
                independent_parameter_sweep=sweep,
                limits=['Sampled PDF distance and N–N linework, not a certified CAD tolerance or 3D contour',
                        'No native BRep, mesh manifold, global thickness or physical fit verification yet'])
    (ROOT/'analysis/V5_offline_validation.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k not in ['independent_parameter_sweep']},indent=2))


if __name__=='__main__':
    verify()
