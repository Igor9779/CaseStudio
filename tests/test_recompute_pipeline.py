"""Current-entity reads, strict coordinate failures and restoration (offline only)."""
import json
from pathlib import Path
import tempfile
import types
import unittest

from test_sketch_constraints import SCRIPT,builder,Collection,P3,ENTITIES
from test_parameter_sweep import Envelope


def populated(log=None):
    b,u=builder(log)
    b.build()
    body=Envelope(u)
    b.c.bRepBodies=Collection([body]);b.body=body
    b.check_solid_box=lambda label,bounds,solid,context: dict(label=label,offline_stub=True)
    return b,u


class StalePoint:
    isValid=True
    isFixed=False
    isReference=False
    isFullyConstrained=True
    def __init__(self,actual):
        self.entityToken=actual.entityToken
        g=actual.geometry
        self.geometry=P3(g.x,g.y,g.z)


class RecomputeRegression(unittest.TestCase):
    def test_token_result_must_preserve_original_api_type(self):
        class TypedEntity:
            entityToken='generic-base-cast-test'
            isValid=True
            @staticmethod
            def cast(entity):return entity if isinstance(entity,TypedEntity) else None
        b,u=builder()
        original,current=TypedEntity(),TypedEntity()
        b.d.findEntityByToken=lambda token:[current]
        b.remember(original)
        self.assertIs(b.fresh(original),current)
        b.d.findEntityByToken=lambda token:[types.SimpleNamespace(isValid=True)]
        with self.assertRaisesRegex(RuntimeError,'different API type'):
            b.fresh(original)

    def test_valid_but_stale_wrapper_is_reacquired_by_token(self):
        with tempfile.TemporaryDirectory() as folder:
            log=SCRIPT.DiagnosticLog(Path(folder)/'diagnostics.jsonl')
            b,u=populated(log)
            state=b.states[0]
            p,x,y,label=state.points[0]
            stale=StalePoint(p);b.remember(stale)
            state.points[0]=(stale,x,y,label)
            u.reset(phoneWidth='72 mm')
            self.assertAlmostEqual(stale.geometry.x*10,54.23)
            report=b.verify(context='stale wrapper test')
            self.assertAlmostEqual(state.points[0][0].geometry.x*10,54.60)
            self.assertAlmostEqual(report['measured_bbox_mm'][0],74.60)
            records=[json.loads(row) for row in log.path.read_text().splitlines()]
            refresh=[r for r in records if r['event']=='point_reference_refreshed']
            self.assertEqual(refresh[0]['sketch'],'01 Outer housing profile')
            self.assertAlmostEqual(refresh[0]['cached']['position_mm'][0],54.23)
            self.assertAlmostEqual(refresh[0]['current']['position_mm'][0],54.60)

    def test_real_frozen_geometry_fails_at_original_tolerance(self):
        with tempfile.TemporaryDirectory() as folder:
            log=SCRIPT.DiagnosticLog(Path(folder)/'diagnostics.jsonl')
            b,u=populated(log)
            state=b.states[0];p,_,_,_=state.points[0]
            frozen=p.geometry.x
            u.reset(phoneWidth='72 mm')
            p.sources['x']=lambda:frozen
            step=dict(step=3,parameter='phoneWidth',expression='72.00 mm',phase='trial')
            with self.assertRaisesRegex(RuntimeError,'coordinate mismatch'):
                b.verify(context='sweep 3: phoneWidth',sweep_step=step)
            report=json.loads((Path(folder)/'coordinate_failures.json').read_text())[-1]
            self.assertEqual(report['sweep']['step'],3)
            self.assertAlmostEqual(report['actual_mm'][0],54.23)
            self.assertAlmostEqual(report['expected_mm'][0],54.60)
            self.assertAlmostEqual(report['delta_mm'][0],-.37)
            self.assertAlmostEqual(report['deviation_mm'],.37)
            self.assertAlmostEqual(report['tolerance_mm'],.00001,places=15)
            self.assertAlmostEqual(report['parameters']['phoneWidth']['value_mm'],72)
            self.assertAlmostEqual(report['parameters']['cornerRadius']['value_mm'],17.4)
            self.assertAlmostEqual(report['x_datum']['native_dimension_value_mm'],254.6)
            self.assertEqual(report['x_datum']['dependency_parameters'],['cornerRadius','phoneWidth'])
            self.assertAlmostEqual(report['bbox']['actual_mm'][0],74.6)

    def test_recompute_barrier_finishes_before_coordinate_reads(self):
        b,u=populated();calls=[]
        b.d.timeline.markerPosition=0
        for state in b.states:state.sketch.isComputeDeferred=True
        def compute():
            self.assertEqual(b.d.timeline.markerPosition,b.d.timeline.count)
            self.assertTrue(all(not s.sketch.isComputeDeferred for s in b.states))
            calls.append('compute_all')
            return True
        b.d.computeAll=compute
        original=b.verify_coordinates
        def coordinates(*args,**kwargs):
            self.assertTrue(calls)
            calls.append('coordinates')
            return original(*args,**kwargs)
        b.verify_coordinates=coordinates
        b.verify(context='barrier test')
        self.assertEqual(calls[0],'compute_all')
        self.assertEqual(calls.count('coordinates'),len(b.states))

    def test_coordinate_failure_during_sweep_restores_all_dependencies(self):
        b,u=populated();baseline=b.verify()
        p=b.states[0].points[0][0]
        original_source=p.sources['x'];frozen=p.geometry.x
        def on_set(name,expression):
            if name=='phoneWidth':
                p.sources['x']=(lambda:frozen) if expression=='72.00 mm' else original_source
        u.on_set=on_set
        with self.assertRaisesRegex(RuntimeError,'coordinate mismatch'):
            b.sweep(baseline_report=baseline)
        self.assertEqual(len(b.sweep_results),3)
        self.assertEqual(b.sweep_results[-1]['parameter'],'phoneWidth')
        self.assertTrue(b.sweep_results[-1]['restoration_ok'])
        b.check_restored(baseline,b.verify())

    def test_missing_token_is_not_replaced_by_cached_geometry(self):
        b,u=populated()
        p=b.states[0].points[0][0]
        actual=ENTITIES.pop(p.entityToken)
        try:
            with self.assertRaisesRegex(RuntimeError,'Cannot resolve one valid current entity'):
                b.verify()
        finally:ENTITIES[p.entityToken]=actual

    def test_native_parameter_transaction_rejection_restores_baseline(self):
        b,u=populated();baseline=b.verify()
        original=b.d.modifyParameters
        calls=[]
        def modify(parameters,values):
            calls.append((parameters[0].name,values[0]))
            if values[0]=='72.00 mm':return False
            return original(parameters,values)
        b.d.modifyParameters=modify
        with self.assertRaisesRegex(RuntimeError,'modifyParameters rejected'):
            b.sweep(baseline_report=baseline)
        self.assertIn(('phoneWidth','72.00 mm'),calls)
        self.assertEqual(calls[-1],('phoneWidth','71.63 mm'))
        self.assertTrue(b.sweep_results[-1]['restoration_ok'])
        b.check_restored(baseline,b.verify())


if __name__=='__main__':unittest.main(verbosity=2)
