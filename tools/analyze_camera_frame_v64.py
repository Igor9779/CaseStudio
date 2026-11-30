"""Optimize and verify the actual spline geometry used by the V6.4 generator."""
import base64
import hashlib
import json
import math
from pathlib import Path
import zlib

import numpy as np

from FusionIPhone16CaseV64 import specs as s
from . import analyze_camera_frame_v6 as v6
from . import analyze_camera_frame_v61 as v61
from . import analyze_camera_frame_v62 as v62
from . import analyze_camera_frame_v63 as v63
from . import analyze_camera_v51 as phone


ROOT = Path(__file__).resolve().parents[1]
FLASH = np.array([phone.FLASH_X, phone.FLASH_Y])
LENSES = np.array([[phone.CAMERA_X, phone.CAMERA_Y1], [phone.CAMERA_X, phone.CAMERA_Y2]])
MIC = np.array([phone.MIC_X, phone.MIC_Y])
AIR, BACK = phone.INNER_Z, phone.OUTER_Z-phone.INNER_Z
STATIONS = 108
CUT_TOL = s.SECTION_TOLERANCE
PARTITION_DEPTH = 4  # Exact subdivision of each cubic into 16 convex hulls.


def resample(points, normals):
    loop = np.vstack((points, points[0]))
    lengths = np.r_[0., np.cumsum(np.linalg.norm(np.diff(loop, axis=0), axis=1))]
    station = np.arange(STATIONS)*lengths[-1]/STATIONS
    base = np.array([np.interp(station, lengths, axis) for axis in loop.T]).T
    direction = np.array([np.interp(station, lengths, np.r_[axis, axis[0]]) for axis in normals.T]).T
    return base, direction/np.linalg.norm(direction, axis=1)[:, None]


def cubics(points):
    return np.asarray([s.periodic_span(points, i) for i in range(len(points))])


def subdivide(poles, levels=PARTITION_DEPTH):
    for _ in range(levels):
        one = (poles[:, :-1]+poles[:, 1:])/2
        two = (one[:, :-1]+one[:, 1:])/2
        tip = (two[:, 0]+two[:, 1])/2
        left = np.stack((poles[:, 0], one[:, 0], two[:, 0], tip), axis=1)
        right = np.stack((tip, two[:, 1], one[:, 2], poles[:, 3]), axis=1)
        poles = np.stack((left, right), axis=1).reshape(-1, 4, poles.shape[-1])
    return poles


def box_distance(points, target):
    return np.linalg.norm(np.maximum(np.maximum(points.min(axis=1)-target,
                                                target-points.max(axis=1)), 0), axis=1)


def flash_support_bound(inner, outer):
    # A separating line normal to the closest sampled normal strip bounds
    # the whole control hull; its valid lower bound also includes all v.
    start, end = inner.mean(axis=1), outer.mean(axis=1)
    leg = end-start
    fraction = np.clip(((FLASH-start)*leg).sum(axis=1)/(leg*leg).sum(axis=1),0,1)
    direction = start+fraction[:,None]*leg-FLASH
    direction /= np.linalg.norm(direction,axis=1)[:,None]
    support = (np.concatenate((inner,outer),axis=1)-FLASH)*direction[:,None]
    return support.sum(axis=2).min(axis=1)


