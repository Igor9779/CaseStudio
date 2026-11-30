"""Analytic screen for the unified aperture and full-perimeter V6.1 bevel."""
from dataclasses import dataclass
from itertools import product
import json
import math
from pathlib import Path

import numpy as np

from . import analyze_camera_frame_v6 as v6
from . import analyze_camera_v51 as v51


ROOT = Path(__file__).resolve().parents[1]
# Apple physical page 5, Keepout 2. The rounded plan profile is dimensioned at
# the glass. Work with its projection, which is weaker than the 120° envelope.
RF_X, RF_Y, RF_WIDTH, RF_LENGTH, RF_CORNER = 51.39,19.92,25.86,9.04,2.70
FLASH_MARGIN = v6.FLASH_MARGIN
LENS_CLEARANCE = .20


@dataclass(frozen=True)
class Arc:
    center: tuple
    radius: float
    start: float
    end: float

    def point(self, angle):
        return self.center[0]+self.radius*math.cos(angle),self.center[1]+self.radius*math.sin(angle)

    def tangent(self, angle):
        direction = 1 if self.end>self.start else -1
        return -direction*math.sin(angle),direction*math.cos(angle)

    def mirror_reversed(self):
        x,y = self.center
        return Arc((x,2*v51.FLASH_Y-y),self.radius,-self.end,-self.start)


@dataclass(frozen=True)
class Line:
    start: tuple
    end: tuple

    def tangent(self, _=None):
        length = math.dist(self.start,self.end)
        return tuple((b-a)/length for a,b in zip(self.start,self.end))

    def mirror_reversed(self):
        (a,b),(c,d) = self.end,self.start
        return Line((a,2*v51.FLASH_Y-b),(c,2*v51.FLASH_Y-d))


def angle(a,b):
    return math.atan2(b[1]-a[1],b[0]-a[0])


def unified_outline(camera_r, flash_r, shoulder_r, offset=0.):
    """Single G1 contour. Two external tangent fillets bridge capsule and disk.

    A positive parallel offset increases the convex arcs and decreases the
    concave radii. Tangency centres are invariant under this operation.
    """
    c,f,r = camera_r+offset,flash_r+offset,shoulder_r-offset
    if min(c,f,r)<=0:
        raise ValueError('Offset collapses a concave transition')
    ax,ay = v51.CAMERA_X,v51.CAMERA_Y1
    bx,by = v51.FLASH_X,v51.FLASH_Y
    dy = by-ay
    tx = ax+c+r
    horizontal = bx-tx
    leg_possible = abs(horizontal)<f+r
    start = -math.pi/2
    if leg_possible:
        ty = by-math.sqrt((f+r)**2-horizontal**2)
    else:
        ty = -math.inf
    if ty>=ay:
        contact = (ax+c,ty)
        to_flash = angle((tx,ty),(bx,by))
        upper = [Arc((ax,ay),c,start,0)]
        if ty>ay+1e-10:
            upper.append(Line((ax+c,ay),contact))
        first = math.pi
    else:
        dx = bx-ax
        separation = math.hypot(dx,dy)
        a,b = c+r,f+r
        along = (a*a-b*b+separation*separation)/(2*separation)
        height2 = a*a-along*along
        if height2<=0:
            raise ValueError('The chosen fillet cannot connect the two end circles')
        normal = math.sqrt(height2)
        tx = ax+(along*dx+normal*dy)/separation
        ty = ay+(along*dy-normal*dx)/separation
        cap_end = angle((ax,ay),(tx,ty))
        to_flash = angle((tx,ty),(bx,by))
        if not start<cap_end<0 or not 0<to_flash<math.pi:
            raise ValueError('The fillet does not meet the exposed camera arc')
        upper = [Arc((ax,ay),c,start,cap_end)]
        first = cap_end+math.pi
    if not 0<to_flash<first:
        raise ValueError('The exposed flash arc has an invalid orientation')
    upper.extend((Arc((tx,ty),r,first,to_flash),Arc((bx,by),f,to_flash-math.pi,0)))
    bottom_y = v51.CAMERA_Y2
    return tuple(upper+[s.mirror_reversed() for s in reversed(upper)]
                 +[Arc((ax,bottom_y),c,math.pi/2,math.pi),
                   Line((ax-c,bottom_y),(ax-c,ay)),Arc((ax,ay),c,math.pi,3*math.pi/2)])


def endpoints(segment):
    if isinstance(segment,Arc):
        return segment.point(segment.start),segment.point(segment.end)
    return segment.start,segment.end


