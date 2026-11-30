"""V5.1 preflight and Fusion-call contracts. This adapter has no CAD kernel."""
import json
import math
from pathlib import Path
import types
import unittest
from unittest.mock import Mock,patch

import numpy as np

from test_sketch_constraints import SCRIPT, Collection, P3, builder, register
from tools import analyze_camera_v51 as audit

DATA = SCRIPT.specs.CAMERA_PROFILE_V51
ROOT = Path(__file__).resolve().parents[1]


class CameraDimensions(unittest.TestCase):
    def test_active_ordinates_and_both_end_sections_match_the_optimised_candidate(self):
        b,u = builder()
        g = b.check_camera_layout('offline baseline')
        report = json.loads((ROOT/'analysis/V5_1_camera_optimization.json').read_text())
        candidate = report['camera_taper_candidates']['profiled_small_nozzle']
        self.assertEqual(DATA,candidate['full_profile'])
        self.assertEqual(g['camera'][:3],(13.62,13.62,31.34))
        self.assertEqual(u.params['cameraDiameter'],16.0)
        self.assertEqual(u.params['cameraGlassProtrusion'],3.48)
        self.assertEqual(u.params['plateauProtrusion'],1.85)
        for expected,actual in (
            ('camera_width_mm','camera_widths_mm'),('camera_length_mm','camera_lengths_mm'),
            ('camera_radius_mm','camera_radii_mm'),('flash_diameter_mm','flash_diameters_mm')):
            for old,new in zip(candidate[expected],g[actual]):
                self.assertAlmostEqual(new,old,places=11)
        self.assertEqual(SCRIPT.MODEL_NAME,'iPhone_16_TPU_MagSafe_V5_1')
        self.assertAlmostEqual(g['panel_depths_mm'][1]-g['panel_depths_mm'][0],1.)
        self.assertAlmostEqual(g['minimum_plateau_gap_mm'],.499664449)
        self.assertAlmostEqual(g['camera_to_flash_mm'],.6968994634)
        self.assertAlmostEqual(g['native_envelope_web_lower_bound_mm'],.6729324954)
        self.assertAlmostEqual(g['camera_to_sidewall_mm'],2.337250665)
        self.assertAlmostEqual(g['camera_to_magsafe_mm'],9.079873419)

    def test_all_316_stations_match_smooth_nonlinear_cubic_spans(self):
        b,_ = builder()
        rows = DATA['stations']
        self.assertEqual(len(rows),316)
        rin = rows[0][2]
        cubic_spans = DATA['camera_bezier_spans_mm']
        self.assertGreater(len(cubic_spans),2)
        errors = [abs(b.camera_radius((d-.4)/1.,rin)-camera) for d,_,camera,_ in rows]
        self.assertLess(max(errors),.00035)
        biggest_linear_change = max(abs(rin+(d-.4)*(rows[-1][2]-rin)-camera) for d,_,camera,_ in rows)
        self.assertGreater(biggest_linear_change,.10)
        for (a,b0,r),(c,d,s) in zip(cubic_spans,cubic_spans[1:]):
            self.assertEqual(b0,c)
            self.assertEqual(r[-1],s[0])
            self.assertAlmostEqual((r[-1]-r[-2])/(b0-a),(s[1]-s[0])/(d-c),places=10)
        meridian = b.camera_meridian()
        self.assertEqual(len(meridian),len(cubic_spans)+2)
        for span,(a,b0,radii) in zip(meridian[1:-1],cubic_spans):
            for i,(r,z) in enumerate(span):
                self.assertAlmostEqual(b.mm(r),radii[i],places=11)
                self.assertAlmostEqual(b.mm(z),-(a+(b0-a)*i/3),places=11)

    def test_flash_and_microphone_clear_the_required_envelopes(self):
        b,u = builder()
        g = b.camera_opening_geometry()
        x,y,_,_ = g['flash']
        self.assertAlmostEqual(x,30.01)
        self.assertAlmostEqual(y,22.48)
        self.assertAlmostEqual(u.params['flashR']*2,6.28)
        a,c = g['flash_radii_mm']
        for i in range(101):
            t = i/100
            expected = SCRIPT.specs.flash_optical_radius(.5+t)
            self.assertAlmostEqual(a+t*(c-a)-expected,.05)
        self.assertAlmostEqual(g['flash_optical_margin_mm'],.05)
        self.assertAlmostEqual(g['microphone_clearance_mm'],3.161020989)

    def test_dense_independent_check_preserves_the_optimised_web_and_optical_margin(self):
        b,_ = builder()
        g = b.camera_opening_geometry()
        depth = np.unique(np.r_[np.linspace(.4,1.4,701),[row[0] for row in DATA['stations']]])
        camera = np.array([b.camera_radius(d-.4,g['camera_radii_mm'][0]) for d in depth])
        flash = np.interp(depth,[.4,1.4],g['flash_radii_mm'])
        original = np.interp(depth,[row[0] for row in DATA['stations']],[row[2] for row in DATA['stations']])
        self.assertLess(abs(camera-original).max(),.00058)
        self.assertAlmostEqual(audit.web_between(depth,camera,flash)['minimum_3d_mm'],.697,places=3)
        self.assertGreaterEqual(min(flash-audit.flash_radii(depth)[2]),.05-1e-10)

    def test_default_passes_and_too_narrow_web_stops_before_creating_any_sketch(self):
        b,u = builder()
        self.assertGreater(b.check_camera_layout('baseline')['native_envelope_web_lower_bound_mm'],.60)
        for changes in ({'flashX':'29.8 mm'},{'phoneThickness':'8 mm'},
                        {'backThickness':'1.6 mm'},{'cameraClearance':'.60 mm'},
                        {'minCutoutWeb':'.20 mm','flashX':'29.8 mm'}):
            u.reset(**changes)
            with self.subTest(changes=changes),patch.object(b,'outline') as outline:
                with self.assertRaisesRegex(RuntimeError,'3D validation envelope.*required TPU web'):
                    b.build()
                outline.assert_not_called()
        self.assertEqual(b.states,[])

    def test_plateau_flash_clipping_and_microphone_errors_remain_active(self):
        for changes,reason in (({'cameraOpeningR':'10 mm'},'intersects the audited plateau'),
                               ({'flashOpeningInnerR':'3.14 mm'},'clips the optical envelope'),
                               ({'rearMicX':'26.0 mm'},'microphone'),
                               ({'rearAirGap':'.30 mm'},'below the audited camera plateau'),
                               ({'camera2Y':'13.62 mm'},'camera/case dimensions')):
            b,u = builder()
            u.reset(**changes)
            with self.subTest(changes=changes),self.assertRaisesRegex(RuntimeError,reason):
                b.check_camera_layout('offline invalid')

    def test_native_bound_accounts_for_gaps_at_different_depths(self):
        b,_ = builder()
        # Both walls retreat at 45 degrees. XY gap is .60 mm at every
        # depth, but the true length normal to the walls is shorter.
        self.assertAlmostEqual(b.aperture_segment_gap([(2.,0),(1.,1.)],((2.6,0),(1.6,1.))),
                               .60/math.sqrt(2))
        self.assertEqual(b.aperture_segment_gap([(2.,0),(1.,1.)],((2.6,0),(.9,1.))),0)


