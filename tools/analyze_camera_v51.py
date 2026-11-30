"""Offline screen for V5.1. PDF section witnesses are not a 3D phone surface."""
from itertools import product
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pymupdf

if __package__:
    from .iphone16_drawing import drawing_pdf
else:
    from iphone16_drawing import drawing_pdf

ROOT = Path(__file__).resolve().parents[1]

CAMERA_X, CAMERA_Y1, CAMERA_Y2 = 13.62, 13.62, 31.34
FLASH_X, FLASH_Y, FLASH_DEVICE_R = 30.01, 22.48, 3.14
MIC_X, MIC_Y, MIC_R = 20.54, 22.48, .50
AXIS_DISTANCE = FLASH_X-CAMERA_X
CAMERA_SPAN = CAMERA_Y2-CAMERA_Y1
PHONE_THICKNESS = 7.81
INNER_Z, OUTER_Z = .40, 1.40  # Audited prototype faces, d = -Z.
WEB = .60  # minCutoutWeb in the Fusion generator
INTERPOLATION_RESERVE = .05  # study assumption, in addition to the measured minimum retreats
GLASS_RESERVE = .10
RING_X, RING_Y, RING_R = 71.63/2, 147.64/2, 27.50


def linked_trace(items, transform):
    """Convert indexed PDF linework to strictly ordered physical depth stations."""
    stations = sorted({transform(p) for tag,*points in items if tag=='l' for p in points})
    depth, coordinate = np.array(stations).T
    if np.any(np.diff(depth)<=0):
        raise ValueError('The chosen plateau slope is not single-valued in section')
    return depth, coordinate


def load_traces(data):
    pdf = drawing_pdf(data['source'])
    if hashlib.sha256(pdf.read_bytes()).hexdigest()!=data['source_sha256']:
        raise ValueError('The indexed linework must be audited again for this revision')
    with pymupdf.open(pdf) as drawing:
        section_items = drawing[3].get_drawings()
        detail = drawing[1].get_drawings()[284]['items']

    nn, ll, ss = (section_items[n]['items'] for n in (120,121,117))
    # N–N, tip of the flash cone base provides horizontal origin and scale.
    _, right, left = nn[521]
    scale = (right.x-left.x)/5.50
    flash_axis = (right.x+left.x)/2
    glass = nn[392][1].y

    # L–L, axial ordinates aligned to the dimensioned ends of the plateau top.
    top, bottom = ll[854][2].y, ll[690][1].y
    vertical_scale = (bottom-top)/(41.00-3.97)
    ll_glass = ll[689][1].x

    # S–S is at Y=8.18 mm, away from the two symmetry axes. The lens glass
    # midpoint gives rear-view X=13.62 and the plateau height gives scale.
    ss_glass = ss[529][2].y
    ss_scale = (ss[490][1].y-ss_glass)/1.85
    ss_lens_axis = (ss[596][1].x+ss[596][2].x)/2

    # Detail D contains the plan silhouette of the full transition. Its X/Y
    # extrema, not this full footprint as a through-bore, anchor the retreat.
    detail_scale = (1064.493896484375-1038.4437255859375)/6.28
    origin = np.array((926.9747314453125,82.91265869140625))
    vertices = (np.array([(p.x,p.y) for tag,*pts in detail[196:549] if tag=='l' for p in pts])-origin)/detail_scale
    return {
        'left': linked_trace(nn[415:432],lambda p:((glass-p.y)/scale,FLASH_X+(p.x-flash_axis)/scale)),
        'right': linked_trace(nn[393:405],lambda p:((glass-p.y)/scale,FLASH_X+(p.x-flash_axis)/scale)),
        'top': linked_trace(ll[819:855],lambda p:((p.x-ll_glass)/scale,3.97+(p.y-top)/vertical_scale)),
        'bottom': linked_trace(ll[690:722],lambda p:((p.x-ll_glass)/scale,3.97+(p.y-top)/vertical_scale)),
        'off_axis_right': linked_trace(ss[490:530],lambda p:((p.y-ss_glass)/ss_scale,CAMERA_X+(ss_lens_axis-p.x)/ss_scale)),
        'off_axis_left': linked_trace(ss[663:701],lambda p:((p.y-ss_glass)/ss_scale,CAMERA_X+(ss_lens_axis-p.x)/ss_scale)),
    }, vertices


