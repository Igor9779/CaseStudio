"""Screen an asymmetric flash lobe against optics and the Apple drawing."""
import json
import math
from pathlib import Path

import numpy as np

from . import analyze_camera_frame_v6 as v6
from . import analyze_camera_frame_v61 as v61
from . import analyze_camera_frame_v62 as v62
from . import analyze_camera_v51 as v51


ROOT = Path(__file__).resolve().parents[1]
DRAWING_URL = 'https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-16.pdf'
GUIDELINES_URL = 'https://developer.apple.com/accessories/Accessory-Design-Guidelines.pdf'
WALLS = (.60, .70, .80)
BEVEL = .20
# Axial coordinates in the middle of the straight part of the drawn Keepout.
RF_TEST_GLASS_X = 38.50
RF_CONTROL_GLASS_X = v61.RF_X
RF_TEST_ANGLE = 59.9


def extend_lobe(points, normals, radius, expansion):
    """Apply a C2 displacement away from the cameras, with a positive Jacobian.

    The quintic is constant at and to the camera side of the flash axis.
    It also has zero first and second derivatives where it reaches full travel.
    The map preserves the curvature continuity of the V6.1 shoulders.
    """
    t = np.clip((points[:, 0]-v51.FLASH_X)/radius, 0, 1)
    result = points.copy()
    result[:, 0] += expansion*v62.smoothstep(t)
    jacobian = 1+expansion/radius*30*t**2*(1-t)**2
    adjusted = normals.copy()
    adjusted[:, 0] /= jacobian
    adjusted /= np.linalg.norm(adjusted, axis=1)[:, None]
    return result, adjusted


def right_at_y(points, y):
    ends = np.roll(points, -1, axis=0)
    crossing = (points[:, 1]>y)!=(ends[:, 1]>y)
    lo, hi = points[crossing], ends[crossing]
    return float(max(lo[:, 0]+(y-lo[:, 1])*(hi[:, 0]-lo[:, 0])/(hi[:, 1]-lo[:, 1])))


def sweep_trial(base, normals, throat, fit, capture, expansion, tpu, skin, crest):
    free, outward = extend_lobe(base, normals, throat, expansion)
    axis = (v51.FLASH_X, v51.FLASH_Y)
    opening = free+BEVEL*outward
    outer_tpu = v62.keepout_section(tpu)
    wall_trials = []
    for wall in WALLS:
        cut = free+(wall+fit)*outward
        flange = cut+capture*outward
        # Retain the groove at the throat. Carry its outer flange normal offset
        # to the crown as an optimistic stock allowance for a short full bevel.
        # No allowance for a sloping 3D wall is subtracted from these numbers.
        wall_trials.append(dict(
            throat_wall_mm=wall,
            groove_step_mm=fit+capture,
            capture_per_side_mm=capture,
            offset_rings_simple_in_sample=all(v61.simple_polygon(p) for p in (cut, flange)),
            tpu_cut_right_x_at_keepout_y_mm=right_at_y(cut, v61.RF_Y),
            tpu_cut_overrun_into_rf_section_mm=right_at_y(cut, v61.RF_Y)-outer_tpu['rf_left_x_mm'],
            tpu_cut_overrun_into_glass_projection_mm=right_at_y(cut, v61.RF_Y)-v61.rf_left(v61.RF_Y),
            flange_right_x_at_flash_axis_mm=right_at_y(flange, v51.FLASH_Y),
            upper_wall_horizontal_mm=wall+fit+capture-BEVEL,
        ))
    return dict(
        expansion_at_flash_axis_mm=expansion,
        free_outline_simple_in_sample=v61.simple_polygon(free),
        beveled_outline_simple_in_sample=v61.simple_polygon(opening),
        free_envelope=v61.envelope(free),
        skin_clearance_all_azimuths_mm=v61.distance_to_axis(free, axis, axis)
            -v6.flash_at(skin, v6.FLASH_MARGIN)['round_envelope_radius_mm'],
        crest_clearance_at_right_flash_axis_mm=right_at_y(opening, v51.FLASH_Y)-v51.FLASH_X
            -v6.flash_at(crest, v6.FLASH_MARGIN)['round_envelope_radius_mm'],
        crest_clearance_all_azimuths_mm=v61.distance_to_axis(opening, axis, axis)
            -v6.flash_at(crest, v6.FLASH_MARGIN)['round_envelope_radius_mm'],
        radial_offsets=wall_trials,
    )


