"""Open-notch regressions with analytic primitives; NO Fusion kernel is run.

Sketch adapters exercise the actual constrained coordinate routes. The transient
Boolean adapter intersects axis-aligned defect blocks only; it cannot certify the
native case. Roof/lip/web fault injection tests the production acceptance logic.
"""
import math
import types
import unittest
from unittest.mock import patch

from test_sketch_constraints import SCRIPT, Collection, P3, builder, register
from test_parameter_sweep import fixture


class Blocks:
    def __init__(self, *bounds):
        self.bounds = bounds

    def intersection_volume(self, bounds):
        low, high = bounds
        return sum(math.prod(max(0, min(b,d)-max(a,c)) for a,b,c,d in zip(low,high,lo,hi))
                   for lo,hi in self.bounds)


class BoxManager:
    def __init__(self):
        self.reject = False
        self.target = None

    def createBox(self, box):
        self.target = types.SimpleNamespace(bounds=box, faces=types.SimpleNamespace(count=6), volume=0)
        return self.target

    def booleanOperation(self, target, tool, operation):
        if self.reject:
            return False
        assert operation == 'intersection'
        volume = tool.intersection_volume(target.bounds)
        target.faces.count = 6 if volume else 0
        target.volume = volume/1000
        return True


def oriented_box(center, length_direction, width_direction, length, width, height):
    # Convert the production API call's cm back to mm independently.
    assert (length_direction.x,length_direction.y,length_direction.z) == (1,0,0)
    assert (width_direction.x,width_direction.y,width_direction.z) == (0,1,0)
    xyz = (center.x,center.y,center.z)
    return ([10*(c-s/2) for c,s in zip(xyz,(length,width,height))],
            [10*(c+s/2) for c,s in zip(xyz,(length,width,height))])


