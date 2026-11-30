"""MagSafe dimensions, profile selection and BRep-call contracts; no CAD kernel."""
import ast
import hashlib
import json
import math
from pathlib import Path
import types
import unittest
from unittest.mock import patch

from test_sketch_constraints import (
    SCRIPT, Collection, P3, Plane, builder, register,
)


TRIALS=(('wallThickness','1.8 mm'),('fitClearance','.4 mm'),('phoneWidth','72 mm'),
        ('phoneHeight','148 mm'),('phoneThickness','8 mm'),('backThickness','1.6 mm'),
        ('buttonClearance','.4 mm'),('cameraClearance','.6 mm'),('cornerRadius','17.5 mm'),
        ('retentionInset','.8 mm'),('cutoutRadius','1.2 mm'),('cutoutOverrun','1.2 mm'))


def circle_loop(circle):
    return types.SimpleNamespace(profileCurves=Collection([types.SimpleNamespace(sketchEntity=circle)]))


def ring_profiles(state):
    outer,inner=[c for c,r,p in state.radii]
    disk=types.SimpleNamespace(profileLoops=Collection([circle_loop(inner)]))
    ring=types.SimpleNamespace(profileLoops=Collection([circle_loop(outer),circle_loop(inner)]))
    state.sketch.profiles=Collection([disk,ring])
    return disk,ring


