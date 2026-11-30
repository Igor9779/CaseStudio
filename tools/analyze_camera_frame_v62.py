"""V6.2: compare the variable guard, finished layers and Apple Keepout 2."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pymupdf

from . import analyze_camera_frame_v6 as v6
from . import analyze_camera_frame_v61 as v61
from . import analyze_camera_v51 as v51
from .iphone16_drawing import drawing_pdf


ROOT = Path(__file__).resolve().parents[1]
FLASH_MARGIN = v6.FLASH_MARGIN
RF_HALF_ANGLE = 60.
RF_TAPER = math.tan(math.radians(RF_HALF_ANGLE))
BEVEL_WIDTH = .20
WALL = .60


def verify_keepout_section(drawing):
    """Verify the drawn 120° section, including the depths of the witnesses."""
    source = drawing_pdf(drawing['source'])
    if hashlib.sha256(source.read_bytes()).hexdigest()!=drawing['source_sha256']:
        raise ValueError('Keepout section indices must be verified for this drawing revision')
    with pymupdf.open(source) as pdf:
        page = pdf[4]
        lines = page.get_drawings()[223]['items']
        tag,a,b = lines[686]
        if tag!='l' or not page.search_for('KEEPOUT 2'):
            raise ValueError('Missing Keepout 2 section')
    slope = abs((a.x-b.x)/(a.y-b.y))
    # The flash/guard depths are inside the slope segment actually shown.
    # X at the glass is dimensioned from the rear-view body datum; the
    # section's left/right rays are scaled to the 25.86 mm throat.
    _,_,right_glass = lines[688]
    scale_x = abs(right_glass.x-b.x)/v61.RF_WIDTH
    depth = abs(a.y-b.y)/scale_x
    if abs(slope-RF_TAPER)>.002 or depth<4.:
        raise ValueError('Keepout 2 witness does not match the drawn section')
    return dict(drawn_slope_dx_dz=slope,shown_depth_mm=depth,half_angle_from_vertical_deg=RF_HALF_ANGLE)


def rounded_rf_distance(points):
    """Signed distance to the footprint on the glass.

    Its outward parallel offset gives a section-consistent screening solid,
    while the central XZ section is read directly from the 120° dimensions.
    """
    center = np.array([v61.RF_X,v61.RF_Y])
    core = np.array([v61.RF_WIDTH,v61.RF_LENGTH])/2-v61.RF_CORNER
    q = abs(points-center)-core
    return np.linalg.norm(np.maximum(q,0),axis=-1)+np.minimum(np.max(q,axis=-1),0)-v61.RF_CORNER


def flash_x_on_keepout_axis(radius):
    dy = v51.FLASH_Y-v61.RF_Y
    if radius<=abs(dy):
        raise ValueError('No flash section at the Keepout centre ordinate')
    return v51.FLASH_X+math.sqrt(radius**2-dy**2)


def keepout_section(depth,margin=FLASH_MARGIN):
    x_rf = v61.RF_X-v61.RF_WIDTH/2-depth*RF_TAPER
    radius = v6.flash_at(depth,margin)['round_envelope_radius_mm']
    x_light = flash_x_on_keepout_axis(radius)
    return dict(depth_mm=depth,y_mm=v61.RF_Y,rf_left_x_mm=x_rf,
                optical_right_x_mm=x_light,optical_to_rf_gap_mm=x_rf-x_light)


def limit_depth_for_wall(wall):
    # The available interval shrinks strictly with depth on this branch.
    low,high = .4,3.68
    for _ in range(52):
        mid = (low+high)/2
        if keepout_section(mid)['optical_to_rf_gap_mm']>=wall:
            low = mid
        else:
            high = mid
    return low


def first_flash_intersection_of_rf_ray(origin_x,slope,skin):
    """First depth where the named Keepout ray must lie in the clear flash void."""
    low,high = .4,skin
    if origin_x-high*slope>keepout_section(high)['optical_right_x_mm']:
        raise ValueError('RF ray does not enter the flash cone in the proposed stack')
    for _ in range(52):
        mid = (low+high)/2
        if origin_x-mid*slope>keepout_section(mid)['optical_right_x_mm']:
            low = mid
        else:
            high = mid
    return high


def support_polygon(points):
    """Convex hull of all coplanar usable crest witnesses."""
    def cross(a,b,c):
        return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    coords = sorted({tuple(p) for p in points})
    def chain(items):
        result = []
        for p in items:
            while len(result)>=2 and cross(result[-2],result[-1],p)<=0:
                result.pop()
            result.append(p)
        return result
    return np.array(chain(coords)[:-1]+chain(reversed(coords))[:-1])


def smoothstep(x):
    t = np.clip(x,0,1)
    return t**3*(10+t*(-15+6*t))


def height_trial(free,normals,flange_offset,skin,low,high):
    """Non-deployable roof schedule. Derive low and high extents from optics/RF."""
    start = int(np.argmax(free[:,0]))
    free,normals = np.roll(free,-start,axis=0),np.roll(normals,-start,axis=0)
    lengths = np.linalg.norm(np.roll(free,-1,axis=0)-free,axis=1)
    s = np.r_[0.,np.cumsum(lengths[:-1])]
    shorter = np.minimum(s,lengths.sum()-s)
    beveled = free+BEVEL_WIDTH*normals
    outer = free+flange_offset*normals
    flash_axis = np.array([v51.FLASH_X,v51.FLASH_Y])
    flash_r = np.linalg.norm(beveled-flash_axis,axis=1)
    rf_distance = rounded_rf_distance(outer)
    flash_limit = np.array([v6.maximum_flash_depth(r-FLASH_MARGIN) for r in flash_r])
    rf_limit = rf_distance/RF_TAPER
    ceiling = np.minimum(flash_limit,rf_limit)

    def unsafe(depth):
        return ceiling<depth

    first = float(shorter[unsafe(low)].max(initial=0))
    last = float(shorter[unsafe(high)].max(initial=0))
    if first>=last:
        raise ValueError('Roof has no high-to-low transition interval at these targets')
    h = low+(high-low)*smoothstep((shorter-first)/(last-first))

    # Check the actual candidate bevel and wall from the leather plane to the
    # variable crown. This excludes the lower stack, evaluated independently.
    t = np.linspace(0,1,161)[:,None]
    depths = skin+t*(h-skin)
    inner_surface = free[None,:,:]+t[:,:,None]*BEVEL_WIDTH*normals[None,:,:]
    # Each strip has a straight horizontal thickness from the bevel to the
    # outer wall. Minimise exact distance to the flash axis along that strip.
    strip = outer-inner_surface
    toward_flash = flash_axis-inner_surface
    projection = np.clip((toward_flash*strip).sum(axis=2)/(strip*strip).sum(axis=2),0,1)
    closest = inner_surface+projection[:,:,None]*strip
    optic_gap = np.linalg.norm(closest-flash_axis,axis=2)-v51.flash_radii(depths)[2]-FLASH_MARGIN
    rf_gap = np.minimum.reduce([rounded_rf_distance(inner_surface+u*strip)
                               for u in np.linspace(0,1,9)])-depths*RF_TAPER
    crest_contact = free+((BEVEL_WIDTH+flange_offset)/2)*normals
    live = np.isclose(h,high,rtol=0,atol=1e-9)&(optic_gap.min(axis=0)>=0)&(rf_gap.min(axis=0)>=0)
    outline = support_polygon(crest_contact[live])
    lens_margin = None
    if len(outline)>=3:
        edges = np.roll(outline,-1,axis=0)-outline
        length = np.linalg.norm(edges,axis=1)
        lens_margin = min(float(np.min((edges[:,0]*(y-outline[:,1])-edges[:,1]*(v51.CAMERA_X-outline[:,0]))/length))-v6.LENS_RADIUS
                          for y in (v51.CAMERA_Y1,v51.CAMERA_Y2))
    mean_angle = np.degrees(np.arctan2(BEVEL_WIDTH,h-skin))
    return dict(
        minimum_depth_mm=float(min(h)),maximum_depth_mm=float(max(h)),min_over_skin_mm=float(min(h)-skin),
        max_over_skin_mm=float(max(h)-skin),tall_over_lens_mm=float(max(h)-v6.LENS_DEPTH),
        lowered_length_mm=2*first,each_g2_transition_length_mm=last-first,
        bevel_width_mm=BEVEL_WIDTH,min_bevel_angle_deg=float(min(mean_angle)),max_bevel_angle_deg=float(max(mean_angle)),
        nominal_lower_wall_normal_mm=flange_offset-BEVEL_WIDTH,
        minimum_strip_margin_to_flash_mm=float(optic_gap.min()),
        minimum_strip_margin_to_screened_rf_mm=float(rf_gap.min()),
        restrictive_crest_depth_without_changes_mm=float(ceiling.min()),
        restricted_station_count_below_leather=int(np.count_nonzero(ceiling<skin)),
        lens_disks_projected_support_margin_mm=lens_margin,
        high_contact_polygon_mm=outline.tolist(),
        stations_columns=['perimeter_arclength_mm','candidate_depth_mm','optimistic_local_depth_limit_mm'],
        height_profile_mm=np.column_stack((s,h,ceiling)).tolist())


def assess(drawing,profile,previous):
    if not drawing['source_sha256']==profile['source_sha256']==previous['source_sha256']:
        raise ValueError('V6.2 requires the same Apple drawing, V5.1 meridian and V6.1 analysis')
    source_check = verify_keepout_section(drawing)
    d_surface = float(profile['stations'][-1][0])
    finish = v6.Frame(frameProtectionClearance=.20)
    leather = d_surface+finish.leatherThickness+finish.outerAdhesiveThickness
    top = v6.LENS_DEPTH+finish.frameProtectionClearance
    prior = previous['lower_throat_study']
    throat = prior['flash_lobe_radius_mm_without_wall']
    camera = prior['camera_cap_radius_mm_without_wall']
    turn = prior['concave_free_r_mm']
    wall = prior['radial_wall_mm']
    tpu_offset = wall+prior['fit_per_side_mm']
    flange_offset = tpu_offset+prior['capture_per_side_mm']
    free,normals,_,curve_limit = v61.g2_shoulders(v61.unified_outline(camera,throat,turn))
    rf_tpu = keepout_section(d_surface)
    tpu_cut = flash_x_on_keepout_axis(throat+tpu_offset)
    structural_tpu_overrun = tpu_cut-rf_tpu['rf_left_x_mm']

    # One slanted ray whose origin lies inside Keepout 2, parallel to a
    # fully covered neighbour, traverses the new hole before the outer plane.
    origin = 38.50
    slope = math.tan(math.radians(59.9))
    missing_axial = d_surface-(origin-tpu_cut)/slope
    rf_finish = keepout_section(leather)
    start_of_finish_conflict = first_flash_intersection_of_rf_ray(origin,slope,leather)
    diameter_limit = 2*math.hypot(rf_tpu['rf_left_x_mm']-v51.FLASH_X,v61.RF_Y-v51.FLASH_Y)
    wall_depth_ceiling = limit_depth_for_wall(WALL)

    samples = [float(profile['stations'][0][0]),d_surface,leather,leather+.20,leather+.30,top]
    requested = []
    height_studies = {}
    for low in (.20,.30):
        d = leather+low
        cone = v6.flash_at(d,FLASH_MARGIN)['round_envelope_radius_mm']
        reserve = keepout_section(d)
        requested.append(dict(height_over_leather_mm=low,depth_mm=d,
                              optical_to_rf_gap_before_wall_mm=reserve['optical_to_rf_gap_mm'],
                              optical_to_rf_gap_with_060_wall_mm=reserve['optical_to_rf_gap_mm']-WALL,
                              flare_needed_at_flash_axis_mm=max(0,cone-throat),
                              wall_at_fixed_outer_flash_axis_mm=throat+flange_offset-cone,
                              optimistic_max_outer_finish_stack_mm=wall_depth_ceiling-d_surface-low))
        height_studies[f'{low:.2f}'] = height_trial(free,normals,flange_offset,leather,d,top)
    return dict(
        status='blocked_below_the_variable_crown',
        native_fusion_executed=False,
        target_document='iPhone_16_Leather_MagSafe_V6_2',
        components_if_cleared=['TPU_Case','Camera_Frame'],
        preserved_lower_study=prior,
        lower_g2_concave_radius_limit_mm=curve_limit,
        source_sha256=drawing['source_sha256'],
        keepout_section_validation=source_check,
        offset_profile_screen=dict(
            nominal_bevel_width_mm=BEVEL_WIDTH,
            concave_radius_after_bevel_mm=curve_limit-BEVEL_WIDTH,
            sampled_inner_and_outer_offsets_simple=all(
                v61.simple_polygon(free+offset*normals) for offset in (BEVEL_WIDTH,flange_offset))),
        mandatory_lower_conflicts=dict(
            outer_tpu_depth_mm=d_surface,tpu_x_at_keepout_centre_mm=tpu_cut,
            rf_boundary_at_outer_tpu_mm=rf_tpu['rf_left_x_mm'],
            tpu_hole_overrun_into_keepout_mm=structural_tpu_overrun,
            maximum_flash_lobe_diameter_at_tpu_mm=diameter_limit,
            existing_flash_lobe_diameter_at_tpu_mm=2*(throat+tpu_offset),
            required_diameter_reduction_mm=2*(throat+tpu_offset)-diameter_limit,
            slanted_witness_origin_x_mm=origin,slanted_witness_angle_deg=59.9,
            minimum_witness_missing_axial_tpu_mm=missing_axial,
            necessary_optical_air_on_rf_ray_starts_at_depth_mm=start_of_finish_conflict,
            minimum_axial_finish_loss_on_rf_ray_mm=leather-max(start_of_finish_conflict,d_surface),
            leather_plane_optical_gap_mm=rf_finish['optical_to_rf_gap_mm'],
            leather_plane_gap_before_v51_allowance_mm=keepout_section(leather,0.)['optical_to_rf_gap_mm'],
            max_depth_zero_wall_mm=limit_depth_for_wall(0.),
            max_depth_with_060_wall_mm=wall_depth_ceiling,
            outer_finish_limit_with_060_wall_mm=wall_depth_ceiling-d_surface,
            minimum_uniform_finish_reduction_with_060_wall_mm=leather-wall_depth_ceiling),
        low_side_candidates=requested,
        optical_rf_witnesses=[keepout_section(z) for z in samples],
        roof_trials_only=height_studies,
        assembly=dict(glass_gap_at_inner_flange_mm=prior['glass_gap_worst_mm'],
                      magsafe_glass_gap_before_insert_glue_mm=prior['magsafe_glass_gap_before_insert_glue_mm'],
                      lower_plateau_margin_mm=previous['g2_shoulders_study']['minimum_plateau_margin_in_tpu_depth_mm'],
                      lower_mic_margin_mm=previous['g2_shoulders_study']['minimum_mic_margin_mm'],
                      camera_meridional_radii_at_high_mm=v6.camera_optical_bounds(top),
                      liner_locally_removed=True,leather_retained_in_nominal_model_mm=finish.leatherThickness),
        limitations=['The N–N / M–M flash envelope retains the circular V5.1 allowance at all depths',
                     'The Keepout central section is directly dimensioned; off-axis expansion is a signed-distance engineering screen',
                     'A diagnostic roof cannot clear lower TPU and leather conflicts',
                     'Rigid contact polygon tests cannot replace stress, deformation and physical placement tests'])


def main():
    source = ROOT/'FusionIPhone16Case'
    previous = json.loads((ROOT/'analysis/V6_1_unified_camera_geometry.json').read_text())
    report = assess(json.loads((source/'drawing_data.json').read_text()),
                    json.loads((source/'camera_profile_v51.json').read_text()),previous)
    out = ROOT/'analysis/V6_2_variable_camera_geometry.json'
    out.write_text(json.dumps(report,indent=2,allow_nan=False)+'\n')
    print(out)


if __name__=='__main__':
    main()