def candidate(camera, radius, stretch, air=AIR, back=BACK):
    points, normals, _, _ = v61.g2_shoulders(v61.unified_outline(camera, radius, 3.2))
    points, normals = v63.extend_lobe(points, normals, radius, stretch)
    base, normal = resample(points, normals)
    skin, _, upper = s.low_boundaries(air, back)
    low = upper+s.MIN_UPPER_FLANGE+.012
    high = v6.LENS_DEPTH+s.LENS_STANDOFF
    towards_flash = FLASH-base
    outer_projection = np.clip((towards_flash*normal).sum(axis=1), 0, s.FLANGE)
    minimum_radius = np.linalg.norm(towards_flash-outer_projection[:, None]*normal, axis=1)
    ceiling = np.array([v6.maximum_flash_depth(r-v6.FLASH_MARGIN-.24) for r in minimum_radius])
    height = np.clip(ceiling-s.VALIDATED_SHIFT-.020, low, high)
    inner = subdivide(cubics(np.column_stack((base, height))))
    outer = subdivide(cubics(base+s.FLANGE*normal))
    r = flash_support_bound(inner[:, :, :2], outer)
    h = inner[:, :, 2].max(axis=1)+s.VALIDATED_SHIFT+CUT_TOL
    optical_rest = float((r-phone.flash_radii(h)[2]-v6.FLASH_MARGIN).min())

    contact = (inner[:, 0, :2]+outer[:, 0, :2])/2
    hull = v62.support_polygon(contact[np.isclose(inner[:, 0, 2], high, atol=1e-10, rtol=0.)])
    edge = np.roll(hull, -1, axis=0)-hull
    if len(hull)<3:
        raise ValueError('Crown has fewer than three high contacts')
    margins = []
    for x, y in LENSES:
        cross = edge[:, 0]*(y-hull[:, 1])-edge[:, 1]*(x-hull[:, 0])
        margins.append(float((cross/np.linalg.norm(edge, axis=1)).min()-v6.LENS_RADIUS))
    return dict(base=base, normal=normal, height=height, hull=hull, camera=camera,
                radius=radius, stretch=stretch, optical_rest=optical_rest, lens_support=min(margins))


def distance_to_center_segment(chunks, first, second):
    """Support-plane lower bound from cubic control hulls to a vertical axis."""
    mean = chunks.mean(axis=1)
    projected = np.column_stack((np.full(len(mean),first[0]),
                                 np.clip(mean[:, 1],first[1],second[1])))
    normal = mean-projected
    normal /= np.linalg.norm(normal,axis=1)[:,None]
    support = np.maximum(normal@first,normal@second)
    return float(((chunks*normal[:,None]).sum(axis=2).min(axis=1)-support).min())


def frame_boundary_certificate(base, normal, heights):
    """Independent closed-shell check on exact ring samples in world XYZ."""
    rings = s.frame_rings(base,normal,heights,AIR,BACK)
    rows = np.asarray([subdivide(cubics(r),3)[:,0] for r in rings])
    rows[:,:,2] *= -1
    vertices = rows.reshape(-1,3)
    k = np.arange(len(vertices)).reshape(rows.shape[:2])
    i,j = np.roll(k,-1,axis=1),np.roll(k,-1,axis=0)
    diagonal = np.roll(j,-1,axis=1)
    triangles = np.concatenate((np.stack((k,i,diagonal),axis=-1).reshape(-1,3),
                                np.stack((k,diagonal,j),axis=-1).reshape(-1,3)))
    edges = np.stack((triangles,np.roll(triangles,-1,axis=1)),axis=-1).reshape(-1,2)
    sense = np.sign(edges[:,1]-edges[:,0])
    undirected,group,counts = np.unique(np.sort(edges,axis=1),axis=0,return_inverse=True,return_counts=True)
    a,b,c = np.moveaxis(vertices[triangles],1,0)
    volume = float(np.einsum('ij,ij->i',a,np.cross(b,c)).sum()/6)
    minimum_area = float(np.linalg.norm(np.cross(b-a,c-a),axis=1).min()/2)
    chi = len(vertices)-len(undirected)+len(triangles)
    return dict(
        connected_shell=bool(np.all(counts==2) and not np.any(np.bincount(group,weights=sense, minlength=len(counts)))
                             and chi==0 and minimum_area>1e-6 and volume>0.),
        # Every ring grid vertex is connected by a circumferential path and
        # a meridional path. No weld, post-hoc repair or extra shell is used.
        boundary_mesh_euler_characteristic=chi,
        boundary_mesh_triangles=len(triangles), minimum_triangle_area_mm2=minimum_area,
        signed_boundary_mesh_volume_mm3=volume,
    )


def housing_edges(drawing):
    """Same four convex phone-outline transforms used by the case builder."""
    w, h = 71.63, 147.64
    transforms = (lambda a,b:(w-a,b), lambda a,b:(w-b,h-a),
                  lambda a,b:(a,h-b), lambda a,b:(b,a))
    corners = []
    for transform in transforms:
        spans = np.array([[transform(x,y) for x,y in span] for span in drawing['bezier_segments_mm']])
        corners.extend(subdivide(spans, 6)[:, 0, :])
        corners.append(spans[-1,-1])
    points = np.asarray(corners)
    chord = np.roll(points,-1,axis=0)-points
    lengths = np.linalg.norm(chord,axis=1)
    keep = lengths>1e-9
    normals = chord[keep,::-1]*[-1,1]/lengths[keep,None]
    return points[keep], normals