def sample(traces, depth):
    return {key:np.interp(depth,z,value) for key,(z,value) in traces.items()}


def body_radii(rect, vertices, reserve=INTERPOLATION_RESERVE):
    """Known section lower bound and a conditional erosion model for other angles.

    The outer Detail D stadium contains the plan trace. Use the smallest of the
    four measured retreats from the full silhouette. The extra radius can only
    cover uncertainty up to its stated size. S–S is an independent witness.
    """
    left,right = rect['left'],rect['right']
    top,bottom = rect['top'],rect['bottom']
    off_axis = np.maximum(abs(rect['off_axis_left']-CAMERA_X),abs(rect['off_axis_right']-CAMERA_X))
    witness = np.maximum.reduce([CAMERA_X-left,right-CAMERA_X,CAMERA_Y1-top,bottom-CAMERA_Y2,
                                 np.hypot(off_axis,CAMERA_Y1-8.18)])
    xmin,ymin = vertices.min(axis=0)
    xmax,ymax = vertices.max(axis=0)
    traced = np.hypot(vertices[:,0]-CAMERA_X,
                      vertices[:,1]-np.clip(vertices[:,1],CAMERA_Y1,CAMERA_Y2)).max()
    retreat = np.minimum.reduce([left-xmin,xmax-right,top-ymin,ymax-bottom])
    return witness, np.maximum(witness,traced-np.maximum(0,retreat)+reserve)


def flash_radii(depth):
    distance = np.asarray(depth)+PHONE_THICKNESS-7.71
    def cone(transition, angle):
        return (2.75+np.minimum(distance,transition)*math.tan(math.radians(angle/2))
                +np.maximum(0,distance-transition)*math.tan(math.radians(157/2)))
    h,v = cone(1.85,96),cone(2.05,112)
    return h,v,np.maximum.reduce([np.full_like(h,FLASH_DEVICE_R),h,v])


def web_between(depth, camera_radius, flash_radius):
    """XY ligament and distance between the two voids in the flash-axis section.

    For two vertical stadium/disk profiles on these axes the closest in-plane
    points always occur at Y=FLASH_Y, even at different Z stations. Each XZ
    wall is a line segment between stations. A closest pair on two disjoint
    segments includes an endpoint unless they are parallel (which also allows
    projection of an endpoint). Minimise continuously over each segment.
    """
    xy = AXIS_DISTANCE-camera_radius-flash_radius
    minimum = np.argmin(xy)
    if xy[minimum]<=0:
        return dict(minimum_xy_mm=float(xy[minimum]),minimum_3d_mm=0.0,
                    camera_depth_at_minimum_mm=float(depth[minimum]),flash_depth_at_minimum_mm=float(depth[minimum]))
    cam = np.column_stack((CAMERA_X+camera_radius,depth))
    flash = np.column_stack((FLASH_X-flash_radius,depth))

    def closest(points, segments):
        vectors = np.diff(segments,axis=0)
        delta = points[:,None,:]-segments[None,:-1,:]
        projected = np.clip((delta*vectors).sum(axis=2)/(vectors**2).sum(axis=1),0,1)
        squared = ((delta-projected[:,:,None]*vectors)**2).sum(axis=2)
        p,s = np.unravel_index(squared.argmin(),squared.shape)
        z = depth[s]+projected[p,s]*(depth[s+1]-depth[s])
        return float(np.sqrt(squared[p,s])),float(depth[p]),float(z)

    d1,c1,f1 = closest(cam,flash)
    d2,f2,c2 = closest(flash,cam)
    distance,camera_depth,flash_depth = min((d1,c1,f1),(d2,c2,f2))
    return dict(minimum_xy_mm=float(xy[minimum]),minimum_3d_mm=distance,
                camera_depth_at_minimum_mm=camera_depth,flash_depth_at_minimum_mm=flash_depth)


