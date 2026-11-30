"""Sweep/validation regression adapter; no Autodesk VCS or BRep execution.

The box fixture represents the documented envelope independently of the script's
expected() helper. Fault injection keeps real size errors detectable and exercises
restoration after trial, assignment and restoration failures.
"""
import json
import math
from pathlib import Path
import re
import tempfile
import types
import unittest

from test_sketch_constraints import SCRIPT,Units,Parameters,Parameter,Collection,P3,DATA,Timeline,resolve,modify_parameters

SCRIPT.adsk.fusion.FeatureHealthStates=types.SimpleNamespace(HealthyFeatureHealthState=0)
SCRIPT.adsk.fusion.PointContainment=types.SimpleNamespace(PointOutsidePointContainment=2)


class CachedUnits(Units):
    def __init__(self,defs):
        self.cached={};self.calls=[]
        super().__init__(defs)
        self.native_baseline=dict(self.params)
    def evaluateExpression(self,expr,unit):
        self.calls.append(expr)
        key=(expr,unit)
        if key not in self.cached:self.cached[key]=super().evaluateExpression(expr,unit)
        return self.cached[key]


class StaleDerivedParameter(Parameter):
    @property
    def value(self):
        # The supplied log did not record .value. Test BOTH possible stale paths:
        # named-expression evaluation and an unused derived parameter's readback.
        if self.name in ('caseWidth','caseHeight','caseDepth'):
            return self.units.native_baseline[self.name]/10
        return super().value


class StaleParameters(Parameters):
    def itemByName(self,name):return StaleDerivedParameter(self.units,name) if name in self.units.expressions else None
    def __iter__(self):return (StaleDerivedParameter(self.units,name) for name,_,_,_ in self.units.defs)


class Envelope:
    isSolid=True
    volume=10
    lumps=types.SimpleNamespace(count=1)
    def __init__(self,units):self.u=units;self.trial_extra=0;self.restored_extra=0;self.force_extra=0
    @property
    def preciseBoundingBox(self):
        p=self.u.params
        offset=p['fitClearance']+p['wallThickness']
        extra=self.force_extra
        if math.isclose(p['wallThickness'],1.8):extra+=self.trial_extra
        if getattr(self.u,'restored',False):extra+=self.restored_extra
        # Construct the true synthetic solid extent independently of specs.expected.
        return types.SimpleNamespace(minPoint=P3(-offset/10,-offset/10,-(p['backThickness']+p['rearAirGap'])/10),
            maxPoint=P3((p['phoneWidth']+offset+extra)/10,(p['phoneHeight']+offset+extra)/10,
                        (p['phoneThickness']+p['frontGlassGap']+p['lipHeight'])/10))
    def pointContainment(self,p):return 2


def fixture(log=None,cache=False):
    u=(CachedUnits if cache else Units)(SCRIPT.specs.PARAMETERS)
    parameters=(StaleParameters if cache else Parameters)(u)
    body=Envelope(u)
    design=types.SimpleNamespace(unitsManager=u,userParameters=parameters,computeAll=lambda:True,
                                 timeline=Timeline(),findEntityByToken=resolve,modifyParameters=modify_parameters)
    comp=types.SimpleNamespace(bRepBodies=Collection([body]))
    b=SCRIPT.Builder(design,comp,DATA,log)
    b.body=body
    # This envelope fixture tests orchestration and live expression evaluation.
    # Transient Booleans need a different adapter (test_open_cutouts), or Fusion.
    b.check_solid_box=lambda label,bounds,solid,context: dict(label=label,offline_stub=True)
    b.verify_camera_opening=lambda context: dict(offline_stub=True)
    b.verify_magsafe=lambda context: dict(offline_stub=True)
    return b,u,body