class MagSafeDimensions(unittest.TestCase):
    def test_exact_dimensions_edge_gap_depth_and_provisional_center(self):
        b,u=builder();g=b.mag_safe_layout()
        for key,expected in [('outer_radius_mm',27.5),('inner_radius_mm',22.5),('ring_width_mm',5),
                             ('alignment_radius_mm',3.535),('alignment_length_mm',18.07),
                             ('center_offset_mm',43.335),('edge_gap_mm',6.8),('depth_mm',.65),
                             ('remaining_back_mm',.35),('insert_protrusion_without_glue_mm',.05),
                             ('gap_to_glass_without_glue_mm',.35),('exterior_z_mm',-1.4),
                             ('interior_z_mm',-.4)]:
            self.assertAlmostEqual(g[key],expected)
        self.assertEqual(g['center_mm'],[35.815,73.82])
        self.assertAlmostEqual(g['alignment_center_mm'][1],117.155)
        self.assertAlmostEqual(g['bounds_mm'][1][1]-g['bounds_mm'][0][3],6.8)
        self.assertAlmostEqual(g['pocket_floor_z_mm'],-1.05)
        self.assertIn('PROVISIONAL',g['center_status'])
        self.assertAlmostEqual(g['camera_aperture_gap_mm'],9.0798734194)

    def test_ring_uses_two_circles_and_selects_annulus_instead_of_center_disk(self):
        b,u=builder();ring,cap=b.mag_safe_sketches();disk,annulus=ring_profiles(ring)
        self.assertIs(b.mag_safe_ring_profile(ring),annulus)
        self.assertIsNot(b.mag_safe_ring_profile(ring),disk)
        self.assertEqual([r for c,r,p in ring.radii],['magSafeOuterDiameter/2','magSafeInnerDiameter/2'])
        self.assertEqual([c.geometry.radius for c,r,p in ring.radii],[2.75,2.25])
        self.assertIs(ring.radii[0][2],ring.radii[1][2])
        self.assertEqual(len(cap.radii),2)
        centers=[p.geometry.y*10 for c,r,p in cap.radii]
        self.assertAlmostEqual(centers[0]-3.535,108.12)
        self.assertAlmostEqual(centers[1]+3.535,126.19)
        for state in (ring,cap):b.verify_coordinates(state)

    def test_inside_plane_keeps_capsule_below_ring_in_a_reversed_sketch(self):
        b,u=builder()
        with patch.object(b,'axis_plane',return_value=Plane(P3(1,0,0),P3(0,-1,0))) as plane:
            ring,cap=b.mag_safe_sketches()
        self.assertEqual(plane.call_args.args[1:3],('-rearAirGap','z'))
        self.assertAlmostEqual(b.mm(plane.call_args.args[1]),-.4)
        ring_world_y=-10*ring.radii[0][2].geometry.y
        cap_world_y=[-10*p.geometry.y for _,_,p in cap.radii]
        self.assertAlmostEqual(sum(cap_world_y)/2-ring_world_y,43.335)
        self.assertAlmostEqual(cap_world_y[0]-3.535-(ring_world_y+27.5),6.8)

    def test_invalid_annular_profile_is_never_replaced_with_all_profiles(self):
        for defect in ('disk_only','duplicate_boundary','extra_profile'):
            b,u=builder();state,_=b.mag_safe_sketches();disk,annulus=ring_profiles(state)
            if defect=='disk_only':state.sketch.profiles=Collection([disk])
            if defect=='duplicate_boundary':annulus.profileLoops[0]=annulus.profileLoops[1]
            if defect=='extra_profile':state.sketch.profiles.append(disk)
            with self.subTest(defect=defect),self.assertRaises(RuntimeError):b.mag_safe_ring_profile(state)

    def test_12_original_trials_recompute_magsafe_and_restore_expressions(self):
        b,u=builder();states=b.mag_safe_sketches()
        baseline=[(p.geometry.x,p.geometry.y) for s in states for p,x,y,label in s.points]
        for name,expr in TRIALS:
            u.reset(**{name:expr});g=b.mag_safe_layout()
            for s in states:b.verify_coordinates(s)
            self.assertAlmostEqual(g['center_mm'][0],b.mm('phoneWidth/2'))
            self.assertAlmostEqual(g['edge_gap_mm'],6.8)
            self.assertAlmostEqual(g['remaining_back_mm'],b.mm('backThickness')-.65)
            self.assertAlmostEqual(g['pocket_floor_z_mm'],-1.05)
            self.assertAlmostEqual(g['exterior_z_mm'],-.4-b.mm('backThickness'))
            self.assertGreater(g['camera_aperture_gap_mm'],b.mm('minCutoutWeb'))
            u.reset()
            self.assertEqual([(p.geometry.x,p.geometry.y) for s in states for p,x,y,label in s.points],baseline)

    def test_thin_panel_collisions_wrong_radius_and_center_gap_are_rejected(self):
        invalid=[{'backThickness':'.99 mm'},{'magSafePocketDepth':'1 mm'},
                 {'magSafeCenterY':'40 mm'},{'magSafeCenterY':'125 mm'},{'magSafeCenterX':'30 mm'},
                 {'magSafeAlignmentRadius':'7.07 mm'},{'magSafeAlignmentCenterOffset':'6.8 mm'},
                 {'magSafeInnerDiameter':'55 mm'},{'magSafePocketDepth':'.66 mm'},
                 {'magSafeInsertThickness':'1.05 mm'}]
        for override in invalid:
            b,u=builder();u.reset(**override)
            with self.subTest(override=override),self.assertRaises(RuntimeError):b.mag_safe_layout()


