"""Geometry study for the nominal V6 finish and a separate camera insert."""
import argparse
from dataclasses import asdict, dataclass, replace
import json
import math
from pathlib import Path

import numpy as np

from . import analyze_camera_v51 as v51


ROOT = Path(__file__).resolve().parents[1]
LENS_RADIUS = 8.0
LENS_DEPTH = 3.48
PLATEAU_DEPTH = 1.85
FLASH_MARGIN = .05  # Retain the working V5.1 optical allowance.
FLASH_LIMIT_DEPTH = 3.90  # Apple p4: 4.00 mm from the flash cone base.


@dataclass(frozen=True)
class Frame:
    """Dimensions in mm. The two groove depth targets are coupled to the overlap."""
    leatherThickness: float = .50
    liningThickness: float = .25
    outerAdhesiveThickness: float = .05
    innerAdhesiveThickness: float = .05
    frameAxialFitAllowance: float = .10
    frameRadialWallThickness: float = .35
    frameOuterFlangeThickness: float = .20
    frameInnerFlangeThickness: float = .18
    frameOuterRetentionOverlap: float = .25
    frameInnerRetentionOverlap: float = .25
    frameGrooveDepth: float = .25
    frameRadialFitAllowance: float = .05
    frameProtectionClearance: float = .50
    frameEdgeRadius: float = .05
    glassClearanceReserve: float = .10
    magSafeAdhesiveThickness: float = .00

    def __post_init__(self):
        if any(not math.isfinite(x) or x<0 for x in asdict(self).values()):
            raise ValueError('All dimensions must be finite and nonnegative')
        if min(self.frameRadialWallThickness,self.frameOuterFlangeThickness,self.frameInnerFlangeThickness,
               self.frameRadialFitAllowance,self.frameAxialFitAllowance,self.frameProtectionClearance)<=0:
            raise ValueError('Wall, flanges, clearances and allowances must be positive')
        if min(self.frameGrooveDepth,self.frameOuterRetentionOverlap,
               self.frameInnerRetentionOverlap)<=self.frameRadialFitAllowance:
            raise ValueError('Both flanges must extend beyond the TPU opening')
        if self.frameEdgeRadius>=min(self.frameInnerFlangeThickness,self.frameOuterFlangeThickness)/2:
            raise ValueError('The edge radius consumes the available flange thickness')


def sections(radius):
    return dict(radius_mm=radius,width_mm=2*radius,length_mm=v51.CAMERA_SPAN+2*radius)


def flash_at(depth, margin=0.):
    h,v,r = v51.flash_radii(depth)
    return dict(horizontal_radius_mm=float(h),vertical_radius_mm=float(v),
                round_envelope_radius_mm=float(r)+margin)


def maximum_flash_depth(radius):
    """Invert both piecewise optical radii for a centred round clearance."""
    if radius<v51.FLASH_DEVICE_R:
        raise ValueError('No depth can clear the physical flash diameter')
    slope_outer = math.tan(math.radians(157/2))
    bounds = []
    for transition,angle in ((1.85,96),(2.05,112)):
        slope = math.tan(math.radians(angle/2))
        rise = radius-2.75
        first = min(rise/slope,transition)
        distance = first+max(0,rise-first*slope)/slope_outer
        bounds.append(distance-(v51.PHONE_THICKNESS-7.71))
    return min(bounds)


def camera_optical_bounds(depth):
    # Apple L–L gives the virtual origin from the front cover glass and
    # meridional full angle for each camera. Revolve those envelopes for screening.
    return [max(0,depth-(base-v51.PHONE_THICKNESS))*math.tan(math.radians(angle/2))
            for base,angle in ((8.33,123),(6.90,84))]


def sample_tpu_meridian(profile):
    """Evaluate the installed V5.1 cubic meridian and all its 316 study stations."""
    source = np.array(profile['stations'])
    knots = profile['camera_bezier_spans_mm']
    depths = np.unique(np.r_[source[:,0],np.linspace(source[0,0],source[-1,0],1001)])
    ends = [k[1] for k in knots]
    index = np.clip(np.searchsorted(ends,depths),0,len(knots)-1)
    lo,hi = np.array([(a,b) for a,b,_ in knots]).T
    radius = np.array([row for _,_,row in knots])
    t = (depths-lo[index])/(hi[index]-lo[index])
    u = 1-t
    r = (radius[index]*np.column_stack((u**3,3*u*u*t,3*u*t*t,t**3))).sum(axis=1)
    return depths,r,np.interp(depths,source[:,0],source[:,1])