def sidewall_axis_margin(data):
    """Axis-to-inner-fillet boundary using chords of the original top-left spline."""
    p = np.asarray(data['bezier_segments_mm'])[:,:,::-1]
    t = np.linspace(0,1,65)[:,None]
    u = 1-t
    points = []
    for a,b,c,d in p:
        xy = u**3*a+3*u*u*t*b+3*u*t*t*c+t**3*d
        velocity = u*u*(b-a)+2*u*t*(c-b)+t*t*(d-c)
        normal = velocity[:,::-1]*[1,-1]/np.linalg.norm(velocity,axis=1)[:,None]
        points.extend(xy+.10*normal)  # fitClearance - innerFillet
    points = np.asarray(points)
    chord = np.diff(points,axis=0)
    length = np.linalg.norm(chord,axis=1)
    keep = length>1e-12
    normals = chord[keep,::-1]*[-1,1]/length[keep,None]
    center_top = np.array([CAMERA_X,CAMERA_Y1])
    return min(CAMERA_X+.10,CAMERA_Y1+.10,((center_top-points[:-1][keep])*normals).sum(axis=1).min())


def smooth_radius_profile(depth, radius, tolerance=.00035):
    """Fit monotone cubic Hermite spans to all audited radius stations."""
    selected = [0,len(depth)-1]
    while True:
        z,r = depth[selected],radius[selected]
        h = np.diff(z)
        slope = np.diff(r)/h
        tangents = [slope[0]]
        for i in range(1,len(z)-1):
            a,b = 2*h[i]+h[i-1],h[i]+2*h[i-1]
            tangents.append((a+b)/(a/slope[i-1]+b/slope[i]))
        tangents.append(slope[-1])
        controls = np.column_stack((r[:-1],r[:-1]+h*np.array(tangents[:-1])/3,
                                    r[1:]-h*np.array(tangents[1:])/3,r[1:]))
        # Limit derivatives at a shared knot if needed to preserve monotonicity
        # on both sides of it. Endpoints always remain on the audited profile.
        scale = np.ones(len(z))
        for i, row in enumerate(controls):
            if row[1]<row[2]:
                ratio = (row[0]-row[3]) / ((row[0]-row[1])+(row[2]-row[3]))
                scale[i:i+2] = np.minimum(scale[i:i+2],ratio)
        controls[:,1] = r[:-1]+h*np.array(tangents[:-1])*scale[:-1]/3
        controls[:,2] = r[1:]-h*np.array(tangents[1:])*scale[1:]/3
        index = np.clip(np.searchsorted(z,depth)-1,0,len(h)-1)
        t = (depth-z[index])/h[index]
        u = 1-t
        weights = np.column_stack((u**3,3*u*u*t,3*u*t*t,t**3))
        error = abs((weights*controls[index]).sum(axis=1)-radius)
        if error.max()<=tolerance:
            return [[float(lo),float(hi),row.tolist()] for lo,hi,row in zip(z,z[1:],controls)], float(error.max())
        selected = sorted([*selected,int(error.argmax())])


def cap_margin_to_magsafe(radius):
    # The ring's outer disk is conservative. The alignment capsule begins at
    # Y=108.12 and is further from all apertures in this study.
    return math.hypot(CAMERA_X-RING_X,CAMERA_Y2-RING_Y)-RING_R-radius


def flange_envelope_gap(camera_at_face, fit, reach, reduction, inner_required, wall, flash):
    # The groove floor still follows the TPU bore. Only the flange rim loses
    # some radial engagement along the generator facing the flash.
    flash_side = np.maximum(camera_at_face-fit+reach-reduction,inner_required+wall)
    return float(np.min(AXIS_DISTANCE-flash_side-flash))