class MagSafeNativeContracts(unittest.TestCase):
    def test_real_panel_plane_contract_requires_positive_inner_normal_and_full_thickness(self):
        for z,sign,expected in [(-.04,1,True),(-.04,-1,False),(-.05,1,False)]:
            b,u=builder()
            b.rear_panel_plane=lambda context:-1.4
            b.body=types.SimpleNamespace(faces=[types.SimpleNamespace(
                geometry=types.SimpleNamespace(origin=P3(0,0,z),normal=P3(0,0,sign)),
                isParamReversed=False)])
            with self.subTest(z=z,sign=sign),patch.object(
                    SCRIPT.adsk.core,'Plane',types.SimpleNamespace(cast=lambda surface:surface),create=True):
                if expected:
                    self.assertEqual(b.mag_safe_panel_planes('offline'),(-1.4,-.4))
                else:
                    with self.assertRaisesRegex(RuntimeError,'phone-facing rear plane'):
                        b.mag_safe_panel_planes('offline')

    def test_temporary_masks_use_cm_radii_and_true_capsule_length(self):
        b,u=builder();cylinders=[];boxes=[];operations=[]
        def cylinder(a,r,c,s):cylinders.append((a,r,c,s));return object()
        manager=types.SimpleNamespace(createCylinderOrCone=cylinder,createBox=lambda box:boxes.append(box) or object(),
            booleanOperation=lambda target,tool,operation:operations.append(operation) or True)
        with patch.object(SCRIPT.adsk.fusion,'TemporaryBRepManager',types.SimpleNamespace(get=lambda:manager),create=True), \
             patch.object(SCRIPT.adsk.fusion,'BooleanTypes',types.SimpleNamespace(DifferenceBooleanType='difference',UnionBooleanType='union'),create=True), \
             patch.object(SCRIPT.adsk.core,'Vector3D',types.SimpleNamespace(create=P3),create=True), \
             patch.object(SCRIPT.adsk.core,'OrientedBoundingBox3D',types.SimpleNamespace(create=lambda *args:args),create=True):
            b.mag_safe_temporary('ring',-1.05,-.4)
            self.assertEqual([c[1] for c in cylinders],[2.75,2.25])
            self.assertAlmostEqual(cylinders[0][0].z,-.105);self.assertAlmostEqual(cylinders[0][2].z,-.04)
            self.assertAlmostEqual(cylinders[0][0].x,3.5815)
            cylinders.clear();b.mag_safe_temporary('alignment',-1.05,-.4)
        self.assertEqual(operations,['difference','union','union'])
        self.assertAlmostEqual(cylinders[0][1],.3535)
        self.assertAlmostEqual(cylinders[1][0].y-cylinders[0][0].y,1.1)
        for actual,wanted in zip(boxes[0][3:],[.707,1.1,.065]):self.assertAlmostEqual(actual,wanted)

    def test_selected_blind_cut_points_toward_exterior_for_both_sketch_orientations(self):
        for sign in (1,-1):
            b,u=builder();state,_=b.mag_safe_sketches();_,annulus=ring_profiles(state)
            state.sketch.xDirection=types.SimpleNamespace(crossProduct=lambda other:P3(0,0,sign))
            body=object();b.body=body;b.c.bRepBodies=Collection([body]);calls=[]
            inp=types.SimpleNamespace(setOneSideExtent=lambda extent,direction:calls.append((extent,direction)) or True)
            feature=register(types.SimpleNamespace(name=''))
            def create(profiles,operation):
                self.assertEqual(list(profiles),[annulus]);self.assertEqual(operation,'cut');return inp
            b.c.features=types.SimpleNamespace(extrudeFeatures=types.SimpleNamespace(createInput=create,add=lambda value:feature))
            class Objects(Collection):
                def add(self,obj):self.append(obj)
            with patch.object(SCRIPT.adsk.core,'ObjectCollection',types.SimpleNamespace(create=Objects),create=True), \
                 patch.object(SCRIPT.adsk.fusion,'FeatureOperations',types.SimpleNamespace(CutFeatureOperation='cut'),create=True), \
                 patch.object(SCRIPT.adsk.fusion,'OffsetStartDefinition',types.SimpleNamespace(create=lambda x:x),create=True), \
                 patch.object(SCRIPT.adsk.fusion,'DistanceExtentDefinition',types.SimpleNamespace(create=lambda x:x),create=True), \
                 patch.object(SCRIPT.adsk.fusion,'ExtentDirections',types.SimpleNamespace(PositiveExtentDirection='positive',NegativeExtentDirection='negative'),create=True):
                b.mag_safe_cut(state,[annulus],'annulus')
            self.assertEqual(inp.startExtent,'0 mm');self.assertEqual(inp.participantBodies,[body])
            self.assertEqual(calls,[('magSafePocketDepth','positive' if sign<0 else 'negative')])

    def test_floor_measurements_use_real_plane_normal_and_reject_wrong_depth(self):
        for defect in (None,'depth','normal','missing'):
            b,u=builder();g=b.mag_safe_layout();x,y=g['center_mm'];cy=g['alignment_center_mm'][1]
            def face(px,py):
                z=g['pocket_floor_z_mm']/10+(0.001 if defect=='depth' else 0)
                return types.SimpleNamespace(geometry=types.SimpleNamespace(origin=P3(0,0,z),normal=P3(0,0,1)),
                    isParamReversed=defect=='normal',pointOnFace=P3(px/10,py/10,z))
            b.body=types.SimpleNamespace(faces=[face(x+25,y),face(x,cy)])
            if defect=='missing':b.body.faces.pop()
            with patch.object(SCRIPT.adsk.core,'Plane',types.SimpleNamespace(cast=lambda surface:surface),create=True):
                if defect:
                    with self.subTest(defect=defect),self.assertRaisesRegex(RuntimeError,'BRep floor'):b.mag_safe_floor_faces('offline')
                else:
                    measured=b.mag_safe_floor_faces('offline')
                    for values in measured.values():self.assertAlmostEqual(values[0],.65)

    def verify_contract(self,defect=None):
        b,u=builder();g=b.mag_safe_layout();masks=[]
        b.body=types.SimpleNamespace(isSolid=True,lumps=types.SimpleNamespace(count=1))
        b.c.bRepBodies=Collection([b.body])
        b.mag_safe_panel_planes=lambda context:(g['exterior_z_mm'],g['interior_z_mm'])
        b.mag_safe_floor_faces=lambda context:dict(ring=[.65],alignment=[.65])
        def shape(part,zlow,zhigh,inset=0):
            m=types.SimpleNamespace(part=part,zlow=zlow,zhigh=zhigh,inset=inset,faces=types.SimpleNamespace(count=6))
            masks.append(m);return m
        b.mag_safe_temporary=shape
        def boolean(target,tool,operation):
            if tool is not b.body:return True
            failed=(defect=='obstructed' and operation=='intersection' or
                    defect=='back' and math.isclose(target.zhigh,g['pocket_floor_z_mm']-.01) or
                    defect=='outside_pocket' and math.isclose(target.zhigh,g['exterior_z_mm']+.02) or
                    defect=='center_erased' and target.part=='center')
            target.faces.count=1 if failed else 0;return defect!='boolean_failure'
        manager=types.SimpleNamespace(booleanOperation=boolean,
            createCylinderOrCone=lambda a,r,c,s:shape('center',a.z*10,c.z*10))
        if defect=='bodies':b.c.bRepBodies.append(b.body)
        if defect=='lumps':b.body.lumps.count=2
        with patch.object(SCRIPT.adsk.fusion,'TemporaryBRepManager',types.SimpleNamespace(get=lambda:manager),create=True), \
             patch.object(SCRIPT.adsk.fusion,'BooleanTypes',types.SimpleNamespace(DifferenceBooleanType='difference',IntersectionBooleanType='intersection'),create=True):
            result=SCRIPT.Builder.verify_magsafe(b,'offline API contract')
        return result,masks

    def test_native_checks_cover_empty_pockets_residual_panel_and_central_disk(self):
        result,masks=self.verify_contract()
        self.assertEqual(len(result['checks']),9)
        self.assertAlmostEqual(masks[0].zlow,-1.04);self.assertAlmostEqual(masks[0].zhigh,-.39)
        self.assertAlmostEqual(masks[1].zlow,-1.39);self.assertAlmostEqual(masks[1].zhigh,-1.06)
        self.assertAlmostEqual(masks[2].zlow,-1.39);self.assertAlmostEqual(masks[2].zhigh,-1.38)
        self.assertEqual(masks[-1].part,'center')

    def test_absent_pocket_erased_center_or_back_boolean_failure_and_islands_fail(self):
        for defect in ('obstructed','back','outside_pocket','center_erased','boolean_failure','bodies','lumps'):
            with self.subTest(defect=defect),self.assertRaises(RuntimeError):self.verify_contract(defect)

    def creation_contract(self,defect=None):
        b,u=builder();calls=[]
        def body(role):
            return types.SimpleNamespace(role=role,faces=types.SimpleNamespace(count=6),isSolid=True,volume=.67682)
        before,after=body('before'),body('after');b.body=before;b.c.bRepBodies=Collection([before])
        b.mag_safe_panel_planes=lambda context:(-1.4,-.4)
        b.mag_safe_material_check=lambda target,solid,label,context:calls.append(('support',label)) or {}
        b.mag_safe_temporary=lambda part,*args:body(part)
        sketches=b.mag_safe_sketches
        def profiles():
            ring,cap=sketches();disk,annulus=ring_profiles(ring)
            cap.sketch.profiles=Collection([object(),object()])
            return ring,cap
        b.mag_safe_sketches=profiles
        def cut(state,profiles,name):
            calls.append(('cut',name))
            if 'annular' in name:self.assertEqual(profiles[0].profileLoops.count,2)
            else:self.assertEqual(len(profiles),2)
            b.body=after;b.c.bRepBodies=Collection([after])
        b.mag_safe_cut=cut;b.recompute_for_validation=lambda context:calls.append(('compute',context))
        b.verify_magsafe=lambda context:calls.append(('verify',context)) or {}
        def copy(source):
            calls.append(('copy',source.role));return body(source.role)
        def boolean(target,tool,operation):
            self.assertEqual(operation,'difference')
            pair=(target.role,tool.role)
            if pair==('before','after'):
                target.role='removed';target.faces.count=0 if defect=='no_cut' else 6
            elif target.role in ('ring','alignment') and tool.role=='removed':
                target.faces.count=1 if defect=='missing' else 0
            elif pair==('removed','ring'):target.role='partial';target.faces.count=6
            elif pair==('partial','alignment'):target.faces.count=1 if defect=='extra' else 0
            elif pair==('after','before'):target.faces.count=1 if defect=='added' else 0
            else:self.fail(pair)
            return True
        manager=types.SimpleNamespace(copy=copy,booleanOperation=boolean)
        with patch.object(SCRIPT.adsk.fusion,'TemporaryBRepManager',types.SimpleNamespace(get=lambda:manager),create=True), \
             patch.object(SCRIPT.adsk.fusion,'BooleanTypes',types.SimpleNamespace(DifferenceBooleanType='difference'),create=True):
            SCRIPT.Builder.add_magsafe(b)
        return calls

    def test_creation_compares_bodies_before_after_and_both_exact_pocket_masks(self):
        calls=self.creation_contract()
        self.assertEqual(sum(k=='cut' for k,v in calls),2)
        self.assertLess(next(i for i,(k,v) in enumerate(calls) if k=='copy'),next(i for i,(k,v) in enumerate(calls) if k=='cut'))
        self.assertEqual(calls[-1][0],'verify')

    def test_absent_incomplete_extra_removal_or_added_material_cannot_claim_success(self):
        for defect in ('no_cut','missing','extra','added'):
            with self.subTest(defect=defect),self.assertRaises(RuntimeError):self.creation_contract(defect)


class MagSafeScope(unittest.TestCase):
    def test_v4_magsafe_operations_and_export_are_exact(self):
        fixtures=Path(__file__).parent/'fixtures'
        v4=json.loads((fixtures/'v4_camera_scope.json').read_text())
        src=(SCRIPT.HERE/'FusionIPhone16Case.py').read_text();tree=ast.parse(src)
        cls=next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Builder')
        methods={n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
        h=lambda s:hashlib.sha256(s.encode()).hexdigest()
        for name,digest in v4['builder_methods'].items():
            if 'mag_safe' in name or 'magsafe' in name:
                with self.subTest(method=name):
                    self.assertEqual(h(ast.get_source_segment(src,methods[name])),digest)
        run=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='run')
        self.assertEqual(h(ast.get_source_segment(src,run)),v4['run_sha'])
        build=methods['build'];calls=[n.value.func.attr for n in build.body if isinstance(n,ast.Expr)
            and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Attribute)]
        self.assertLess(calls.index('add_camera_openings'),calls.index('add_magsafe'))
        self.assertLess(calls.index('verify_built_open_cutouts'),calls.index('add_magsafe'))


if __name__=='__main__':unittest.main()