def planar_certificates(picked, drawing, plateau):
    base, normal = picked['base'], picked['normal']
    chunks = subdivide(cubics(base))
    xy = chunks[:, 0]
    lens_axis_dist = distance_to_center_segment(chunks,LENSES[0],LENSES[1])
    mic = distance_to_center_segment(chunks,MIC,MIC)-phone.MIC_R
    corners, directions = housing_edges(drawing)
    outer = cubics(base+s.LINER_CUT*normal).reshape(-1,2)
    housing_gap = float((outer@directions.T-(corners*directions).sum(axis=1)).min())+.10
    # For each vertex the normal projection onto its span midpoint gives a
    # lower bound on the norm of the blended direction through the interval.
    directions = subdivide(cubics(normal))
    mid = directions.mean(axis=1)
    minimum_normal = float(((directions*mid[:, None]).sum(axis=-1)/
                            np.linalg.norm(mid, axis=1)[:, None]).min())
    ring_x,ring_y,r = phone.RING_X,phone.RING_Y,phone.RING_R
    largest = subdivide(cubics(base+s.LINER_CUT*normal))
    mag_gap = float(box_distance(largest, (ring_x,ring_y)).min()-r)
    align_start = ring_y+43.335-(18.07-7.07)/2
    align_gap = float((largest[:, :, 1].min()-align_start)*-1-7.07/2)
    checked = (0., s.BEVEL, s.WALL, s.SEAT, s.BEVEL+s.WALL+.045, s.FLANGE, s.LINER_CUT)
    # Check actual evaluation points, and the regularity of the full normal
    # strip. Its Jacobian is affine in the lateral offset.
    simple = all(v61.simple_polygon(subdivide(cubics(base+offset*normal),2)[:,0]) for offset in checked)
    strip = []
    for offset in (0.,s.LINER_CUT):
        p = subdivide(cubics(base+offset*normal))
        derivative = np.diff(p,axis=1)
        nx,ny = np.moveaxis(directions,-1,0)
        dx,dy = np.moveaxis(derivative,-1,0)
        strip.append(float((dy[:, :, None]*nx[:, None, :]-dx[:, :, None]*ny[:, None, :]).min()))
    inside = all(v61.contains_point(xy,x,y) for x,y in [*LENSES, MIC, FLASH])
    return dict(
        aperture_contains_all_centres=inside,
        conservative_phone_plateau_radius_mm=plateau,
        plateau_margin_mm=lens_axis_dist-plateau-CUT_TOL,
        camera_fov_margin_mm=lens_axis_dist-max(v6.camera_optical_bounds(v6.LENS_DEPTH+s.LENS_STANDOFF+
                                            s.VALIDATED_SHIFT))-CUT_TOL,
        lens_physical_margin_mm=lens_axis_dist-v6.LENS_RADIUS-CUT_TOL,
        rear_microphone_margin_mm=mic-CUT_TOL,
        lateral_wall_to_largest_contour_mm=housing_gap-CUT_TOL,
        magsafe_ring_to_largest_contour_mm=mag_gap-CUT_TOL,
        magsafe_alignment_to_largest_contour_mm=align_gap-CUT_TOL,
        minimum_radial_wall_mm=s.WALL*minimum_normal,
        maximum_radial_wall_top_mm=s.WALL+.045,
        minimum_bevel_radial_mm=s.BEVEL*minimum_normal,
        minimum_interlock_mm=s.CAPTURE*minimum_normal,
        ring_offsets_simple=bool(simple),
        strip_jacobian_lower_bound=min(strip),
        two_watertight_topologies='one through-opening and one closed frame with shared edges',
    )


def summarize_grid(x, y, d, mask, voxel):
    k,j,i = np.nonzero(mask)
    if not len(i):
        return dict(volume_mm3=0.,bounds_mm=None,section_bounds=[])
    step=voxel
    return dict(
        volume_mm3=float(len(i)*math.prod(step)),
        bounds_mm=[[float(axis[indices.min()]-spacing/2),float(axis[indices.max()]+spacing/2)]
                   for axis,indices,spacing in zip((x,y,d),(i,j,k),step)],
        section_bounds=[dict(depth_mm=float(d[level]),sampled_area_mm2=float(m.sum()*step[0]*step[1]),
                            x_mm=[float(x[col.min()]-step[0]/2),float(x[col.max()]+step[0]/2)],
                            y_mm=[float(y[row.min()]-step[1]/2),float(y[row.max()]+step[1]/2)])
                        for level,m in enumerate(mask) if m.any()
                        for row,col in [np.nonzero(m)]],
        voxel_occupancy_zlib_base64=base64.b64encode(zlib.compress(np.packbits(mask).tobytes())).decode('ascii'),
    )