def screen_frame_options(survivors, traces, vertices):
    """Check axial fit, positive capture and both rim silhouettes on the flash axis."""
    tested, optics_clear = 0,0
    passed = dict(symmetric=0,flash_side_relieved=0)
    limits = list(product((.05,.10,.15),(.18,.20,.25,.40),(.20,.25,.30)))
    for slack,inner,outer in limits:
        if inner>INNER_Z-GLASS_RESERVE-slack+1e-9:
            continue
        d_in = np.linspace(INNER_Z-slack-inner,INNER_Z,101)
        d_out = np.linspace(OUTER_Z,OUTER_Z+slack+outer,101)
        geom = [(body_radii(sample(traces,z),vertices)[1],flash_radii(z)[2]) for z in (d_in,d_out)]
        for bounds,clearance,wall,fit,optical_allowance in survivors:
            for reach,reduction in product((.20,.25,.35),(0,.05,.10)):
                if reach-fit-reduction<.10-1e-9:
                    continue
                tested += 1
                gaps = [flange_envelope_gap(cam,fit,reach,reduction,body+clearance,wall,optical+optical_allowance)
                        for cam,(body,optical) in zip(bounds,geom)]
                if min(gaps)>0:
                    optics_clear += 1
                    passed['flash_side_relieved' if reduction else 'symmetric'] += 1
    return dict(tested_with_axial_and_capture_constraints=tested,conditional_optical_passes=optics_clear,
                conditional_passes_by_flange_shape=passed,required_local_radial_capture_mm=.10)


def trial_metrics(depth, body, camera, optical, flash, wall, fit, reach, axial_slack,
                  inner_flange, outer_flange, trace, vertices, optical_allowance, clearance,
                  axis_margin, reduction=0):
    result = web_between(depth,camera,flash)
    # Include float towards either face in each independent worst case.
    minimum_depth = INNER_Z-axial_slack-inner_flange
    maximum_depth = OUTER_Z+axial_slack+outer_flange
    if minimum_depth<=0:
        raise ValueError('The inner flange reaches the rear glass datum')
    inside = np.linspace(minimum_depth,INNER_Z,101)
    outside = np.linspace(OUTER_Z,maximum_depth,101)
    imin = body_radii(sample(trace,inside),vertices)[1]+clearance
    omax = body_radii(sample(trace,outside),vertices)[1]+clearance
    # Model only required envelopes in the paper study. The inner flange
    # widens nearer the glass to retain the specified radial wall.
    inner_r = np.maximum(camera[0]-fit+reach,imin+wall)
    outer_r = np.maximum(camera[-1]-fit+reach,omax+wall)
    flange_radius = float(max(inner_r.max(),outer_r.max()))
    insert_available = INNER_Z-GLASS_RESERVE-axial_slack
    rim_to_flash_inner = flange_envelope_gap(camera[0],fit,reach,reduction,imin,wall,
                                              flash_radii(inside)[2]+optical_allowance)
    rim_to_flash_outer = flange_envelope_gap(camera[-1],fit,reach,reduction,omax,wall,
                                              flash_radii(outside)[2]+optical_allowance)
    result.update(
        camera_radius_mm=[float(camera[0]),float(camera[-1])],
        camera_width_mm=[float(2*camera[0]),float(2*camera[-1])],
        camera_length_mm=[float(CAMERA_SPAN+2*camera[0]),float(CAMERA_SPAN+2*camera[-1])],
        flash_diameter_mm=[float(2*flash[0]),float(2*flash[-1])],
        block_to_tpu_mm=float(min(camera-body)), block_to_frame_mm=float(min(camera-body-wall-fit)),
        flash_optical_margin_mm=float(min(flash-optical)),
        microphone_to_frame_mm=float(min(camera-wall-fit))-abs(MIC_X-CAMERA_X)-MIC_R,
        panel_thickness_z_mm=OUTER_Z-INNER_Z, radial_wall_mm=wall, radial_fit_mm=fit,
        retaining_reach_mm=reach, effective_capture_mm=reach-fit, groove_z_mm=OUTER_Z-INNER_Z+axial_slack,
        flash_side_rim_relief_mm=reduction, flash_side_capture_mm=reach-fit-reduction,
        flange_axial_available_mm=insert_available, inner_flange_target_mm=inner_flange,
        flange_to_flash_mm=min(rim_to_flash_inner,rim_to_flash_outer),
        outer_flange_to_camera_glass_along_z_mm=3.48-maximum_depth,
        tpu_to_sidewall_mm=float(axis_margin-max(camera)),
        flange_to_sidewall_mm=float(axis_margin-flange_radius), tpu_to_magsafe_mm=cap_margin_to_magsafe(float(max(camera))),
        flange_to_magsafe_mm=cap_margin_to_magsafe(flange_radius))
    return result