class OpenCutouts(unittest.TestCase):
    def setUp(self):
        self.manager = BoxManager()
        for obj,name,value in [
            (SCRIPT.adsk.core,'Vector3D',types.SimpleNamespace(create=P3)),
            (SCRIPT.adsk.core,'OrientedBoundingBox3D',types.SimpleNamespace(create=oriented_box)),
            (SCRIPT.adsk.fusion,'TemporaryBRepManager',types.SimpleNamespace(get=lambda:self.manager)),
            (SCRIPT.adsk.fusion,'BooleanTypes',types.SimpleNamespace(IntersectionBooleanType='intersection')),
        ]:
            p = patch.object(obj,name,value,create=True)
            p.start()
            self.addCleanup(p.stop)

    def captured_checks(self, b):
        checks = {}
        def capture(label,bounds,solid,context):
            checks[label] = (bounds,solid)
            return dict(label=label)
        with patch.object(b,'check_solid_box',capture):
            report = b.verify_open_cutouts('offline box coverage')
        self.assertEqual(report['box_count'],len(checks))
        return checks

    def test_thin_wall_checks_use_the_unchanged_cavity_and_all_four_exterior_sections(self):
        b,u=builder()
        b.c.bRepBodies=types.SimpleNamespace(item=lambda i:object())
        with patch.object(b,'check_solid_box') as probe:
            SCRIPT.Builder.verify_housing_wall_sections(b)
        checks={c.args[0]:c.args[1:3] for c in probe.call_args_list}
        self.assertEqual(len(checks),12)
        for label,axis,edge,sign in [('left',0,0,-1),('right',0,71.63,1),
                                     ('top',1,0,-1),('bottom',1,147.64,1)]:
            for zone,offsets,solid in [('wall',(.31,1.29),True),('cavity',(.27,.29),False),
                                       ('outside',(1.31,1.33),False)]:
                bounds,expected_solid=checks[f'{label} straight {zone}']
                self.assertIs(expected_solid,solid)
                for plane,expected in zip(bounds,sorted(edge+sign*value for value in offsets)):
                    self.assertAlmostEqual(plane[axis],expected)

    def test_factory_ordinates_and_nominal_ligaments_are_preserved(self):
        b,u = builder()
        layout = b.check_cutout_layout('offline nominal')
        self.assertEqual([n['name'] for n in layout['notches']],
                         [SCRIPT.BUTTON_GROUP_NAME,SCRIPT.LEFT_OPENING_NAME,SCRIPT.BOTTOM_OPENING_NAME])
        expected = [(29.83,68.83,.25),(45.68,110.7903735688,-.05),(13.765,57.865,-.22)]
        for notch,(low,high,lip) in zip(layout['notches'],expected):
            with self.subTest(wall=notch['wall']):
                self.assertAlmostEqual(notch['low_mm'],low)
                self.assertAlmostEqual(notch['high_mm'],high)
                self.assertAlmostEqual(notch['lip_top_mm'],lip)
                self.assertAlmostEqual(notch['floor_mm'],-.4)
                self.assertAlmostEqual(notch['start_mm'],low-7.5)
                self.assertAlmostEqual(notch['end_mm'],high+7.5)
        self.assertAlmostEqual(layout['inner_bend_mm'],.2)
        self.assertAlmostEqual(layout['outer_bend_normal_mm'],1.2)
        self.assertAlmostEqual(layout['outer_bend_vertical_mm'],1.2)
        self.assertNotIn('openCutoutBackEdgeRecess',u.params)
        self.assertNotIn('openCutoutCornerRadius',u.params)
        usb = layout['notches'][-1]
        self.assertAlmostEqual((usb['low_mm']+usb['high_mm'])/2,b.mm('phoneWidth/2'))
        for key,value in zip(('caseWidth','caseHeight','caseDepth','backThickness'),(74.23,150.24,10.01,1.00)):
            self.assertAlmostEqual(u.params[key],value)

    def test_rounding_never_obstructs_original_button_or_usb_keepouts(self):
        b,u = builder()
        b.build()
        for overrides in ({},{'cutoutRadius':'1.2 mm'},{'buttonClearance':'.4 mm'},
                          {'phoneThickness':'8 mm','phoneWidth':'72 mm'}):
            u.reset(**overrides)
            layout = b.check_cutout_layout('offline keepout containment')
            for notch in layout['notches']:
                state = next(s for s in b.states if s.sketch.name==notch['name']+' wall profile')
                b.verify_coordinates(state)
                a,c = (state.beziers[i][1][-1].geometry for i in (2,5))
                for low,high,z in notch['functional_boxes_mm']:
                    self.assertLessEqual(10*a.x,low+1e-9)
                    self.assertGreaterEqual(10*c.x,high-1e-9)
                    self.assertLessEqual(10*a.y,z-1e-9)
                    self.assertAlmostEqual(a.y,c.y)
            bottom=layout['notches'][-1]
            self.assertGreaterEqual(bottom['minimum_clearance_above_lip_mm'],.02-1e-9)
            if overrides=={'buttonClearance':'.4 mm'}:
                self.assertAlmostEqual(bottom['lip_top_mm'],-.32)

    def test_actual_build_uses_open_cuts_through_wall_and_rim(self):
        b,u = builder()
        extrudes,planes,blends = [],[],[]
        b.extrude = lambda *args,**kwargs:extrudes.append((args,kwargs))
        b.add_opening_blend = lambda *args:blends.append(args)
        def plane(base,coordinate,axis,name):
            planes.append((coordinate,axis,name))
            return base
        b.axis_plane = plane
        b.build()
        cuts = [(a,k) for a,k in extrudes if 'curved open cut' in a[3]]
        self.assertEqual([k['world_direction'] for a,k in cuts],[('x',-1),('x',1),('y',-1)])
        names = (SCRIPT.BUTTON_GROUP_NAME,SCRIPT.LEFT_OPENING_NAME,SCRIPT.BOTTOM_OPENING_NAME)
        self.assertEqual([a[3] for a,k in cuts],[n+' curved open cut' for n in names])
        expected_planes = [('x',73.93),('x',-2.3),('y',149.94)]
        planes = [(c,a,n) for c,a,n in planes if n.endswith('wall profile plane') or n=='18 USB-C access plane']
        self.assertEqual(len(planes),3)
        for (coord,axis,_),(expected_axis,value) in zip(planes,expected_planes):
            self.assertEqual(axis,expected_axis)
            self.assertAlmostEqual(b.mm(coord),value)
        rear = [(a,k) for a,k in extrudes if 'exterior lip bend cut' in a[3]]
        self.assertEqual([k['world_direction'] for a,k in rear],[('y',1),('y',1),('x',1)])
        self.assertEqual([entry[2] for entry in blends],
                         [n+' exterior '+end+' blend' for n in names for end in ('entry','exit')])
        self.assertTrue(all(a[4] for a,k in cuts+rear))
        supports = [a[3] for a,k in extrudes if 'support clearance' in a[3]]
        self.assertEqual(supports,[n+' support clearance cut' for n in names[:2]])
        for i,(a,k) in enumerate(rear):
            self.assertIs(a[0],blends[2*i][1])
        self.assertFalse(any('setback' in a[3] for a,k in extrudes))
        for edits in (dict(retentionInset='.8 mm',cutoutOverrun='1.2 mm',cutoutRadius='1.2 mm'),
                      dict(openCutoutTransitionLength='7 mm',openCutoutButtonLipHeight='.75 mm',
                           openCutoutBottomLipHeight='.15 mm')):
            u.reset(**edits)
            for state in b.states:
                b.verify_coordinates(state)

    def test_shoulders_have_continuous_slope_and_curvature_and_no_vertical_segments(self):
        b,u=builder()
        b.build()
        def derivatives(poles,end):
            x,y=[p.geometry.x for p in poles],[p.geometry.y for p in poles]
            a,b,c = (3,2,1) if end else (0,1,2)
            dx = x[3]-x[0]
            sign = -1 if end else 1
            return (3*sign*(y[b]-y[a])/dx,6*(y[a]-2*y[b]+y[c])/dx**2)
        for notch in b.check_cutout_layout('offline')['notches']:
            state = next(s for s in b.states if s.sketch.name==notch['name']+' wall profile')
            self.assertEqual(len(state.beziers),6)
            self.assertEqual(state.radii,[])
            for i in (0,3):
                spans = [ps for _,ps,_ in state.beziers[i:i+3]]
                self.assertEqual(derivatives(spans[0],False),(0,0))
                for a,c in zip(spans,spans[1:]):
                    self.assertIs(a[-1],c[0])
                    for previous,current in zip(derivatives(a,True),derivatives(c,False)):
                        self.assertAlmostEqual(previous,current)
                self.assertAlmostEqual(derivatives(spans[-1],True)[0],0)
                self.assertAlmostEqual(derivatives(spans[-1],True)[1],0)
                for poles in spans:
                    coords=[p.geometry.x for p in poles]
                    self.assertTrue(all(a<c for a,c in zip(coords,coords[1:])) or
                                    all(a>c for a,c in zip(coords,coords[1:])))

    def test_transverse_curves_keep_a_full_nominal_millimetre_normal_to_the_bend(self):
        b,u=builder()
        b.build()
        for notch in b.check_cutout_layout('offline')['notches']:
            name=notch['name']
            outer=next(s for s in b.states if s.sketch.name==name+' lip start').beziers[0][1]
            state=b.opening_section_sketch(notch,notch['low'],'offline inner contour')
            b.opening_bend_curve(state,notch['outward'],notch['base']+'+fitClearance','-rearAirGap',
                                 'innerFillet','innerFillet')
            inner=state.beziers[0][1]
            for step in range(21):
                t=step/20
                weights=((1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3)
                delta=[10*sum(w*(getattr(a.geometry,axis)-getattr(c.geometry,axis))
                              for w,a,c in zip(weights,outer,inner)) for axis in ('x','y')]
                self.assertAlmostEqual(math.hypot(*delta),1,delta=.0004)
        self.assertLess(b.check_cutout_layout('offline')['notches'][-1]['corner_projection_mm'],.027)

    def test_exterior_blends_are_solid_local_cuts_with_station_end_conditions(self):
        b,u=builder()
        before,after=object(),object()
        b.body=before;b.c.bRepBodies=Collection([after])
        calls=[]
        class Stations:
            def add(self,profile):
                calls.append(profile)
                return types.SimpleNamespace(setDirectionEndCondition=lambda *args:calls.append(args) or True)
        inp=types.SimpleNamespace(loftSections=Stations())
        feature=register(types.SimpleNamespace(name=''))
        b.c.features=types.SimpleNamespace(loftFeatures=types.SimpleNamespace(
            createInput=lambda operation:calls.append(operation) or inp,add=lambda value:feature))
        with patch.object(SCRIPT.adsk.fusion,'FeatureOperations',
                          types.SimpleNamespace(CutFeatureOperation='cut'),create=True):
            SCRIPT.Builder.add_opening_blend(b,types.SimpleNamespace(profiles=Collection(['start'])),
                                            types.SimpleNamespace(profiles=Collection(['end'])),'entry')
        self.assertEqual(calls,['cut','start',('0 deg','1'),'end',('0 deg','1')])
        self.assertEqual(inp.participantBodies,[before])
        self.assertTrue(inp.isSolid)
        self.assertIs(b.body,after)

    def test_closed_roof_is_rejected_even_when_button_center_is_empty(self):
        b,u = builder()
        checks = self.captured_checks(b)
        roof = ([71.95,33.5,8.2],[73.3,34.6,8.5])
        b.body = Blocks(roof)
        self.assertEqual(b.body.intersection_volume(([72,33.9,3.8],[72.1,34.1,4.0])),0)
        bounds,solid = checks[SCRIPT.BUTTON_GROUP_NAME+' continuous opening above lip']
        with self.assertRaisesRegex(RuntimeError,'obstructed open cutout'):
            b.check_solid_box('Action roof',bounds,solid,'offline defect')

    def test_remaining_inner_retaining_lip_is_rejected(self):
        b,u = builder()
        checks = self.captured_checks(b)
        # Inside the phone plan envelope: a wall-only depth check would miss it.
        b.body = Blocks(([71.3,33.0,8.1],[71.6,35.0,8.5]))
        bounds,solid = checks[SCRIPT.BUTTON_GROUP_NAME+' continuous opening above lip']
        with self.assertRaisesRegex(RuntimeError,'obstructed open cutout'):
            b.check_solid_box('Action lip',bounds,solid,'offline defect')

    def test_raised_edge_cannot_enter_the_phone_envelope(self):
        b,u = builder()
        checks = self.captured_checks(b)
        bounds,solid = checks[SCRIPT.BUTTON_GROUP_NAME+' phone clearance inside lip']
        b.body = Blocks(([71.41,51,.04],[71.60,51.5,.20]))
        with self.assertRaisesRegex(RuntimeError,'obstructed open cutout'):
            b.check_solid_box('lip intrudes into phone',bounds,solid,'offline defect')

    def test_empty_open_channel_and_intact_back_box_use_correct_units(self):
        b,u = builder()
        checks = self.captured_checks(b)
        bounds,solid = checks[SCRIPT.BOTTOM_OPENING_NAME+' expanded functional envelope 1']
        b.body = Blocks()
        self.assertEqual(b.check_solid_box('empty USB',bounds,solid,'offline')['actual_volume_mm3'],0)
        bounds,solid = checks[SCRIPT.BOTTOM_OPENING_NAME+' rear panel preserved']
        b.body = Blocks(bounds)
        result = b.check_solid_box('intact USB back',bounds,solid,'offline')
        self.assertAlmostEqual(result['actual_volume_mm3'],result['expected_volume_mm3'])
        self.assertGreater(result['actual_volume_mm3'],1)
        self.assertIsNot(self.manager.target,b.body)

    def test_erased_usb_back_or_local_bridge_fails(self):
        b,u = builder()
        checks = self.captured_checks(b)
        b.body = Blocks()
        for label in (SCRIPT.BOTTOM_OPENING_NAME+' rear panel preserved',SCRIPT.LEFT_OPENING_NAME+' exit retained wall material'):
            bounds,solid = checks[label]
            with self.subTest(label=label),self.assertRaisesRegex(RuntimeError,'missing protective material'):
                b.check_solid_box(label,bounds,solid,'offline defect')

    def test_boolean_failure_is_not_accepted_as_an_empty_cut(self):
        b,u = builder()
        b.body = Blocks()
        self.manager.reject = True
        with self.assertRaisesRegex(RuntimeError,'Boolean failed'):
            b.check_solid_box('failed kernel',([0,0,0],[1,1,1]),False,'offline failure')

    def test_layout_rejects_collision_thin_floor_and_excessive_radius(self):
        for overrides,reason in [
            ({'actionY':'17 mm'},'corner'),
            ({'controlY':'138 mm'},'corner'),
            ({'usbCenterX':'1 mm'},'corner'),
            ({'backThickness':'.5 mm'},'thinner'),
            ({'wallThickness':'.5 mm'},'thinner'),
            ({'cutoutRadius':'1.7 mm'},'obstruct'),
            ({'openCutoutTransitionLength':'20 mm'},'corner'),
            ({'openCutoutButtonLipHeight':'2.5 mm'},'functional envelope'),
            ({'openCutoutControlLipHeight':'.5 mm'},'functional envelope'),
            ({'openCutoutBottomLipHeight':'.01 mm'},'continuous low lip'),
            ({'flashX':'1 mm','flashY':'50 mm'},'flash aperture'),
        ]:
            b,u = builder()
            u.reset(**overrides)
            with self.subTest(overrides=overrides),self.assertRaisesRegex(RuntimeError,reason):
                b.check_cutout_layout('offline invalid parameters')

    def test_isolated_body_or_lump_is_rejected(self):
        b,u,body = fixture()
        body.lumps = types.SimpleNamespace(count=2)
        with self.assertRaisesRegex(RuntimeError,'one closed'):
            b.verify()
        body.lumps.count = 1
        b.c.bRepBodies.append(body)
        with self.assertRaisesRegex(RuntimeError,'one closed'):
            b.verify()

    def test_sweep_restores_parameters_after_new_opening_validation_failure(self):
        b,u,body = fixture()
        baseline = b.verify()
        original = b.check_solid_box
        def fail_radius_trial(label,bounds,solid,context):
            if math.isclose(b.mm('cutoutRadius'),1.2) and not solid:
                raise RuntimeError('injected blocked front edge')
            return original(label,bounds,solid,context)
        b.check_solid_box = fail_radius_trial
        with self.assertRaisesRegex(RuntimeError,'blocked front edge'):
            b.sweep(baseline)
        self.assertEqual(b.sweep_results[-1]['parameter'],'cutoutRadius')
        self.assertTrue(b.sweep_results[-1]['restoration_ok'])
        b.check_restored(baseline,b.verify())

    def test_former_internal_posts_are_rejected(self):
        b,u = builder()
        checks = self.captured_checks(b)
        defects = [
            (SCRIPT.LEFT_OPENING_NAME,([-1.75,65,-.38],[-.1,82,7.9])),
            (SCRIPT.BUTTON_GROUP_NAME,([71.95,39.9,3.5],[73.3,40.1,7.9])),
            (SCRIPT.BUTTON_GROUP_NAME,([71.95,55.2,3.5],[73.3,55.4,7.9])),
            (SCRIPT.BOTTOM_OPENING_NAME,([26.4,147.96,1.5],[26.6,149.3,7.9])),
            (SCRIPT.BOTTOM_OPENING_NAME,([44.9,147.96,1.5],[45.1,149.3,7.9])),
        ]
        for name,block in defects:
            b.body = Blocks(block)
            bounds,solid = checks[name+' continuous opening above lip']
            with self.subTest(block=block),self.assertRaisesRegex(RuntimeError,'obstructed open cutout'):
                b.check_solid_box('old internal post',bounds,solid,'offline injected post')

    def test_all_retained_end_sections_and_lower_ligaments_require_material(self):
        b,u = builder()
        checks = self.captured_checks(b)
        labels = [label for label in checks if 'retained ' in label or 'rear panel preserved' in label]
        self.assertEqual(len(labels),9)
        b.body = Blocks()
        for label in labels:
            bounds,solid = checks[label]
            self.assertTrue(solid)
            with self.subTest(label=label),self.assertRaisesRegex(RuntimeError,'missing protective material'):
                b.check_solid_box(label,bounds,solid,'offline erased end wall')

    def test_merged_boundaries_follow_original_coordinates_and_clearances(self):
        b,u = builder()
        for overrides in ({},{'phoneWidth':'72 mm'},{'buttonClearance':'.4 mm'},
                          {'volumeDownY':'55 mm'},{'usbCenterX':'27 mm'},
                          {'actionY':'33 mm','volumeUpY':'50 mm'}):
            u.reset(**overrides)
            layout = b.check_cutout_layout('offline merged bounds')
            group,bottom = layout['notches'][0],layout['notches'][-1]
            lows = [b.mm(center)-b.mm(half)-b.mm('buttonClearance') for _,center,half,right in SCRIPT.BUTTONS if right]
            highs = [b.mm(center)+b.mm(half)+b.mm('buttonClearance') for _,center,half,right in SCRIPT.BUTTONS if right]
            extra = b.mm('buttonCutoutExtraClearance')
            self.assertAlmostEqual(group['low_mm'],min(lows)-extra)
            self.assertAlmostEqual(group['high_mm'],max(highs)+extra)
            left = layout['notches'][1]
            self.assertAlmostEqual(left['low_mm'],min(b.mm('sideButtonY-8.85 mm-buttonClearance'),
                                   b.mm('controlY-controlHalfY-controlFlare-buttonClearance'))-extra)
            self.assertAlmostEqual(left['high_mm'],max(b.mm('sideButtonY+8.85 mm+buttonClearance'),
                                   b.mm('controlY+controlHalfY+controlFlare+buttonClearance'))+extra)
            axis = b.mm('phoneWidth/2')
            span = max(axis-b.mm('bottomOpeningLow'),b.mm('bottomOpeningHigh')-axis)
            extra = b.mm('bottomCutoutExtraClearance')
            self.assertAlmostEqual(bottom['low_mm'],axis-span-extra)
            self.assertAlmostEqual(bottom['high_mm'],axis+span+extra)

    def test_recess_boundary_windows_detect_material_or_excessive_cut(self):
        b,u = builder()
        checks = self.captured_checks(b)
        for name in (SCRIPT.BUTTON_GROUP_NAME,SCRIPT.LEFT_OPENING_NAME,SCRIPT.BOTTOM_OPENING_NAME):
            with self.subTest(zone=name):
                bounds,solid = checks[name+' outer bend normal 0.5/0.65 void']
                self.assertFalse(solid)
                b.body = Blocks(bounds)
                with self.assertRaisesRegex(RuntimeError,'obstructed'):
                    b.check_solid_box('old rear lip',bounds,solid,'offline')
                bounds,solid = checks[name+' rear panel preserved']
                self.assertTrue(solid)
                self.assertAlmostEqual(bounds[1][2]-bounds[0][2],1-2*SCRIPT.CHECK_INSET_MM)
                b.body = Blocks()
                with self.assertRaisesRegex(RuntimeError,'missing protective material'):
                    b.check_solid_box('excessive trim',bounds,solid,'offline')



if __name__ == '__main__':
    unittest.main(verbosity=2)