def optical_bounds(throat, depths):
    """Necessary extents even if the lobe may widen in every azimuth."""
    result = []
    for depth in depths:
        h = v6.flash_at(depth)
        radius = v6.flash_at(depth, v6.FLASH_MARGIN)['round_envelope_radius_mm']
        required_x = v51.FLASH_X+radius
        result.append(dict(
            depth_mm=depth,
            documented_horizontal_ray_x_mm=v51.FLASH_X+h['horizontal_radius_mm'],
            round_clear_radius_mm=radius,
            round_clear_right_x_mm=required_x,
            rightward_expansion_for_documented_ray_mm=max(0., h['horizontal_radius_mm']-throat),
            rightward_expansion_for_round_envelope_mm=max(0., radius-throat),
            throat_expansion_with_020_crest_bevel_mm=max(0., radius-throat-BEVEL),
            outer_right_x_with_horizontal_wall_mm={f'{wall:.2f}':required_x+wall for wall in WALLS},
        ))
    return result


def skin_keepout_witness(skin, leather_thickness):
    """Use the drawn central section and the unchanged V5.1 optical envelope."""
    section = v62.keepout_section(skin)
    slope = math.tan(math.radians(RF_TEST_ANGLE))
    entry = v62.first_flash_intersection_of_rf_ray(RF_TEST_GLASS_X, slope, skin)
    skin_start = skin-leather_thickness
    lost = skin-max(skin_start, entry)
    control_x = RF_CONTROL_GLASS_X-skin*slope
    mid = (skin+entry)/2
    test_x = RF_TEST_GLASS_X-mid*slope
    # Both vertical lines lie in the drawn section across the same short
    # depth interval. Optics force air along the flash-side line throughout it.
    vertical_test_x = (v62.keepout_section(mid)['rf_left_x_mm']
                       +v62.keepout_section(mid)['optical_right_x_mm'])/2
    if not (skin_start<entry<skin and section['optical_right_x_mm']<control_x
            and v62.keepout_section(mid)['rf_left_x_mm']<test_x<
                v62.keepout_section(mid)['optical_right_x_mm']):
        raise ValueError('Expected optical and Keepout witness through the leather interval')
    return dict(
        keepout_on_glass_left_mm=v61.rf_left(v61.RF_Y),
        keepout_on_glass_right_mm=v61.RF_X+v61.RF_WIDTH/2,
        keepout_central_y_mm=v61.RF_Y,
        at_leather=section,
        at_leather_gap_without_round_model_allowance_mm=v62.keepout_section(skin, 0.)['optical_to_rf_gap_mm'],
        maximum_depth_before_overlap_in_central_section_mm=v62.limit_depth_for_wall(0.),
        slanted_witness_angle_from_vertical_deg=RF_TEST_ANGLE,
        slanted_rays_origins_on_glass_x_mm=[RF_TEST_GLASS_X, RF_CONTROL_GLASS_X],
        first_required_air_depth_on_test_ray_mm=entry,
        missing_leather_axial_on_test_ray_mm=lost,
        vertical_witness=dict(
            common_interval_depth_mm=[mid, skin],
            test_x_mm=vertical_test_x,
            control_x_mm=RF_CONTROL_GLASS_X,
        ),
    )