class SweepRegression(unittest.TestCase):
    def test_stale_alias_does_not_freeze_trial_expectations(self):
        b,u,body=fixture(cache=True)
        old=b.d.unitsManager.evaluateExpression('caseWidth','mm')*10
        self.assertAlmostEqual(old,74.23)
        b.d.userParameters.itemByName('wallThickness').expression='1.80 mm'
        self.assertAlmostEqual(b.d.unitsManager.evaluateExpression('caseWidth','mm')*10,74.23)
        report=b.verify()
        self.assertEqual(SCRIPT.BBOX_TOLERANCE_MM,.03)
        for actual,wanted in zip(report['expected_bbox_mm'],[75.83,151.84,10.01]):
            self.assertAlmostEqual(actual,wanted)
        self.assertAlmostEqual(report['parameter_snapshot']['caseWidth']['native_value_internal']*10,74.23)
        self.assertAlmostEqual(report['parameter_snapshot']['caseWidth']['value_mm'],75.83)
        self.assertTrue(all(not(set(re.findall(r'\b[A-Za-z_][A-Za-z_0-9]*\b',expr)) & set(u.expressions))
                            for expr in u.calls[2:]))

    def test_double_clearance_is_still_rejected(self):
        b,u,body=fixture()
        body.force_extra=.60
        with self.assertRaisesRegex(RuntimeError,'Bounding box mismatch'):
            b.verify()

    def test_all_steps_use_current_values_and_restore_original_formulas(self):
        with tempfile.TemporaryDirectory() as tmp:
            log=SCRIPT.DiagnosticLog(Path(tmp)/'diagnostics.jsonl')
            b,u,body=fixture(log,cache=True)
            b.d.userParameters.itemByName('wallThickness').expression='fitClearance * 5'
            baseline=b.verify()
            result=b.sweep(baseline_report=baseline)
            self.assertEqual(len(result),12)
            self.assertEqual(b.d.userParameters.itemByName('wallThickness').expression,'fitClearance * 5')
            b.check_restored(baseline,b.verify())
            self.assertTrue(all(e['restoration_ok'] for e in b.sweep_results))
            self.assertAlmostEqual(result[0]['bbox_mm'][0],75.83)
            events=[json.loads(row) for row in log.path.read_text().splitlines()]
            applied=[r for r in events if r['event']=='parameter_trial_applied']
            restored=[r for r in events if r['event']=='parameter_restored']
            self.assertEqual((len(applied),len(restored)),(12,12))
            self.assertAlmostEqual(applied[0]['parameters']['wallThickness']['value_mm'],1.8)
            self.assertAlmostEqual(applied[0]['expected_bbox_mm'][0],75.83)
            self.assertAlmostEqual(restored[0]['actual_bbox_mm'][0],75.23)
            saved=json.loads((Path(tmp)/'sweep_results.json').read_text())
            self.assertTrue(all(e['status']=='passed_and_restored' for e in saved))

    def test_trial_exception_restores_model_and_preserves_original_error(self):
        b,u,body=fixture()
        baseline=b.verify();body.trial_extra=.60
        with self.assertRaisesRegex(RuntimeError,'Bounding box mismatch'):
            b.sweep(baseline_report=baseline)
        self.assertEqual(b.sweep_results[0]['status'],'trial_failed')
        self.assertTrue(b.sweep_results[0]['restoration_ok'])
        b.check_restored(baseline,b.verify())

    def test_restored_geometry_is_revalidated(self):
        b,u,body=fixture()
        baseline=b.verify();body.restored_extra=.10
        def on_set(name,expr):
            if name=='wallThickness' and expr=='1.00 mm':u.restored=True
        u.on_set=on_set
        with self.assertRaisesRegex(RuntimeError,'could not restore the baseline'):
            b.sweep(baseline_report=baseline)
        self.assertFalse(b.sweep_results[0]['restoration_ok'])
        self.assertIn('Bounding box mismatch',b.sweep_results[0]['restoration_error'])

    def test_trial_and_restoration_errors_are_both_retained(self):
        b,u,body=fixture()
        baseline=b.verify();body.trial_extra=.60
        def on_set(name,expr):
            if name=='wallThickness' and expr=='1.00 mm':u.restored=True
        u.on_set=on_set
        b.d.computeAll=lambda:not getattr(u,'restored',False)
        with self.assertRaisesRegex(RuntimeError,'restoration ALSO failed') as caught:
            b.sweep(baseline_report=baseline)
        self.assertIn('Bounding box mismatch',str(caught.exception))
        self.assertIn('Fusion computeAll failed',str(caught.exception))
        self.assertFalse(b.sweep_results[0]['restoration_ok'])

    def test_assignment_failure_still_restores_and_reports_it(self):
        b,u,body=fixture()
        baseline=b.verify()
        def on_set(name,expr):
            if name=='wallThickness' and expr=='1.80 mm':raise RuntimeError('trial assignment rejected')
        u.on_set=on_set
        with self.assertRaisesRegex(RuntimeError,'trial assignment rejected'):
            b.sweep(baseline_report=baseline)
        self.assertTrue(b.sweep_results[0]['restoration_ok'])
        b.check_restored(baseline,b.verify())

    def test_report_write_failure_does_not_mask_trial_error(self):
        b,u,body=fixture()
        baseline=b.verify();body.trial_extra=.60
        def fail_write():raise OSError('injected report write failure')
        b.save_sweep_results=fail_write
        with self.assertRaisesRegex(RuntimeError,'Bounding box mismatch'):
            b.sweep(baseline_report=baseline)
        self.assertTrue(b.sweep_results[0]['restoration_ok'])
        self.assertIn('report write failure',b.sweep_results[0]['report_write_error'])


if __name__=='__main__':unittest.main(verbosity=2)
