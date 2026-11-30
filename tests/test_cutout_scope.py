"""Scope checks against backed-up OPEN_CUTOUTS 1.1.0, not a Fusion solver."""
import ast
import hashlib
import json
from pathlib import Path
import unittest

from test_sketch_constraints import (
    SCRIPT, FITTING_CUTOUT_METHODS, FITTING_PARAMETERS, THIN_SHELL_ADDITIONS,
    THIN_SHELL_PARAMETER_CHANGES,
)


ROOT = Path(__file__).resolve().parents[1]
BASELINE = json.loads((Path(__file__).parent/'fixtures/open_cutouts110_invariants.json').read_text())
V4 = json.loads((Path(__file__).parent/'fixtures/v4_camera_scope.json').read_text())


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class CutoutScope(unittest.TestCase):
    def test_parameter_architecture_verification_sweep_and_exports_are_unchanged(self):
        source = (ROOT/'FusionIPhone16Case/FusionIPhone16Case.py').read_text()
        tree = ast.parse(source)
        builder = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Builder')
        methods = {n.name:n for n in builder.body if isinstance(n,ast.FunctionDef)}
        for name,expected in BASELINE['builder_methods'].items():
            if name in FITTING_CUTOUT_METHODS or name in ('expected_dimensions','verify'):continue
            with self.subTest(method=name):
                self.assertEqual(digest(ast.get_source_segment(source,methods[name])),expected)
        top = {n.name:n for n in tree.body if isinstance(n,(ast.ClassDef,ast.FunctionDef))}
        for name,expected in BASELINE['top_level'].items():
            with self.subTest(top_level=name):
                self.assertEqual(digest(ast.get_source_segment(source,top[name])),expected)
        self.assertTrue(SCRIPT.RUN_PARAMETER_SWEEP and SCRIPT.EXPORT_ON_SUCCESS)
        self.assertEqual(SCRIPT.COORDINATE_TOLERANCE_CM,1e-6)
        self.assertEqual(SCRIPT.BBOX_TOLERANCE_MM,.03)

    def test_all_original_parameter_definitions_are_unchanged(self):
        parameters = {name:(expression,unit,comment) for name,expression,unit,comment in SCRIPT.specs.PARAMETERS}
        for name,expression,unit,comment in BASELINE['original_parameters']:
            if name in THIN_SHELL_PARAMETER_CHANGES:continue
            with self.subTest(parameter=name):
                self.assertEqual(parameters[name],(expression,unit,comment))
        original = [p[0] for p in BASELINE['original_parameters']]
        self.assertEqual([p[0] for p in SCRIPT.specs.PARAMETERS if p[0] in original],original)
        self.assertEqual({name for name in parameters if not name.startswith(('cameraFrame','rearMic'))}-set(original),
                         {'buttonGroupLow','buttonGroupHigh','bottomOpeningLow','bottomOpeningHigh',
                          'cameraDiameter','cameraGlassProtrusion','plateauProtrusion','cameraOpeningR','flashInnerDepth','flashOpeningInnerR',
                          'magSafeOuterDiameter','magSafeInnerDiameter','magSafeInsertThickness','magSafePocketDepth',
                          'magSafeAlignmentWidth','magSafeAlignmentLength','magSafeAlignmentRadius','magSafeAlignmentGap',
                          'magSafeAlignmentCenterOffset','magSafeCenterX','magSafeCenterY'} | FITTING_PARAMETERS | THIN_SHELL_ADDITIONS)

    def test_housing_and_reference_build_steps_are_unchanged(self):
        tree = ast.parse((ROOT/'FusionIPhone16Case/FusionIPhone16Case.py').read_text())
        builder = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Builder')
        build = next(n for n in builder.body if isinstance(n,ast.FunctionDef) and n.name=='build')
        actual = [digest(ast.dump(n,include_attributes=False)) for n in build.body]
        for block,expected in BASELINE['build_blocks'].items():
            if block=='prefix':expected=expected[1:-6]  # Local opening preflight and later camera Cut.
            if block=='camera_control':continue  # The left opening now uses a single shared profile.
            starts = [i for i in range(len(actual)-len(expected)+1) if actual[i:i+len(expected)]==expected]
            with self.subTest(block=block):
                self.assertEqual(len(starts),1)
                if block=='prefix':self.assertEqual(starts,[2])
                if block=='reference':self.assertEqual(starts,[len(actual)-len(expected)])

        protected = [digest(ast.dump(n,include_attributes=False)) for n in build.body
                     if not any(isinstance(a,ast.Attribute) and a.attr in
                                ('check_camera_layout','add_camera_openings') for a in ast.walk(n))]
        self.assertEqual(protected,V4['build_without_camera'])

    def test_all_31_original_offline_tests_are_retained(self):
        self.assertEqual(sum(map(len,BASELINE['original_test_methods'].values())),31)
        for filename,names in BASELINE['original_test_methods'].items():
            tree = ast.parse((ROOT/'tests'/filename).read_text())
            current = {n.name for n in ast.walk(tree) if isinstance(n,ast.FunctionDef) and n.name.startswith('test_')}
            self.assertTrue(set(names)<=current,(filename,set(names)-current))

    def test_v4_source_preserves_unrelated_operations_parameters_and_checks(self):
        source = (SCRIPT.HERE/'FusionIPhone16Case.py').read_text()
        tree = ast.parse(source)
        cls = next(n for n in tree.body if isinstance(n,ast.ClassDef) and n.name=='Builder')
        methods = {n.name:n for n in cls.body if isinstance(n,ast.FunctionDef)}
        for name,expected in V4['builder_methods'].items():
            with self.subTest(method=name):
                self.assertEqual(digest(ast.get_source_segment(source,methods[name])),expected)
        self.assertFalse(set(methods)&set(V4['retired_methods']))
        self.assertFalse(any(n.startswith('cameraGuard') for n,_,_,_ in SCRIPT.specs.PARAMETERS))

        source = (SCRIPT.HERE/'specs.py').read_text()
        parameters = next(n.value for n in ast.parse(source).body if isinstance(n,ast.Assign)
                          and n.targets[0].id=='PARAMETERS')
        names = V4['protected_parameter_names']
        preserved = [ast.get_source_segment(source,row) for row in parameters.elts
                     if ast.literal_eval(row.elts[0]) in names]
        self.assertEqual(digest('\n'.join(preserved)),V4['protected_parameter_source_sha'])

        class WithoutMicrophoneProbe(ast.NodeTransformer):
            def visit_List(self,node):
                node.elts = [v for v in node.elts if not (isinstance(v,ast.Tuple) and v.elts
                    and isinstance(v.elts[0],ast.Constant) and v.elts[0].value=='rear mic')]
                return self.generic_visit(node)

        verify = WithoutMicrophoneProbe().visit(methods['verify'])
        self.assertEqual(digest(ast.dump(verify,include_attributes=False)),V4['verify_without_camera'])


if __name__=='__main__':
    unittest.main()