def curvature(s):
    return math.copysign(1/s.radius,s.end-s.start) if isinstance(s,Arc) else 0.


def g1_diagnostics(contour):
    joins = []
    for current,following in zip(contour,(*contour[1:],contour[0])):
        a,b = endpoints(current)[1],endpoints(following)[0]
        tangent1 = current.tangent(current.end)
        tangent2 = following.tangent(following.start)
        joins.append((math.dist(a,b),math.dist(tangent1,tangent2),abs(curvature(current)-curvature(following))))
    return dict(max_join_gap_mm=max(a for a,b,c in joins),
                max_unit_tangent_difference=max(b for a,b,c in joins),
                max_curvature_jump_per_mm=max(c for a,b,c in joins))


def polygon(contour):
    result = []
    for s in contour:
        if isinstance(s,Arc):
            angles = np.linspace(s.start,s.end,max(2,math.ceil(abs(s.end-s.start)/.025)+1))
            result.extend(s.point(a) for a in angles[:-1])
        else:
            result.append(s.start)
    return np.asarray(result)


def g2_shoulders(contour, trim=.30):
    """Replace each concave-bridge join with a local quintic Hermite curve."""
    def cut(s, after, before):
        if isinstance(s,Arc):
            direction = math.copysign(1,s.end-s.start)
            a,b = s.start+direction*after/s.radius,s.end-direction*before/s.radius
            if (b-a)*direction<=0:
                raise ValueError('Transition interval consumes a supporting arc')
            return Arc(s.center,s.radius,a,b)
        t = s.tangent()
        if after+before>=math.dist(s.start,s.end):
            raise ValueError('Transition interval consumes a supporting line')
        return Line(tuple(a+after*b for a,b in zip(s.start,t)),tuple(a-before*b for a,b in zip(s.end,t)))

    joins = [min(curvature(a),curvature(b))<0 for a,b in zip(contour,(*contour[1:],contour[0]))]
    segments = [cut(s,trim*joins[i-1],trim*joins[i]) for i,s in enumerate(contour)]
    result,tangents,controls,minimum_concave = [],[],[],float('inf')
    tangent_length = 2*trim
    t = np.linspace(0,1,81)[:,None]
    u = 1-t
    for i,a in enumerate(segments):
        if isinstance(a,Arc):
            angles = np.linspace(a.start,a.end,max(2,math.ceil(abs(a.end-a.start)/.025)+1))[:-1]
            result.extend(a.point(value) for value in angles)
            tangents.extend(a.tangent(value) for value in angles)
        else:
            result.append(a.start)
            tangents.append(a.tangent())
        if not joins[i]:
            continue
        b = segments[(i+1)%len(segments)]
        start,end = np.asarray(endpoints(a)[1]),np.asarray(endpoints(b)[0])
        p,q = np.asarray(a.tangent(a.end)),np.asarray(b.tangent(b.start))
        n,m = np.array([-p[1],p[0]]),np.array([-q[1],q[0]])
        second_start = tangent_length**2*curvature(a)*n
        second_end = tangent_length**2*curvature(b)*m
        one,four = start+tangent_length*p/5,end-tangent_length*q/5
        poles = np.array((start,one,2*one-start+second_start/20,
                          2*four-end+second_end/20,four,end))
        def evaluate(poles):
            count = len(poles)-1
            return np.hstack([math.comb(count,k)*u**(count-k)*t**k for k in range(count+1)])@poles
        result.extend(evaluate(poles)[:-1])
        controls.append(poles.tolist())
        d1,d2 = evaluate(5*np.diff(poles,axis=0)),evaluate(20*np.diff(poles,n=2,axis=0))
        length = np.linalg.norm(d1,axis=1)
        tangents.extend((d1/length[:,None])[:-1])
        k = (d1[:,0]*d2[:,1]-d1[:,1]*d2[:,0])/length**3
        if k.min()<0:
            minimum_concave = min(minimum_concave,-1/float(k.min()))
    normal = np.array(tangents)[:,::-1]*[1,-1]
    return np.array(result),normal,controls,minimum_concave


def distance_to_axis(points,low,high):
    """Exact distance from a disjoint segment to the sampled perimeter."""
    span = np.roll(points,-1,axis=0)-points
    lo,hi = np.asarray(low),np.asarray(high)
    margins = []
    for q in (lo,hi):
        axis = q-points
        t = np.clip((axis*span).sum(axis=1)/(span*span).sum(axis=1),0,1)
        margins.append(np.linalg.norm(axis-t[:,None]*span,axis=1).min())
    if np.any(lo!=hi):
        segment = hi-lo
        t = np.clip(((points-lo)*segment).sum(axis=1)/(segment*segment).sum(),0,1)
        margins.append(np.linalg.norm(points-lo-t[:,None]*segment,axis=1).min())
    return float(min(margins))


