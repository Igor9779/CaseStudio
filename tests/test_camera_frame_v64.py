"""V6.4 analytical checks and a topology adapter. No Autodesk kernel is loaded."""
import base64
from collections import Counter
import json
import math
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Obj
import unittest
from unittest.mock import Mock, patch
import zlib

import numpy as np

from test_sketch_constraints import SCRIPT, P3
from tools import analyze_camera_frame_v64 as audit


NATIVE_DIR = audit.ROOT/'FusionIPhone16CaseV64'
MODULE = SCRIPT.importlib.util.spec_from_file_location('v64_test', NATIVE_DIR/'FusionIPhone16CaseV64.py')
native = SCRIPT.importlib.util.module_from_spec(MODULE)
MODULE.loader.exec_module(native)
s = native.s


class ExperimentalFrameGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.drawing = json.loads((audit.ROOT/'FusionIPhone16Case'/'drawing_data.json').read_text())
        cls.profile,cls.report = native.profile_inputs(cls.drawing)

    def test_occlusion_bounds_cover_actual_generated_control_rings(self):
        measured = self.report['measured']
        p,n,h = (np.asarray(self.profile[k]) for k in ('base','normals','crest'))
        poles = audit.subdivide(audit.cubics(np.column_stack((p,h))))
        outer = audit.subdivide(audit.cubics(p+s.FLANGE*n))
        radius = audit.flash_support_bound(poles[:,:,:2],outer)
        depths = poles[:,:,2].max(axis=1)+s.VALIDATED_SHIFT+s.SECTION_TOLERANCE
        worst = float((radius-audit.phone.flash_radii(depths)[2]-audit.v6.FLASH_MARGIN).min())
        self.assertAlmostEqual(worst,measured['flash_full_azimuth_lower_bound_mm'])
        self.assertGreater(worst,.10)
        self.assertTrue(all(self.report['mandatory_geometry'].values()))
        self.assertGreater(measured['lateral_wall_to_largest_contour_mm'],.60)
        self.assertGreater(measured['magsafe_ring_to_largest_contour_mm'],7.)
        self.assertGreater(measured['plateau_margin_mm'],.10)
        self.assertGreater(measured['lens_projection_margin_inside_support_hull_mm'],1.)
        self.assertTrue(measured['connected_shell'])
        self.assertEqual(measured['boundary_mesh_euler_characteristic'],0)

    def test_spline_has_matching_position_first_and_second_derivatives(self):
        p,n,h = (self.profile[k] for k in ('base','normals','crest'))
        for ring in s.frame_rings(p,n,h,.4,1.):
            q = audit.cubics(ring)
            nxt = np.roll(q,-1,axis=0)
            np.testing.assert_allclose(q[:,3],nxt[:,0],atol=1e-12)
            np.testing.assert_allclose(q[:,3]-q[:,2],nxt[:,1]-nxt[:,0],atol=1e-12)
            np.testing.assert_allclose(q[:,3]-2*q[:,2]+q[:,1],nxt[:,2]-2*nxt[:,1]+nxt[:,0],atol=1e-12)
            patches = s.spline_patches(ring,native.PATCH_SPANS)
            for (poles,knots),(following,_) in zip(patches,patches[1:]+patches[:1]):
                self.assertEqual(poles[-1],following[0])
                self.assertEqual(len(knots),len(poles)+4)

    def test_retention_and_material_stack_have_positive_spacings(self):
        g = self.report['measured']
        self.assertGreaterEqual(g['minimum_radial_wall_mm'],.60)
        self.assertLessEqual(g['maximum_radial_wall_top_mm'],.80)
        self.assertGreaterEqual(g['minimum_interlock_mm'],.19)
        self.assertAlmostEqual(g['groove_axial_mm']-g['retained_axial_mm'],.05)
        self.assertAlmostEqual(g['groove_radial_mm'],.25)
        self.assertAlmostEqual(g['minimum_glass_to_frame_mm'],.17)
        self.assertAlmostEqual(g['no_extra_adhesive_magsafe_glass_gap_mm'],.05)
        self.assertEqual(self.report['materials_mm']['leather'],.50)
        self.assertEqual(self.report['materials_mm']['lining'],.25)

    def test_keepout_2_violation_volume_and_location_are_auditable(self):
        rf = self.report['keepout_2']
        self.assertEqual(rf['status'],'violated_advisory_only')
        self.assertTrue(rf['uniform_dielectric_thickness_required_by_apple'])
        self.assertFalse(rf['uniform_dielectric_thickness_passed'])
        self.assertFalse(rf['material_rf_properties_confirmed'])
        shape = rf['grid']['shape_dyx']
        for name,item in rf['changes'].items():
            with self.subTest(change=name):
                bits = base64.b64decode(item['voxel_occupancy_zlib_base64'])
                voxels = np.unpackbits(np.frombuffer(zlib.decompress(bits),dtype=np.uint8))
                mask = voxels[:math.prod(shape)].reshape(shape)
                self.assertAlmostEqual(item['volume_mm3'],mask.sum()*math.prod(rf['voxel_step_mm']))
                self.assertTrue(all(a<b for a,b in item['bounds_mm']))
                self.assertEqual(np.count_nonzero(mask.any(axis=(1,2))),len(item['section_bounds']))
        self.assertGreater(rf['changes']['dielectric_removed_without_replacement']['volume_mm3'],10.)
        self.assertGreater(rf['changes']['additional_dielectric_outside_original_stack']['volume_mm3'],2.)

    def test_changed_cad_geometry_cannot_reuse_a_valid_audit(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            here = root/'entry'
            here.mkdir()
            parent = root/'analysis'
            parent.mkdir()
            report = 'V6_4_experimental_geometry.json'
            (parent/report).write_bytes((audit.ROOT/'analysis'/report).read_bytes())
            profile = json.loads((NATIVE_DIR/'frame_profile_v64.json').read_text())
            profile['base'][0][0] += .03
            (here/'frame_profile_v64.json').write_text(json.dumps(profile))
            with patch.object(native,'ROOT',root),patch.object(native,'HERE',here):
                with self.assertRaisesRegex(RuntimeError,'Regenerate'):
                    native.profile_inputs(self.drawing)


class BodyDefinition:
    """Record oriented shared edges and closed face loops."""
    def __init__(self):
        self.edges = []
        self.faces = []
        face_defs = Obj(add=self.add_face)
        shell_defs = Obj(add=lambda:Obj(faceDefinitions=face_defs))
        self.lumpDefinitions = Obj(add=lambda:Obj(shellDefinitions=shell_defs))
        self.outcomeInfo = ''

    def add_face(self, surface, reverse):
        edges = []
        self.faces.append((surface,reverse,edges))
        return Obj(loopDefinitions=Obj(add=lambda:Obj(
            bRepCoEdgeDefinitions=Obj(add=lambda edge,direction:edges.append((edge,direction)) or True))))

    def createVertexDefinition(self, p):
        return p

    def createEdgeDefinitionByCurve(self, a, b, curve):
        key = len(self.edges)
        self.edges.append((a,b,curve))
        return key

    def createBody(self):
        return Obj(isSolid=True,volume=1,lumps=Obj(count=1))


class ExperimentalNativeContract(unittest.TestCase):
    def test_run_names_document_and_two_child_components_with_read_only_root(self):
        class ReadOnlyRoot(Obj):
            @property
            def name(self):
                return 'Read-only root'

            @name.setter
            def name(self, value):
                raise RuntimeError('3 : root component name cannot be changed')

        document = Obj(name='')
        children = []

        def add_occurrence(_):
            child = Obj(name='')
            children.append(child)
            return Obj(component=child)

        root = ReadOnlyRoot(attributes=Mock(), occurrences=Obj(addNewComponent=add_occurrence))
        design = Obj(rootComponent=root, fusionUnitsManager=Obj(), userParameters=Mock(),
                     unitsManager=Obj(isValidExpression=lambda *_:True))
        app = Obj(activeProduct=design, documents=Obj(add=lambda _:document),
                  userInterface=Mock(), activeViewport=Mock(), version='offline')
        builder = Mock(body=Obj())
        builder.verify.return_value = {}
        builder.sweep.return_value = []

        with (
            TemporaryDirectory() as tmp,
            patch.object(native,'ROOT',Path(tmp)),
            patch.object(native,'profile_inputs',return_value=({}, {'keepout_2':{}})),
            patch.object(native,'ExperimentalBuilder',return_value=builder) as make_builder,
            patch.object(native,'export_parts',return_value=[]),
            patch.object(native.original,'vi',side_effect=lambda expression:expression),
            patch.multiple(native.core,create=True,Application=Obj(get=lambda:app),
                           DocumentTypes=Obj(FusionDesignDocumentType=1),Matrix3D=Obj(create=object)),
            patch.multiple(native.fusion,create=True,Design=Obj(cast=lambda product:product),
                           DesignTypes=Obj(ParametricDesignType=1),
                           DistanceUnits=Obj(MillimeterDistanceUnits=1)),
        ):
            native.run(None)
            failures = list(Path(tmp).glob('exports/*/FAILED.txt'))
            self.assertFalse(failures, failures[0].read_text() if failures else '')
            self.assertEqual(len(list(Path(tmp).glob('exports/*/validation.json'))),1)

        self.assertEqual(document.name,'iPhone_16_Leather_MagSafe_V6_4_Experimental')
        self.assertEqual([child.name for child in children],['TPU_Case','Camera_Frame'])
        self.assertIsNot(children[0],children[1])
        self.assertIs(make_builder.call_args.args[1],children[0])
        self.assertIs(make_builder.call_args.args[2],children[1])
        builder.build.assert_called_once_with()

    def test_topology_reuses_oppositely_oriented_edges_at_every_face(self):
        profile = json.loads((NATIVE_DIR/'frame_profile_v64.json').read_text())
        p,n,h = (profile[k] for k in ('base','normals','crest'))
        scenarios = (
            (s.frame_rings(p,n,h,.4,1.),False,108),
            ([s.section_ring(p,n,s.SEAT,d) for d in (1.4,.4)],True,14),
        )
        for rings,planar,count in scenarios:
            definition = BodyDefinition()
            make = Obj(create=lambda *a:a)
            with (
                patch.multiple(native.core,create=True,Point3D=Obj(create=P3),
                               Vector3D=make,Line3D=make,Plane=make,NurbsSurface=make,
                               NurbsSurfaceProperties=Obj(OpenNurbsSurface=1),
                               NurbsCurve3D=Obj(createNonRational=lambda *a:a)),
                patch.object(native.fusion,'BRepBodyDefinition',Obj(create=lambda:definition),create=True),
            ):
                native.swept_brep(rings,'offline topology',planar)
            use = Counter(edge for _,_,entries in definition.faces for edge,_ in entries)
            orientations = Counter((edge,direction) for _,_,entries in definition.faces for edge,direction in entries)
            self.assertEqual(len(definition.faces),count)
            self.assertEqual(set(use.values()),{2})
            self.assertEqual(set(orientations.values()),{1})
            for _,_,entries in definition.faces:
                chain = [definition.edges[i][0:2][::-1] if flip else definition.edges[i][0:2]
                         for i,flip in entries]
                self.assertTrue(all(b is c for (_,b),(c,_) in zip(chain,chain[1:]+chain[:1])))

    def test_live_flash_masks_enclose_both_optical_meridians(self):
        values = {'phoneThickness-flashBaseToFront':.10,'cameraClearance':.60,
                  'flashTransitionH':1.85,'flashTransitionV':2.05}
        angles = dict(flashInnerH=96.,flashInnerV=112.,flashConeAngle=157.)
        fake = Obj(mm=values.__getitem__,evaluate_live=lambda k,_:math.radians(angles[k]),
                   temporary_aperture_frustum=lambda *args:args)
        for _,_,deep,shallow,rdeep,rshallow in native.ExperimentalBuilder.flash_masks(fake,.4,3.68,.025):
            depth = (-deep-shallow)/2
            optical = native.original.specs.flash_optical_radius(depth+.125)+.60
            self.assertGreaterEqual((rdeep+rshallow)/2+1e-10,optical)

    def test_exports_keep_assembly_and_both_independent_print_parts(self):
        calls = []
        def method(extension):
            return lambda *args: calls.append((extension,args)) or Obj()
        manager = Obj(createFusionArchiveExportOptions=method('.f3d'),createSTEPExportOptions=method('.step'),
                      createC3MFExportOptions=method('.3mf'),createSTLExportOptions=method('.stl'),
                      execute=lambda _:True)
        root,case,frame = object(),object(),object()
        builder = Obj(body=case,frame_component=Obj(bRepBodies=Obj(item=lambda _:frame)))
        names = native.export_parts(Obj(exportManager=manager),root,builder,Path('exports'))
        self.assertEqual(Counter(Path(name).suffix for name in names),{'.f3d':1,'.step':1,'.3mf':2,'.stl':2})
        for ext,args in calls:
            if ext in ('.step','.f3d'):
                self.assertIs(args[1],root)
            else:
                self.assertIn(args[0],(case,frame))


if __name__=='__main__':
    unittest.main()