def assess(drawing, profile, previous):
    if not drawing['source_sha256']==profile['source_sha256']==previous['source_sha256']:
        raise ValueError('V6.3 requires the same Apple drawing, V5.1 meridian and V6.1 contour')
    source_check = v62.verify_keepout_section(drawing)
    finish = v6.Frame(frameProtectionClearance=v61.LENS_CLEARANCE)
    tpu = float(profile['stations'][-1][0])
    skin = tpu+finish.outerAdhesiveThickness+finish.leatherThickness
    crest = v6.LENS_DEPTH+finish.frameProtectionClearance
    prior = previous['lower_throat_study']
    throat = prior['flash_lobe_radius_mm_without_wall']
    fit, capture = prior['fit_per_side_mm'], prior['capture_per_side_mm']
    base, normals, _, _ = v61.g2_shoulders(v61.unified_outline(
        prior['camera_cap_radius_mm_without_wall'], throat, prior['concave_free_r_mm']))
    layers = optical_bounds(throat, (tpu, skin, skin+.20, skin+.30, crest))
    # Audit the same threshold on the finite sample, alongside the requested grid.
    exact = layers[-1]['throat_expansion_with_020_crest_bevel_mm']
    range_points = [n/2 for n in range(1, 17)]
    trials = [sweep_trial(base, normals, throat, fit, capture, d, tpu, skin, crest)
              for d in range_points]
    conflict = skin_keepout_witness(skin, finish.leatherThickness)
    # This witness uses a directly drawn optical meridian and the glass
    # projection. It needs no interpolation of the off-axis flash shape.
    glass_edge = v61.rf_left(v51.FLASH_Y)
    d_at_glass_projection = v6.maximum_flash_depth(glass_edge-v51.FLASH_X-v6.FLASH_MARGIN)
    return dict(
        status='no_compatible_local_expansion',
        target_document='iPhone_16_Leather_MagSafe_V6_3',
        components_for_feasible_design=['TPU_Case', 'Camera_Frame'],
        native_fusion_executed=False,
        source_sha256=drawing['source_sha256'],
        sources=dict(
            drawing=DRAWING_URL,
            drawing_scope='iPhone 16: printed sheets 3 (N–N/M–M) and 4 (Keepout 2, note 5)',
            guidelines=GUIDELINES_URL,
            guidelines_revision='2026-10-30',
            guidelines_sections=['4.9.1', '4.9.2', '4.9.3', '5.1.1', '5.7.1', '5.10.6'],
            keepout_rule='No conductive material. Nonconductive material must be uniform in thickness.',
        ),
        keepout_section_validation=source_check,
        assumptions=dict(
            depth='positive outward from the rear glass',
            expansion='advance of the free throat along +X at the flash axis relative to V6.1',
            optical_model='V5.1 round envelope of the two Apple flash meridians, with the original allowance',
            optical_allowance_mm=v6.FLASH_MARGIN,
            tpu_outer_depth_mm=tpu, leather_thickness_mm=finish.leatherThickness,
            leather_outer_depth_mm=skin, leather_adhesive_mm=finish.outerAdhesiveThickness,
            lens_glass_depth_mm=v6.LENS_DEPTH, prototype_equal_crest_depth_mm=crest,
            apple_flat_surface_glass_clearance_mm=.85,
            equal_crest_depth_for_apple_flat_surface_glass_clearance_mm=v6.LENS_DEPTH+.85,
            flash_limit_from_drawing_mm=v6.FLASH_LIMIT_DEPTH,
            wall_targets_mm=WALLS,
            reference_free_right_x_mm=v51.FLASH_X+throat,
            reference_tpu_cut_right_x_mm=v51.FLASH_X+throat+WALLS[0]+fit,
            reference_flange_right_x_mm=v51.FLASH_X+throat+WALLS[0]+fit+capture,
            sampled_bevel_mm=BEVEL,
        ),
        optimistic_optical_bounds=layers,
        no_wall_keepout_witness_at_nominal_skin=conflict,
        horizontal_ray_at_nominal_crest=dict(
            flash_y_mm=v51.FLASH_Y,
            glass_projection_left_x_mm=glass_edge,
            round_clear_envelope_first_reaches_glass_projection_depth_mm=d_at_glass_projection,
            documented_ray_overrun_into_glass_projection_mm=layers[-1]['documented_horizontal_ray_x_mm']-glass_edge,
        ),
        one_sided_sweep=trials,
        one_sided_trial_at_necessary_rightward_throat_shift=sweep_trial(
            base, normals, throat, fit, capture, exact, tpu, skin, crest),
    )


def main():
    source = ROOT/'FusionIPhone16Case'
    analysis = ROOT/'analysis'
    drawing = json.loads((source/'drawing_data.json').read_text())
    profile = json.loads((source/'camera_profile_v51.json').read_text())
    previous = json.loads((analysis/'V6_1_unified_camera_geometry.json').read_text())
    report = assess(drawing, profile, previous)
    path = analysis/'V6_3_expanded_flash_geometry.json'
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
    print(path)


if __name__=='__main__':
    main()