def simple_polygon(points):
    """Reject proper crossings and non-neighbour contacts in the sampled outline."""
    ends = np.roll(points,-1,axis=0)
    lows,highs = np.minimum(points,ends),np.maximum(points,ends)
    def cross(p,q,r):
        delta,relative = q-p,r-p
        return delta[...,0]*relative[...,1]-delta[...,1]*relative[...,0]
    for i,(a,b) in enumerate(zip(points,ends)):
        candidates = slice(i+2,len(points)-(i==0))
        possible = np.all(np.maximum(lows[i],lows[candidates])<=np.minimum(highs[i],highs[candidates])+1e-10,axis=1)
        c,d = points[candidates][possible],ends[candidates][possible]
        if np.any((cross(a,b,c)*cross(a,b,d)<=0)&(cross(c,d,a)*cross(c,d,b)<=0)):
            return False
    return True


def envelope(points):
    lo,hi = points.min(axis=0),points.max(axis=0)
    return dict(x_mm=[float(lo[0]),float(hi[0])],y_mm=[float(lo[1]),float(hi[1])],
                width_mm=float(hi[0]-lo[0]),length_mm=float(hi[1]-lo[1]))


def contains_point(points,x,y):
    a,b = points,np.roll(points,-1,axis=0)
    active = (a[:,1]>y)!=(b[:,1]>y)
    a,b = a[active],b[active]
    crossings = a[:,0]+(y-a[:,1])*(b[:,0]-a[:,0])/(b[:,1]-a[:,1])
    return bool(np.count_nonzero(crossings>x)%2)


def rf_left(y):
    flat_half = RF_LENGTH/2-RF_CORNER
    corner_y = max(0,abs(y-RF_Y)-flat_half)
    if corner_y>=RF_CORNER:
        raise ValueError('Witness line does not cross the RF plan footprint')
    return RF_X-RF_WIDTH/2+RF_CORNER-math.sqrt(RF_CORNER**2-corner_y**2)