def inside_grid(poly, x, y):
    a,b = poly,np.roll(poly,-1,axis=0)
    result = np.zeros((len(y),len(x)),dtype=bool)
    for i,v in enumerate(y):
        live = (a[:,1]>v)!=(b[:,1]>v)
        p,q = a[live],b[live]
        cross = p[:,0]+(v-p[:,1])*(q[:,0]-p[:,0])/(q[:,1]-p[:,1])
        result[i] = ((cross[:,None]>x).sum(axis=0)%2).astype(bool)
    return result


def rf_audit(base, normal, heights):
    """All modified volumes, clipped against the continuous Keepout screen.

    Physical central section from Apple. Off axis the parallel expansion of
    the rounded footprint is a documented engineering model, not a field solve.
    """
    step = (.055, .055, .025)
    skin, lower, upper = s.low_boundaries(AIR, BACK)
    finest = subdivide(cubics(np.column_stack((base, normal, heights))))[:,0]
    p,n,crest = finest[:,:2],finest[:,2:4],finest[:,4]
    x = np.arange(30., float(p[:,0].max())+s.LINER_CUT+.16,step[0])
    y = np.arange(float(p[:,1].min())-s.LINER_CUT-.16,float(p[:,1].max())+s.LINER_CUT+.16,step[1])
    d = np.arange(step[2]/2,v6.LENS_DEPTH+s.LENS_STANDOFF,step[2])
    xx,yy = np.meshgrid(x,y)
    rf_distance = v62.rounded_rf_distance(np.stack((xx,yy),axis=-1))
    zone = rf_distance[None,:,:]<=d[:,None,None]*v62.RF_TAPER
    seat = inside_grid(p+s.SEAT*n,x,y)
    liner = inside_grid(p+s.LINER_CUT*n,x,y)
    bare_masks = {
        'TPU_removed': (AIR,AIR+BACK,seat), 'leather_adhesive_removed': (AIR+BACK,AIR+BACK+s.ADHESIVE,seat),
        'leather_removed': (AIR+BACK+s.ADHESIVE,skin,seat),
        'liner_removed': (AIR-s.ADHESIVE-s.LINING,AIR-s.ADHESIVE,liner),
        'liner_adhesive_removed': (AIR-s.ADHESIVE,AIR,liner),
    }
    results = {}
    removed = np.zeros_like(zone)
    for key,(lo,hi,xy_mask) in bare_masks.items():
        mask = zone&xy_mask[None,:,:]&(d[:,None,None]>=lo)&(d[:,None,None]<hi)
        removed |= mask
        results[key] = summarize_grid(x,y,d,mask,step)

    # At constant depth the wall follows the same spline offset law. Each
    # flash-side portion may end at a different crest; its cut gives an
    # interval of active perimeter stations, closed by the two normal strips.
    reduced = np.zeros_like(zone)
    for i,z in enumerate(d):
        if z < lower-s.LOWER_FLANGE:
            continue
        if z < skin:
            inner = np.zeros_like(crest)
        else:
            inner = s.BEVEL*np.clip((z-skin)/(crest-skin),0,1)
        if z < lower:
            outer = np.full_like(crest,s.FLANGE)
        elif z < upper:
            outer = np.full_like(crest,s.WALL)
        else:
            t = np.clip((z-upper)/(crest-upper),0,1)
            outer = s.FLANGE+(s.BEVEL+s.WALL+.045-s.FLANGE)*t
        active = (crest>=z)
        outer_edge,inside_edge = p+outer[:,None]*n,p+inner[:,None]*n
        if active.all():
            band = inside_grid(outer_edge,x,y)&~inside_grid(inside_edge,x,y)
        elif active.any():
            # Split the cyclic path at an inactive station. The volume sum
            # converges with both the layer step and spline sampling.
            start = int(np.flatnonzero(~active)[0])
            stop = np.where(np.diff(np.r_[False,np.roll(active,-start),False]))[0]
            band = np.zeros_like(seat)
            for a,b in zip(stop[::2],stop[1::2]):
                ids = np.arange(start+a,start+b)%len(p)
                if len(ids)>=2:
                    band |= inside_grid(np.vstack((outer_edge[ids],inside_edge[ids[::-1]])),x,y)
        else:
            continue
        reduced[i] = zone[i]&band
    results['frame_added'] = summarize_grid(x,y,d,reduced,step)
    results['dielectric_removed_without_replacement'] = summarize_grid(x,y,d,removed&~reduced,step)
    results['frame_material_replacing_original_stack'] = summarize_grid(x,y,d,removed&reduced,step)
    results['additional_dielectric_outside_original_stack'] = summarize_grid(x,y,d,reduced&~removed,step)
    return dict(
        status='violated_advisory_only', uniform_dielectric_thickness_passed=False,
        uniform_dielectric_thickness_required_by_apple=True,
        conductive_material_permitted=False, material_rf_properties_confirmed=False,
        verified_central_section=v62.keepout_section(skin),
        off_axis_model='outward parallel expansion of the rounded footprint, tan(60 deg) per mm',
        glass_footprint=dict(center_xy_mm=[v61.RF_X,v61.RF_Y],size_xy_mm=[v61.RF_WIDTH,v61.RF_LENGTH],
                            corner_radius_mm=v61.RF_CORNER),
        coordinates='X right, Y down, depth outwards from rear glass. Bounds are X,Y,depth.',
        voxel_step_mm=step, no_rf_measurement=True,
        grid=dict(point_zero_xyz_mm=[float(x[0]),float(y[0]),float(d[0])],shape_dyx=zone.shape,
                  occupancy='zlib/base64 of packbits in big-endian bit order; X fastest, depth slowest'),
        vertical_missing_stack_max_in_keepout_mm=float((removed&~reduced).sum(axis=0).max()*step[2]),
        vertical_added_stack_max_in_keepout_mm=float((reduced&~removed).sum(axis=0).max()*step[2]),
        changes=results,
    )