class CameraNativeContracts(unittest.TestCase):
    def test_meridians_create_a_prismatic_middle_and_two_caps_and_a_conical_flash_cut(self):
        b,u = builder()
        with patch.object(b,'axis_plane',wraps=b.axis_plane) as planes,patch.object(b,'extrude') as extrude, \
             patch.object(b,'revolve_aperture') as revolve:
            b.add_camera_openings()
        self.assertEqual([call.args[1:3] for call in planes.call_args_list],
                         [('camera1Y','y'),('camera2Y','y'),('flashY','y')])
        center,cap,flash = b.states
        self.assertEqual([len(s.beziers) for s in (center,cap,flash)],[56,28,0])
        self.assertEqual([s.sketch.profiles.count for s in (center,cap,flash)],[2,1,1])
        self.assertEqual(extrude.call_args.args,(center.sketch,'0 mm','camera2Y-camera1Y',
                                               '14 Camera profiled straight span',True))
        self.assertEqual(extrude.call_args.kwargs,{'world_direction':('y',1)})
        self.assertEqual([call.args[-1] for call in revolve.call_args_list],
                         ['15 Camera profiled cap 1','16 Camera profiled cap 2','18 Flash conical through Cut'])
        for sketch_state,call in zip((center,cap,flash),revolve.call_args_list):
            profile,axis,_ = call.args
            self.assertIs(profile,sketch_state.sketch.profiles.item(0))
            self.assertAlmostEqual(axis.points[0].geometry.x,axis.points[1].geometry.x)
        _,_,cone_edge = [line for line in flash.sketch.lines if not line.isConstruction][:3]
        first,last = [p.geometry for p in cone_edge.points]
        self.assertAlmostEqual(abs(first.y-last.y)*10,1.06)
        self.assertAlmostEqual(10*abs(last.x-first.x)/1.06,b.mm('flashOpeningR-flashOpeningInnerR'))
        before = [(p.geometry.x,p.geometry.y) for s in (center,cap,flash) for p,*_ in s.points]
        u.reset(backThickness='1.6 mm')
        for state in (center,cap,flash):
            b.verify_coordinates(state)
        u.reset()
        self.assertEqual([(p.geometry.x,p.geometry.y) for s in (center,cap,flash) for p,*_ in s.points],before)

    def test_revolve_cuts_only_the_case_and_rejects_multiple_lumps(self):
        b,_ = builder()
        b.body = types.SimpleNamespace(isSolid=True,volume=1,lumps=types.SimpleNamespace(count=1))
        b.c.bRepBodies = Collection([b.body])
        axis,profile = object(),object()
        feature = register(types.SimpleNamespace())
        inp = types.SimpleNamespace(setAngleExtent=Mock(return_value=True))
        revolves = types.SimpleNamespace(createInput=Mock(return_value=inp),add=Mock(return_value=feature))
        b.c.features = types.SimpleNamespace(revolveFeatures=revolves)
        op = types.SimpleNamespace(CutFeatureOperation='cut')
        with patch.object(SCRIPT.adsk.fusion,'FeatureOperations',op,create=True), \
             patch.object(b,'require_one_optical_body',wraps=lambda name:SCRIPT.Builder.require_one_optical_body(b,name)):
            SCRIPT.Builder.revolve_aperture(b,profile,axis,'Optical test')
            revolves.createInput.assert_called_once_with(profile,axis,'cut')
            inp.setAngleExtent.assert_called_once_with(False,'360 deg')
            self.assertEqual(inp.participantBodies,[b.body])
            self.assertIs(b.features[-1],feature)
            b.body.lumps.count=2
            with self.assertRaisesRegex(RuntimeError,'one connected solid'):
                SCRIPT.Builder.revolve_aperture(b,profile,axis,'Invalid cut')

    def test_panel_plane_uses_native_face_normal_and_sense(self):
        b,_ = builder()
        for normal,sense in ((-1,False),(1,True)):
            face = types.SimpleNamespace(geometry=types.SimpleNamespace(origin=P3(0,0,-.14),normal=P3(0,0,normal)),
                isParamReversed=sense,boundingBox=types.SimpleNamespace(minPoint=P3(0,0,-.14),maxPoint=P3(8,16,-.14)))
            b.body = types.SimpleNamespace(faces=[face])
            with patch.object(SCRIPT.adsk.core,'Plane',types.SimpleNamespace(cast=lambda v:v),create=True):
                self.assertAlmostEqual(b.rear_panel_plane('offline normal'),-1.4)
                face.isParamReversed = not sense
                with self.assertRaisesRegex(RuntimeError,'actual outside rear plane'):
                    b.rear_panel_plane('wrong normal')

    def test_actual_verifier_uses_contiguous_camera_slabs_and_conical_flash_masks(self):
        b,_ = builder()
        b.mag_safe_panel_planes = lambda context:(-1.4,-.4)
        with patch.object(b,'camera_temporary_capsule',side_effect=lambda *args:args) as capsule, \
             patch.object(b,'temporary_aperture_frustum',side_effect=lambda *args:args) as frustum, \
             patch.object(b,'check_camera_empty',return_value={}) as empty, \
             patch.object(b,'require_optical_material') as full, patch.object(b,'verify_optical_sections',return_value=57):
            g = SCRIPT.Builder.verify_camera_opening(b,'offline verification')
        self.assertEqual(g['camera_verified_band_count'],50)
        self.assertEqual(capsule.call_count,150)
        self.assertEqual(empty.call_count,51)
        self.assertEqual(full.call_count,51)
        bands = [call.args for call in capsule.call_args_list[::3]]
        self.assertAlmostEqual(bands[0][2],-.4005)
        self.assertAlmostEqual(bands[-1][1],-1.3995)
        for previous,current in zip(bands,bands[1:]):
            self.assertAlmostEqual(previous[1],current[2])
            self.assertGreater(previous[0][3],current[0][3])
        self.assertEqual(frustum.call_count,3)
        _,_,zlow,zhigh,rlo,rhi = frustum.call_args_list[0].args
        self.assertAlmostEqual((rlo-rhi)/(zhigh-zlow),math.tan(math.radians(56)))

    def test_native_radius_probes_detect_off_profile_wall(self):
        b,_ = builder()
        g = b.check_camera_layout('offline input')
        x,y1,y2,_ = g['camera']
        fx,fy,_,_ = g['flash']
        r1,r2 = g['flash_radii_mm']
        def contains(p):
            xx,yy,d = 10*p.x,10*p.y,-10*p.z
            fraction = d-.4
            camera_radius = b.camera_radius(fraction,g['camera_radii_mm'][0])
            flash_radius = r1+fraction*(r2-r1)
            air = (math.hypot(xx-x,max(y1-yy,yy-y2,0))<camera_radius or
                   math.hypot(xx-fx,yy-fy)<flash_radius)
            return 0 if air else 1
        b.body = types.SimpleNamespace(pointContainment=contains)
        api = types.SimpleNamespace(PointOutsidePointContainment=0,PointInsidePointContainment=1)
        with patch.object(SCRIPT.adsk.fusion,'PointContainment',api,create=True):
            self.assertEqual(b.verify_optical_sections(g,-1.4,-.4),57)
            b.body.pointContainment = lambda p:1
            with self.assertRaisesRegex(RuntimeError,'Native aperture radius differs'):
                b.verify_optical_sections(g,-1.4,-.4)

    def test_native_boolean_rejects_missing_material_even_with_a_clean_hole(self):
        b,_ = builder()
        ring,inner = [types.SimpleNamespace(faces=types.SimpleNamespace(count=1),volume=.01) for _ in range(2)]
        b.body = object()
        ops = types.SimpleNamespace(DifferenceBooleanType='difference',IntersectionBooleanType='intersection')
        mock = Mock(return_value=True)
        api = types.SimpleNamespace(get=lambda:types.SimpleNamespace(booleanOperation=mock))
        with patch.object(SCRIPT.adsk.fusion,'TemporaryBRepManager',api,create=True), \
             patch.object(SCRIPT.adsk.fusion,'BooleanTypes',ops,create=True):
            with self.assertRaisesRegex(RuntimeError,'lacks a continuous full-thickness'):
                b.require_optical_material('strip',ring,inner)
            with self.assertRaisesRegex(RuntimeError,'residual material'):
                b.check_camera_empty('opening',ring,'offline')


if __name__=='__main__':
    unittest.main()