def assess(profile,drawing):
    if profile['source_sha256']!=drawing['source_sha256']:
        raise ValueError('V5.1 meridian and phone drawing must have the same provenance')
    frame = v6.Frame(frameProtectionClearance=LENS_CLEARANCE)
    outside,inside = float(profile['stations'][-1][0]),float(profile['stations'][0][0])
    leather = outside+frame.leatherThickness+frame.outerAdhesiveThickness
    crest = v6.LENS_DEPTH+LENS_CLEARANCE
    h = crest-leather
    left = rf_left(v51.FLASH_Y)
    room = left-v51.FLASH_X
    throat = v6.flash_at(leather+frame.frameAxialFitAllowance,FLASH_MARGIN)['round_envelope_radius_mm']
    crest_flash = v6.flash_at(crest,FLASH_MARGIN)

    # Use all 316 radii and all 28 cubics of V5.1 to infer the conservative
    # lower stock. The V5.1 wall and temporary fit allowance total 0.40 mm.
    _,_,plateau = v6.sample_tpu_meridian(profile)
    camera = float(plateau.max())+.10
    blocked,lower_projection_candidates = 0,[]
    for extra,transition,wall,fit,capture in product((0.,.10,.20),(1.20,1.80,2.40,3.20,4.00,6.00,9.00),
                                                     (.60,.70,.80),(.05,.10,.15),(.20,.25,.30)):
        try:
            unified_outline(camera,throat+extra,transition,wall+fit)
            rim = polygon(unified_outline(camera,throat+extra,transition,wall+fit+capture))
        except ValueError:
            blocked += 1
            continue
        if rim[:,0].max()<left:
            lower_projection_candidates.append((float(-transition),wall,fit,capture,extra))
    # A compact, printable lower-section study prefers the smallest width
    # and then the largest fillet that still preserves the distinct lobes.
    # Keep the distinct lobes and reserve 0.10 mm for local smoothing of the
    # analytic joins. Near-zero clearance is sufficient for a G1 witness only.
    possible = [t for t in lower_projection_candidates if abs(t[0])<=3.20 and t[-1]>=.10]
    if not possible:
        raise RuntimeError('No lower contour remains inside the glass-plane screen')
    negative_turn,wall,fit,capture,extra = min(possible,key=lambda r:(sum(r[1:]),r[0]))
    turn = -negative_turn
    flash = throat+extra
    required = crest_flash['round_envelope_radius_mm']-flash
    min_angle = math.degrees(math.atan2(required,h))
    groove_offset = wall+fit
    stock = unified_outline(camera,flash,turn,groove_offset)
    flange = unified_outline(camera,flash,turn,groove_offset+capture)
    free = unified_outline(camera,flash,turn)
    stock_points,flange_points = polygon(stock),polygon(flange)
    smooth,normal,poles,curvature_radius = g2_shoulders(free)
    g2_seat = smooth+groove_offset*normal
    g2_flange = smooth+(groove_offset+capture)*normal
    aperture_flash_radius = distance_to_axis(smooth,(v51.FLASH_X,v51.FLASH_Y),(v51.FLASH_X,v51.FLASH_Y))
    aperture_camera_radius = distance_to_axis(smooth,(v51.CAMERA_X,v51.CAMERA_Y1),(v51.CAMERA_X,v51.CAMERA_Y2))
    aperture_mic_gap = distance_to_axis(smooth,(v51.MIC_X,v51.MIC_Y),(v51.MIC_X,v51.MIC_Y))-v51.MIC_R
    bridge_witnesses = np.linspace(v51.CAMERA_X,v51.FLASH_X,101)
    bridge_clear = all(contains_point(smooth,x,v51.FLASH_Y) for x in bridge_witnesses)
    base = v6.assess(profile,drawing,frame)
    liner = base['stack_B']
    traces,detail = v51.load_traces(drawing)
    _,at_lip = v51.body_radii(v51.sample(traces,np.array([liner['glass_gap_worst_mm']])),detail)
    inner_flange_r = max(camera+groove_offset+capture,float(at_lip[0])+.10+wall)
    ring_pts = flange_points
    ring_gap = float(np.hypot(ring_pts[:,0]-v51.RING_X,ring_pts[:,1]-v51.RING_Y).min()-v51.RING_R)
    rfh = crest_flash['horizontal_radius_mm']
    raw_right = v51.FLASH_X+rfh

    depths = np.unique(np.r_[np.linspace(leather,crest,257),2.05,2.15])
    flash_by_depth = v51.flash_radii(depths)[2]+FLASH_MARGIN
    table = []
    for a in (45.,60.,70.,75.,min_angle,78.5):
        w = h*math.tan(math.radians(a))
        radius = flash+(depths-leather)*math.tan(math.radians(a))
        table.append(dict(angle_from_vertical_deg=a,height_mm=h,width_mm=w,
                          minimum_radial_flash_margin_mm=float(np.min(radius-flash_by_depth)),
                          remaining_concave_radius_mm=turn-w,
                        radial_wall_under_unflared_outer_contour_mm=wall-w,
                          normal_wall_at_horizontal_060_mm=.60*math.cos(math.radians(a)),
                          horizontal_wall_for_normal_060_mm=.60/math.cos(math.radians(a))))
    upper = crest_flash['round_envelope_radius_mm']
    lower_study = dict(free_outline=envelope(polygon(free)),unified_tpu_outline=envelope(stock_points),
                       outer_flange_outline=envelope(flange_points),flash_lobe_radius_mm_without_wall=flash,
                       camera_cap_radius_mm_without_wall=camera,
                       radial_wall_mm=wall,fit_per_side_mm=fit,capture_per_side_mm=capture,
                       groove_depth_mm=fit+capture,groove_width_mm=liner['groove_width_mm'],
                       inner_flange_axial_thickness_mm=frame.frameInnerFlangeThickness,
                       outer_flange_axial_thickness_mm=frame.frameOuterFlangeThickness,
                       inner_flange_camera_side_outer_r_mm=inner_flange_r,
                       concave_free_r_mm=turn,concave_tpu_r_mm=turn-groove_offset,
                       concave_flange_r_mm=turn-groove_offset-capture,
                       tpu_g1=g1_diagnostics(stock),simple_sampled_offsets=all(
                           simple_polygon(polygon(shape)) for shape in (stock,flange,free)),
                       planar_flange_to_magsafe_mm=ring_gap,
                       conservative_camera_side_flange_to_wall_mm=v51.sidewall_axis_margin(drawing)-inner_flange_r,
                       glass_gap_worst_mm=liner['glass_gap_worst_mm'],
                       magsafe_glass_gap_before_insert_glue_mm=base['finish']['magsafe_to_glass_with_lining_mm'])
    return dict(status='blocked_at_uniform_protection_height',native_fusion_executed=False,
                source_sha256=profile['source_sha256'],
                expected_components_if_unblocked=['TPU_Case','Camera_Frame'],
                v51_source_stations=len(profile['stations']),v51_source_cubics=len(profile['camera_bezier_spans_mm']),
                lower_throat_study=lower_study,
                g2_shoulders_study=dict(transition_spans=poles,trim_each_end_mm=.30,
                                        pure_bridge_min_radius_mm=turn,
                                        smoothed_min_concave_radius_mm=curvature_radius,
                                        offset_before_local_cusp_mm=min(curvature_radius,turn),
                                        residual_concave_radius_at_flange_mm=min(curvature_radius,turn)-groove_offset-capture,
                                        simple_sampled_offsets=all(simple_polygon(p) for p in (smooth,g2_seat,g2_flange)),
                                        clear_bridge_witnesses=len(bridge_witnesses) if bridge_clear else 0,
                                        shape_at_tpu_envelope=envelope(g2_seat),
                                        minimum_flash_margin_mm=aperture_flash_radius-throat,
                                        minimum_plateau_margin_in_tpu_depth_mm=aperture_camera_radius-float(plateau.max()),
                                        minimum_mic_margin_mm=aperture_mic_gap,
                                        note='Exact G2 at the four bridge joins; remaining capsule line/arc seams are G1.'),
                lower_search=dict(trial_count=3*7*3*3*3,invalid_fillet_count=blocked,
                                  passed_glass_projection_only=len(lower_projection_candidates)),
                crest=dict(depth_mm=crest,above_lens_mm=LENS_CLEARANCE,above_original_tpu_mm=crest-outside,
                           above_leather_mm=h,overall_axial_height_mm=crest-liner['glass_gap_worst_mm'],
                           flash_required_radius_mm=upper,
                           minimum_flash_lobe_diameter_mm=2*upper,
                           minimum_flash_crown_right_x_mm=v51.FLASH_X+upper,
                           camera_optical_meridional_radii_mm=v6.camera_optical_bounds(crest),
                           launch_depth_mm=leather,minimum_width_mm=required,
                           minimum_angle_deg=min_angle),
                bevel_angles=table,
                initial_bevel=dict(frameInnerBevelAngle=45.,frameInnerBevelHeight=h,frameInnerBevelWidth=h,
                                   angle_unit='deg from the vertical Z axis',
                                   height_and_width_unit='mm'),
                rf_witness=dict(y_mm=v51.FLASH_Y,rounded_glass_projection_left_x_mm=left,
                                historical_conservative_left_x_mm=RF_X-RF_WIDTH/2,
                                lowest_proven_flash_ray_right_x_mm=raw_right,
                                horizontal_ray_footprint_overlap_mm=raw_right-left,
                                round_envelope_overlap_mm=v51.FLASH_X+upper-left,
                                maximum_height_even_without_wall_mm=v6.maximum_flash_depth(room-FLASH_MARGIN),
                                optimistic_height_with_mm_060_radial_wall_mm=
                                v6.maximum_flash_depth(room-FLASH_MARGIN-.60),
                                mm_060_radial_wall_height_relative_to_lens_mm=
                                v6.maximum_flash_depth(room-FLASH_MARGIN-.60)-v6.LENS_DEPTH),
                thickness_trial=dict(phone_thickness_mm=8.,former_separate_ligament_applicable=False,
                                     nominal_tpu_flash_outer_clearance_mm=flash-
                                     v6.flash_at(outside+.19,FLASH_MARGIN)['round_envelope_radius_mm'],
                                     crest_round_flash_radius_mm=v6.flash_at(crest+.19,FLASH_MARGIN)['round_envelope_radius_mm'],
                                     crest_rf_overlap_mm=v51.FLASH_X+
                                     v6.flash_at(crest+.19,FLASH_MARGIN)['round_envelope_radius_mm']-left),
                assumptions=['RF: preserve the Apple p5 Keepout 2 uniform dielectric geometry already checked in V5.1',
                             'Maximum uniform height is optimistic: excludes the sloped volume outside the glass footprint',
                             'Lower shapes are witnesses only; they are not native CAD or cleared printable parts',
                             'The optical contradiction uses the horizontal N–N ray, independent of a round-envelope assumption'])


def main():
    source = ROOT/'FusionIPhone16Case'
    data = json.loads((source/'drawing_data.json').read_text())
    profile = json.loads((source/'camera_profile_v51.json').read_text())
    report = assess(profile,data)
    target = ROOT/'analysis/V6_1_unified_camera_geometry.json'
    target.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(target)


if __name__=='__main__':
    main()