def analyze(data):
    traces, vertices = load_traces(data)
    # Dense XY stations for the parameter search. Include all trace knots in
    # the slab so its piecewise-linear witnesses are tested at changes of slope.
    knots = np.concatenate([line[0] for line in traces.values()])
    grid = np.unique(np.r_[np.linspace(INNER_Z,OUTER_Z,251),knots[(knots>INNER_Z)&(knots<OUTER_Z)]])
    sections = sample(traces,grid)
    witness, body = body_radii(sections,vertices)
    _,_,optical = flash_radii(grid)
    axes = sidewall_axis_margin(data)
    # Independent N–N impossibility bound for *any* straight rear aperture
    # clearing this trace, even if the silhouette outside this section is unknown.
    straight_limit = AXIS_DISTANCE-optical[-1]-WEB
    straight_budget = FLASH_X-optical[-1]-sections['right'][0]-WEB
    fixed = []
    for width,diameter in [(23.50,8),(23,8),(22.50,9),(22,9),(21.60,9.95),(21.60,10.15)]:
        fixed.append(dict(camera_width_mm=width,camera_length_mm=width+CAMERA_SPAN,
                          flash_diameter_mm=diameter,xy_web_mm=AXIS_DISTANCE-width/2-diameter/2,
                          block_room_against_witness_mm=width/2-witness.max(),
                          optical_margin_mm=diameter/2-optical.max(),
                          meets_necessary_limits=bool(AXIS_DISTANCE-width/2-diameter/2>=WEB
                              and width/2>=witness.max() and diameter/2>=optical.max())))

    totals = dict(straight_cylindrical=0,straight_conical=0,double_linear_xy=0, double_linear_3d=0,
                  double_profiled_xy=0,double_profiled_3d=0)
    survivors = []
    options = list(product((.10,.15,.20),(.35,.40,.45,.60),(.05,.08,.10,.15),(.05,.10,.15,.20,.50)))
    outer_cylindrical = optical[-1]
    straight_taper = body[0]+(body[-1]-body[0])*(grid-INNER_Z)/(OUTER_Z-INNER_Z)
    for clearance,wall,fit,flash_allowance in options:
        extra = clearance+wall+fit
        totals['straight_cylindrical'] += bool(AXIS_DISTANCE-max(body)-extra-outer_cylindrical-flash_allowance>=WEB)
        # Both flash variants have the same outer radius and thus the same
        # minimum section for a constant camera opening.
        totals['straight_conical'] += bool(AXIS_DISTANCE-max(body)-extra-optical[-1]-flash_allowance>=WEB)
        for name, taper in (('double_linear',straight_taper),('double_profiled',body)):
            if np.min(taper-body)<-1e-9:
                continue
            total_budget = extra+flash_allowance
            if np.min(AXIS_DISTANCE-taper-optical)-total_budget>=WEB:
                totals[name+'_xy']+=1
                metric = web_between(grid,taper+extra,optical+flash_allowance)
                if metric['minimum_3d_mm']>=WEB:
                    totals[name+'_3d']+=1
                    survivors.append((taper[[0,-1]]+extra,clearance,wall,fit,flash_allowance))

    # Off-line candidates, including a deliberately tight set to estimate
    # sensitivity. These dimensions are neither Fusion parameters nor prints.
    trials = {}
    for name,flash_margin,clearance,wall,fit,reach,inner,outer,reduction in [
        ('linear_standard',.10,.10,.40,.10,.25,.18,.20,0),
        ('profiled_standard',.10,.10,.40,.10,.25,.18,.20,0),
        ('profiled_tight',.10,.10,.40,.05,.25,.18,.20,0),
        ('profiled_tight_relieved',.10,.10,.40,.05,.25,.18,.20,.05),
        ('profiled_small_nozzle',.05,.10,.35,.05,.25,.18,.20,0),
        ('profiled_v5_frame_values',.50,.20,.60,.10,.35,.40,.20,0),
    ]:
        taper = straight_taper if name.startswith('linear') else body
        # For the .40 mm inner-flange target, reaching the glass is already a
        # confirmed rejection. Other output fields still describe the bores.
        if inner+.10>=INNER_Z:
            metrics = web_between(grid,taper+clearance+wall+fit,optical+flash_margin)
            metrics.update(flange_axial_available_mm=INNER_Z-GLASS_RESERVE-.10,inner_flange_target_mm=inner)
        else:
            metrics = trial_metrics(grid,body,taper+clearance+wall+fit,optical,optical+flash_margin,
                                    wall,fit,reach,.10,inner,outer,traces,vertices,flash_margin,clearance,axes,reduction)
            for error in (.05,.10):
                metrics[f'web_after_extra_radius_{error:.2f}_mm'] = web_between(
                    grid,taper+clearance+wall+fit+error,optical+flash_margin)['minimum_3d_mm']
        trials[name] = metrics

    study = sample(traces,np.array([.12,.20,.40,.60,.80,1.0,1.20,1.40,1.60,1.70]))
    depths = [.12,.20,.40,.60,.80,1.0,1.20,1.40,1.60,1.70]
    study_lower,study_upper = body_radii(study,vertices)
    fh,fv,fr = flash_radii(depths)
    station_table = [
        dict(depth_mm=z,x_range_nn_mm=[study['left'][i],study['right'][i]],y_range_ll_mm=[study['top'][i],study['bottom'][i]],
             capsule_radius_observed_lower_bound_mm=study_lower[i],capsule_radius_conditional_model_mm=study_upper[i],
             flash_h_radius_mm=fh[i],flash_v_radius_mm=fv[i],minimum_round_flash_diameter_mm=2*fr[i])
        for i,z in enumerate(depths)]
    candidate = trials['profiled_small_nozzle']
    tpu_radius = body+candidate['block_to_tpu_mm']
    flash_radius = optical+candidate['flash_optical_margin_mm']
    spans,error = smooth_radius_profile(grid,tpu_radius)
    candidate['full_profile'] = dict(
        source_sha256=data['source_sha256'], depth_direction='d = -Z from the rear glass',
        columns=['depth_mm','plateau_radius_mm','camera_radius_mm','flash_radius_mm'],
        stations=np.column_stack((grid,body,tpu_radius,flash_radius)).tolist(),
        camera_bezier_spans_mm=spans, maximum_fit_error_at_source_stations_mm=error)
    return dict(status='straight_camera_aperture_blocked_tapered_candidates_not_qualified',
                working_generator_candidate='profiled_small_nozzle',
                drawing_sha256=data['source_sha256'],native_fusion_executed=False, minimum_required_web_mm=WEB,
                straight_camera_radius_upper_limit_at_zero_flash_allowance_mm=float(straight_limit),
                straight_camera_radius_witness_lower_limit_at_zero_frame_allowances_mm=float(witness.max()),
                straight_total_allowance_budget_mm=float(straight_budget),
                straight_optical_cylinder_minimum_diameter_mm=float(2*optical[-1]),
                straight_cylinder_minimum_diameter_at_allowance_point_10_mm=float(2*(optical[-1]+.10)),
                conical_diameters_at_allowance_point_10_mm=[float(2*(optical[0]+.10)),float(2*(optical[-1]+.10))],
                reference_slices=station_table,straight_candidates=fixed,
                search_grid_combinations=len(options),geometric_screen_counts=totals,camera_taper_candidates=trials,
                conditional_frame_search=screen_frame_options(survivors,traces,vertices),
                assumed_interpolation_reserve_mm=INTERPOLATION_RESERVE,
                axis_to_v4_phone_facing_wall_mm=float(axes),
                limitations=['Trace slices constrain the physical plateau, not a complete 3D surface',
                             'Retreat of the Detail D silhouette between section directions is an engineering model',
                             'Fit, light spill, print tolerances and retention have not been measured'])


def main():
    dataset = json.loads((ROOT/'FusionIPhone16Case/drawing_data.json').read_text())
    report = analyze(dataset)
    output = ROOT/'analysis/V5_1_camera_optimization.json'
    output.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    profile = report['camera_taper_candidates']['profiled_small_nozzle']['full_profile']
    (ROOT/'FusionIPhone16Case/camera_profile_v51.json').write_text(json.dumps(profile,indent=2,allow_nan=False)+'\n')
    print(output)


if __name__=='__main__':
    main()