def assess(drawing, profile):
    if drawing['source_sha256']!=profile['source_sha256']:
        raise ValueError('Apple source and the V5.1 reference profile differ')
    source = v62.verify_keepout_section(drawing)
    traces, detail = phone.load_traces(drawing)
    start = AIR-s.AXIAL_PLAY/2-s.LOWER_FLANGE-s.VALIDATED_SHIFT-CUT_TOL
    depths = np.unique(np.r_[np.linspace(start,1.85,321),
                             *[z[(z>start)&(z<1.85)] for z,_ in traces.values()]])
    _,body = phone.body_radii(phone.sample(traces, depths), detail)
    plateau = float(body.max())
    choices = [candidate(11.44,r,stretch) for r in (7.20,7.35,7.50,7.65,7.80,7.95)
               for stretch in (.35,.55,.75,.95)]
    feasible = [r for r in choices if r['optical_rest']>=.035 and r['lens_support']>=.75]
    selected = min(feasible, key=lambda r:(r['radius']+r['stretch'],-r['lens_support']))
    base,normal,heights = (selected[k] for k in ('base','normal','height'))
    geometry = planar_certificates(selected,drawing,plateau)
    geometry.update(frame_boundary_certificate(base,normal,heights))
    skin,lower,upper = s.low_boundaries(AIR,BACK)
    radial_core = geometry['minimum_radial_wall_mm']/s.WALL
    wall_at_bevel_root = s.WALL-s.BEVEL*(upper-skin)/(float(heights.min())-skin)
    geometry['minimum_radial_wall_mm'] = radial_core*wall_at_bevel_root
    geometry.update(
        flash_full_azimuth_lower_bound_mm=selected['optical_rest'],
        crest_support_over_lens_mm=v6.LENS_DEPTH+s.LENS_STANDOFF-v6.LENS_DEPTH,
        lens_projection_margin_inside_support_hull_mm=selected['lens_support'],
        minimum_crown_mm=float(cubics(heights[:,None]).min()),
        maximum_crown_mm=float(heights.max()),
        crown_contact_hull_xy_mm=selected['hull'].tolist(),
        aperture_envelope=v61.envelope(subdivide(cubics(base))[:,0]),
        tpu_aperture_envelope=v61.envelope(subdivide(cubics(base+s.SEAT*normal))[:,0]),
        minimum_upper_flange_mm=float(heights.min()-upper),
        lower_flange_mm=s.LOWER_FLANGE,
        minimum_glass_to_frame_mm=start+CUT_TOL,
        lining_to_glass_mm=AIR-s.ADHESIVE-s.LINING,
        no_extra_adhesive_magsafe_glass_gap_mm=AIR-s.ADHESIVE-s.LINING-.05,
        groove_axial_mm=upper-lower,
        retained_axial_mm=skin-AIR, groove_radial_mm=s.FIT+s.CAPTURE,
    )
    gates = dict(
        phone=geometry['plateau_margin_mm']>.06 and geometry['lens_physical_margin_mm']>.10
            and geometry['minimum_glass_to_frame_mm']>=.10,
        flash=geometry['flash_full_azimuth_lower_bound_mm']>=.035,
        camera_fov=geometry['camera_fov_margin_mm']>.05,
        microphone=geometry['rear_microphone_margin_mm']>.10 and geometry['aperture_contains_all_centres'],
        thickness=.60<=geometry['minimum_radial_wall_mm']<=geometry['maximum_radial_wall_top_mm']<=.80,
        retention=geometry['minimum_interlock_mm']>=.19 and geometry['minimum_upper_flange_mm']>=.20
            and geometry['groove_axial_mm']-geometry['retained_axial_mm']>=.049,
        simple=geometry['ring_offsets_simple'] and geometry['strip_jacobian_lower_bound']>0.,
        connectivity=geometry['connected_shell'],
        sidewalls=geometry['lateral_wall_to_largest_contour_mm']>=.60,
        magsafe=min(geometry['magsafe_ring_to_largest_contour_mm'],
                    geometry['magsafe_alignment_to_largest_contour_mm'])>=.60,
        protection=geometry['lens_projection_margin_inside_support_hull_mm']>.75,
    )
    profile_geometry = dict(base=base.tolist(),normals=normal.tolist(),crest=heights.tolist(),plateau_radius=plateau)
    geometry_hash = hashlib.sha256(json.dumps(profile_geometry,separators=(',',':')).encode()).hexdigest()
    report = dict(
        model=s.MODEL_NAME, source_sha256=drawing['source_sha256'],
        status='offline_mandatory_pass_native_pending' if all(gates.values()) else 'blocked',
        mandatory_geometry=gates, measured=geometry, fusion_executed=False,
        geometry_sha256=geometry_hash, frame_dimensions_mm=s.certified_dimensions(),
        materials_mm=dict(leather=s.LEATHER,lining=s.LINING,adhesive_per_side=s.ADHESIVE),
        search=[{key:r[key] for key in ('camera','radius','stretch','optical_rest','lens_support')} for r in choices],
        selected={key:selected[key] for key in ('camera','radius','stretch','optical_rest','lens_support')},
        keepout_2=dict(drawing_section_verification=source,**rf_audit(base,normal,heights)),
        limitations=['Phone collision envelopes are bounds inferred from the Apple drawing sections.',
                     'Flash uses the larger of both Apple meridians at every azimuth.',
                     'RF intersections are a sampled geometry inventory. Physical RF and imaging remain untested.'],
    )
    profile_data = dict(
        model=s.MODEL_NAME, source_sha256=drawing['source_sha256'], gates=gates, **profile_geometry,
    )
    return report,profile_data


def main():
    source=ROOT/'FusionIPhone16Case'
    drawing=json.loads((source/'drawing_data.json').read_text())
    profile=json.loads((source/'camera_profile_v51.json').read_text())
    report,data=assess(drawing,profile)
    report_text=json.dumps(report,indent=2,allow_nan=False)+'\n'
    target=ROOT/'analysis/V6_4_experimental_geometry.json'
    target.write_text(report_text)
    if report['status']=='blocked':
        raise SystemExit('V6.4 has mandatory blockers. '+str(report['mandatory_geometry']))
    data['report_sha256']=hashlib.sha256(report_text.encode()).hexdigest()
    (ROOT/'FusionIPhone16CaseV64/frame_profile_v64.json').write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    print(target)


if __name__=='__main__':
    main()