def candidate_crest_points(radius, goal):
    """Check six possible coplanar contacts, before designing a relief around them."""
    x,top,bottom = v51.CAMERA_X,v51.CAMERA_Y1,v51.CAMERA_Y2
    dx = LENS_RADIUS+.30
    if radius<=dx:
        return None
    dy = math.sqrt(radius*radius-dx*dx)
    points = [(x,top-radius),(x+dx,top-dy),(x+dx,bottom+dy),
              (x,bottom+radius),(x-dx,bottom+dy),(x-dx,top-dy)]
    flash_r = flash_at(goal,FLASH_MARGIN)['round_envelope_radius_mm']
    light = min(math.hypot(a-v51.FLASH_X,b-v51.FLASH_Y)-flash_r for a,b in points)
    support = min(((b[0]-a[0])*(y-a[1])-(b[1]-a[1])*(x-a[0]))/math.dist(a,b)-LENS_RADIUS
                  for a,b in zip(points,points[1:]+points[:1]) for y in (top,bottom))
    return dict(points_mm=points,minimum_flash_clearance_at_points_mm=light,
                lens_projection_margin_inside_contact_polygon_mm=support,
                note='Crest contact points only. Full connecting ramp, stiffness and finish need a new design.')


def assess(profile, drawing, p=Frame()):
    if drawing['source_sha256']!=profile['source_sha256']:
        raise ValueError('Frame study and V5.1 profile need the same Apple drawing')
    tpu_depth,tpu_radius,plateau = sample_tpu_meridian(profile)
    inner,outer = float(tpu_depth[0]),float(tpu_depth[-1])
    tpu_thickness = outer-inner
    stack_out = p.leatherThickness+p.outerAdhesiveThickness
    stack_in = p.liningThickness+p.innerAdhesiveThickness
    leather_face = outer+stack_out
    goal = LENS_DEPTH+p.frameProtectionClearance
    outer_grip = max(p.frameGrooveDepth,p.frameOuterRetentionOverlap)
    inner_grip = max(p.frameGrooveDepth,p.frameInnerRetentionOverlap)
    outer_capture = outer_grip-p.frameRadialFitAllowance
    inner_capture = inner_grip-p.frameRadialFitAllowance
    outside_r = float(tpu_radius[-1])+outer_capture
    seat = tpu_radius-p.frameRadialFitAllowance
    bore = seat-p.frameRadialWallThickness
    minimum_cam_r = LENS_RADIUS+.10
    camera_gap = min(float(np.min(bore-plateau)),float(np.min(bore))-LENS_RADIUS)
    microphone_radius = abs(v51.MIC_X-v51.CAMERA_X)+v51.MIC_R

    def bottom_case(lining):
        contact_depth = inner-lining
        unavoidable_tip_depth = contact_depth-p.frameInnerFlangeThickness
        worst_tip = unavoidable_tip_depth-p.frameAxialFitAllowance
        return dict(groove_width_mm=tpu_thickness+stack_out+lining+p.frameAxialFitAllowance,
                    retained_stack_mm=tpu_thickness+stack_out+lining,contact_depth_mm=contact_depth,
                    glass_gap_before_axial_play_mm=unavoidable_tip_depth,glass_gap_worst_mm=worst_tip,
                    reserve_surplus_mm=worst_tip-p.glassClearanceReserve)

    a,b = bottom_case(stack_in),bottom_case(0.)
    inner_flange = None
    if b['glass_gap_worst_mm']>0:
        traces,vertices = v51.load_traces(drawing)
        depth = np.linspace(b['glass_gap_worst_mm'],inner,151)
        _,plateau_at_flange = v51.body_radii(v51.sample(traces,depth),vertices)
        inner_opening_at_rim = np.maximum(plateau_at_flange+.10,minimum_cam_r)
        rim_radius = float(max(seat[0]+inner_grip,np.max(inner_opening_at_rim+p.frameRadialWallThickness)))
        inner_flange = dict(
            **sections(rim_radius),min_free_opening=sections(float(inner_opening_at_rim.min())),
            max_free_opening=sections(float(inner_opening_at_rim.max())),
            required_lining_relief_nominal=sections(rim_radius+.10),
            additional_capture_from_flare_mm=rim_radius-float(tpu_radius[0])-inner_capture,
            radial_deflection_for_insertion_from_skin_mm=rim_radius-float(tpu_radius[-1]),
            radial_deflection_for_insertion_from_phone_side_mm=outside_r-float(tpu_radius[-1]),
            remaining_space_to_sidewall_mm=v51.sidewall_axis_margin(drawing)-rim_radius,
            to_magsafe_xy_mm=v51.cap_margin_to_magsafe(rim_radius),
            mic_clearance_mm=float(inner_opening_at_rim.min())-microphone_radius)

    # This witness is independent of the off-axis shape. At N–N a positive
    # flange overhang has to occupy the same meridian as the outer finished edge.
    # Evaluate at the earliest possible contact with flat, uncompressed leather
    # and with zero outward float. Any add-on thickness makes the margin worse.
    leather_r = flash_at(leather_face)
    r_h = leather_r['horizontal_radius_mm']
    dx_case = v51.AXIS_DISTANCE-float(tpu_radius[-1])
    dx_flange = v51.AXIS_DISTANCE-outside_r
    optical = flash_at(leather_face,FLASH_MARGIN)['round_envelope_radius_mm']
    removal_upper_bound = maximum_flash_depth(dx_flange-FLASH_MARGIN)-outer
    constant_band_upper_bound = removal_upper_bound-p.frameOuterFlangeThickness-p.frameAxialFitAllowance
    # H and V section rays are given by Apple. The circular cover through
    # intermediate azimuths is the same conservative rule used in V5.1.
    collision_half_span = math.sqrt(max(0.,optical**2-dx_flange**2))
    highest_documented = min(goal,FLASH_LIMIT_DEPTH)
    min_crest_r = max(max(camera_optical_bounds(goal))+.10,minimum_cam_r)+p.frameRadialWallThickness
    sweep = [outer,leather_face,highest_documented,goal]
    mag_projection = .70-.65
    gap_with_lining = inner-stack_in
    mag_gap = gap_with_lining-mag_projection-p.magSafeAdhesiveThickness
    blockers = []
    if b['reserve_surplus_mm'] < -1e-9:
        blockers.append('Inner flange in relieved variant reaches the required glass reserve')
    if mag_gap<0:
        blockers.append('Lining and installed MagSafe stack reach the rear glass')
    if camera_gap<=0:
        blockers.append('Seat intrudes into the camera envelope')
    if dx_flange-optical<=0:
        blockers.append('Leather contact face and outer flange intercept the flash envelope on N–N')
    if v51.AXIS_DISTANCE-min_crest_r-flash_at(highest_documented)['horizontal_radius_mm']<=0:
        blockers.append('A continuous crest at the protection height intercepts the N–N rays')
    return dict(
        status='blocked_nominal_finish' if blockers else 'axial_meridians_screened_only',
        native_fusion_executed=False,source_sha256=profile['source_sha256'],parameters_mm=asdict(p),
        required_components=['TPU_Case','Camera_Frame'],mandatory_geometry_blockers=blockers,
        seat=dict(source_station_count=len(profile['stations']),cubic_span_count=len(profile['camera_bezier_spans_mm']),
                  outer_inside=sections(float(seat[0])),outer_outside=sections(float(seat[-1])),
                  free_inside=sections(float(bore[0])),free_outside=sections(float(bore[-1])),
                  minimum_radial_wall_mm=p.frameRadialWallThickness,minimum_camera_clearance_mm=camera_gap,
                  minimum_mic_clearance_mm=float(np.min(bore))-microphone_radius,
                  outer_groove_depth_mm=outer_grip,inner_groove_depth_mm=inner_grip,
                  outer_capture_mm=outer_capture,inner_capture_at_contact_mm=inner_capture),
        finish=dict(tpu_mm=tpu_thickness,outer_stack_mm=stack_out,inner_stack_mm=stack_in,
                    stack_all_layers_mm=tpu_thickness+stack_in+stack_out,leather_face_depth_mm=leather_face,
                    case_to_glass_with_lining_mm=gap_with_lining,
                    insert_projection_mm=mag_projection,
                    magsafe_to_glass_with_lining_mm=mag_gap,
                    magsafe_to_glass_with_relief_mm=inner-mag_projection-p.magSafeAdhesiveThickness),
        stack_A=a,stack_B=b,inner_flange_B=inner_flange,
        outer_flange=dict(**sections(outside_r),contact_face_depth_mm=leather_face,
                          required_nominal_thickness_mm=p.frameOuterFlangeThickness,flash_allowance_mm=FLASH_MARGIN,
                          bare_tpu_edge_to_horizontal_rays_mm=dx_case-r_h,
                          bare_tpu_edge_to_reserved_cone_mm=dx_case-optical,
                          flange_to_horizontal_rays_mm=dx_flange-r_h,
                          flange_to_reserved_cone_mm=dx_flange-optical,
                          maximum_outer_stack_at_contact_mm=removal_upper_bound,
                          outer_stack_to_remove_at_contact_mm=max(0.,stack_out-removal_upper_bound),
                          maximum_outer_stack_constant_flange_mm=constant_band_upper_bound,
                          outer_stack_to_remove_constant_flange_mm=max(0.,stack_out-constant_band_upper_bound),
                          minimum_flash_side_conflicting_span_mm=2*collision_half_span,
                          minimum_finished_flash_diameter_mm=2*optical,
                          leather_opening_radial_relief_vs_tpu_mm=optical-
                              (flash_at(outer)['round_envelope_radius_mm']+FLASH_MARGIN)),
        crest=dict(target_depth_mm=goal,height_over_glass_mm=goal,height_over_tpu_mm=goal-outer,
                   height_over_lens_mm=goal-LENS_DEPTH,height_over_leather_mm=goal-leather_face,
                   overall_axial_height_variant_B_mm=goal-b['glass_gap_worst_mm'],
                   camera_l_l_model_radii_mm=camera_optical_bounds(goal),
                   proposed_constant_envelope_to_flash_mm=v51.AXIS_DISTANCE-outside_r-flash_at(goal,FLASH_MARGIN)['round_envelope_radius_mm'],
                   minimal_closed_wall_to_documented_horizontal_rays_mm=v51.AXIS_DISTANCE-min_crest_r-
                       flash_at(highest_documented)['horizontal_radius_mm'],
                   minimum_closed_crest_radius_mm=min_crest_r,
                   partial_crest_test=candidate_crest_points(outside_r-p.frameRadialWallThickness/2,goal)),
        flash_stations=[dict(depth_mm=t,**flash_at(t)) for t in sweep],
        fdm=dict(default_line_width_for_nozzle_040_mm=.45,default_line_width_for_nozzle_020_mm=.225,
                 experimental_layer_height_mm=[.06,.09],
                 wall_perimeters_at_default_width_040=p.frameRadialWallThickness/.45,
                 wall_perimeters_at_default_width_020=p.frameRadialWallThickness/.225,
                 min_tpu_ligament_mm=.6968994633785818,
                 note='Layer counting and line widths screen a future PETG coupon. Neither proves printability or insertion safety.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--set',action='append',default=[],metavar='PARAMETER=MM',
                        help='Override an audit parameter and print the resulting study to stdout')
    args = parser.parse_args()
    try:
        changes = {}
        for option in args.set:
            key,value = option.split('=',1)
            changes[key] = float(value)
        parameters = replace(Frame(),**changes)
    except (ValueError,TypeError) as error:
        parser.error(str(error))
    path = ROOT/'FusionIPhone16Case'
    profile = json.loads((path/'camera_profile_v51.json').read_text())
    drawing = json.loads((path/'drawing_data.json').read_text())
    report = json.dumps(assess(profile,drawing,parameters),indent=2,allow_nan=False)+'\n'
    if changes:
        print(report,end='')
    else:
        target = ROOT/'analysis/V6_camera_frame_geometry.json'
        target.write_text(report)
        print(target)


if __name__=='__main__':
    main()
