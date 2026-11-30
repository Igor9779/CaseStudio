"""Constraint-graph regression tests; not an implementation of Fusion's VCS/BRep.

The small adapter checks linear DOF ownership, creation-time coincident-point
reuse, shared endpoints, parameter propagation, and diagnostic error context.
It intentionally does not simulate spline solving, offsets, fillets or solids.
"""
import ast
import importlib.util
import json
import math
from pathlib import Path
import re
import sys
import tempfile
import types
import unittest

ROOT = Path(__file__).resolve().parents[1]
ENTITIES = {}


def register(entity):
    entity.entityToken='test-entity-'+str(len(ENTITIES)+1)
    entity.isValid=True
    ENTITIES[entity.entityToken]=entity
    return entity


def resolve(token):
    return [ENTITIES[token]] if token in ENTITIES else []


class Timeline:
    count=100
    markerPosition=100
    def moveToEnd(self):self.markerPosition=self.count;return True


class P3:
    def __init__(self,x,y,z=0): self.x,self.y,self.z=x,y,z
    def distanceTo(self,p): return math.sqrt((self.x-p.x)**2+(self.y-p.y)**2+(self.z-p.z)**2)


class Collection(list):
    @property
    def count(self): return len(self)
    def item(self,i): return self[i]


class Units:
    def __init__(self,defs): self.defs=defs; self.reset()
    def evaluate(self,expression):
        source=re.sub(r'(\d+(?:\.\d+)?)\s*deg\b',r'(\1*pi/180)',expression)
        source=re.sub(r'([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*cm\b',r'(\1*10)',source)
        source=re.sub(r'(?<=\d)\s*rad\b','',source)
        source=re.sub(r'(?<=\d)\s*mm\b','',source).replace(';',',')
        return eval(source,{'__builtins__':{},'tan':math.tan,'sin':math.sin,'cos':math.cos,
                            'asin':math.asin,'atan':math.atan,'sqrt':math.sqrt,
                            'min':min,'max':max,'pi':math.pi},self.params)
    def reset(self,**overrides):
        self.params={}
        self.expressions={name:overrides.get(name,expr) for name,expr,_,_ in self.defs}
        for name,expr,_,_ in self.defs:
            self.params[name]=self.evaluate(self.expressions[name])
    def evaluateExpression(self,expr,unit):
        result=self.evaluate(expr)
        return result if unit in ('deg','rad','') else result/10
    def isValidExpression(self,expr,unit):
        try: self.evaluate(expr); return True
        except Exception: return False


class Parameter:
    def __init__(self,units,name):self.units,self.name=units,name
    @property
    def unit(self):return next(unit for name,_,unit,_ in self.units.defs if name==self.name)
    @property
    def expression(self):return self.units.expressions[self.name]
    @expression.setter
    def expression(self,expression):
        if hasattr(self.units,'on_set'):self.units.on_set(self.name,expression)
        overrides=dict(self.units.expressions,**{self.name:expression})
        self.units.reset(**overrides)
    @property
    def value(self):
        value=self.units.params[self.name]
        return value if self.unit in ('deg','rad','') else value/10


class Parameters:
    def __init__(self,units):self.units=units
    def itemByName(self,name):return Parameter(self.units,name) if name in self.units.expressions else None
    def __iter__(self):return (Parameter(self.units,name) for name,_,_,_ in self.units.defs)


def modify_parameters(parameters,values):
    for p,expr in zip(parameters,values):p.expression=expr
    return True


class SP:
    isReference=False
    isValid=True
    def __init__(self,p):
        self.sources={'x':lambda:p.x,'y':lambda:p.y}
        self.locked=set()
    @property
    def geometry(self): return P3(self.sources['x'](),self.sources['y']())
    @property
    def isFixed(self): return getattr(self,'_fixed',False)
    @isFixed.setter
    def isFixed(self,value):
        self._fixed=value
        if value:self.locked={'x','y'}
    @property
    def isFullyConstrained(self): return self.locked=={'x','y'}
    def bind(self,axis,source):
        if axis in self.locked:raise RuntimeError('duplicate independent constraint on '+axis)
        self.sources[axis]=source
        self.locked.add(axis)


class Points(Collection):
    def add(self,p):
        # Deliberately model creation-time reuse: making a point directly on a
        # constrained endpoint/origin would cause a duplicate DOF assignment.
        for old in self:
            if old.geometry.distanceTo(p)<1e-7:return old
        new=register(SP(p)); self.append(new); return new


class Dim:
    isDriving=True
    def __init__(self,expr,on_change=lambda expr:None):
        self.parameter=self; self._expr=expr; self.on_change=on_change
        register(self)
    @property
    def expression(self):return self._expr
    @expression.setter
    def expression(self,expr):self._expr=expr; self.on_change(expr)
    @property
    def value(self):return self.units.evaluateExpression(self.expression,'mm')
    @property
    def dependencyParameters(self):
        names=set(re.findall(r'\b[A-Za-z_][A-Za-z_0-9]*\b',self.expression))
        return [Parameter(self.units,name) for name in sorted(names) if name in self.units.expressions]


class Dimensions(Collection):
    def __init__(self,units):super().__init__();self.units=units
    def addDistanceDimension(self,a,p,orientation,text,isDriving=True):
        assert isDriving
        axis=orientation
        initial=getattr(p.geometry,axis)-getattr(a.geometry,axis)
        assert initial>0,'Unsigned distance must begin on its intended branch'
        dim=Dim(str(initial*10)+' mm')
        dim.units=self.units
        p.bind(axis,lambda:getattr(a.geometry,axis)+self.units.evaluateExpression(dim.expression,'mm'))
        self.append(dim);return dim
    def addRadialDimension(self,c,text):
        dim=Dim(str(c.initial_radius*10)+' mm')
        dim.units=self.units
        c.radius=lambda:self.units.evaluateExpression(dim.expression,'mm')
        if hasattr(c,'center_driven_by_endpoints_and_radius'):
            c.center_driven_by_endpoints_and_radius()
        self.append(dim);return dim


class Constraints(Collection):
    def addHorizontal(self,line):
        return self.addHorizontalPoints(*line.points)
    def addVertical(self,line):
        return self.addVerticalPoints(*line.points)
    def addHorizontalPoints(self,a,p):
        p.bind('y',lambda:a.geometry.y)
        result=types.SimpleNamespace(objectType='HorizontalPointsConstraint');self.append(result);return result
    def addVerticalPoints(self,a,p):
        p.bind('x',lambda:a.geometry.x)
        result=types.SimpleNamespace(objectType='VerticalPointsConstraint');self.append(result);return result
    def createOffsetInput(self,curves,offset):return types.SimpleNamespace(curves=curves,offset=offset)
    def addOffset2(self,inp):
        self.offset=inp
        return types.SimpleNamespace(childCurves=[types.SimpleNamespace(isConstruction=False)])


class Arc:
    """Five-DOF circular-arc adapter, not Autodesk's constraint solver."""
    def __init__(self,start,middle,end,points):
        a,b,c=start.geometry,middle,end.geometry
        cross=(b.x-a.x)*(c.y-b.y)-(b.y-a.y)*(c.x-b.x)
        self.startSketchPoint,self.endSketchPoint=(start,end) if cross>0 else (end,start)
        d=2*(a.x*(b.y-c.y)+b.x*(c.y-a.y)+c.x*(a.y-b.y))
        ux=((a.x*a.x+a.y*a.y)*(b.y-c.y)+(b.x*b.x+b.y*b.y)*(c.y-a.y)+(c.x*c.x+c.y*c.y)*(a.y-b.y))/d
        uy=((a.x*a.x+a.y*a.y)*(c.x-b.x)+(b.x*b.x+b.y*b.y)*(a.x-c.x)+(c.x*c.x+c.y*c.y)*(b.x-a.x))/d
        self.initial_radius=math.hypot(a.x-ux,a.y-uy);self.radius=lambda:self.initial_radius
        center=register(SP(P3(ux,uy)));points.append(center);self.centerSketchPoint=center
        center.sources={'x':lambda:self.center().x,'y':lambda:self.center().y}
        self.isConstruction=False
    def center(self):
        a,b=self.startSketchPoint.geometry,self.endSketchPoint.geometry
        dx,dy=b.x-a.x,b.y-a.y;length=math.hypot(dx,dy)
        height=math.sqrt(max(0,self.radius()**2-length*length/4))
        return P3((a.x+b.x)/2-dy*height/length,(a.y+b.y)/2+dx*height/length)
    def center_driven_by_endpoints_and_radius(self):self.centerSketchPoint.locked={'x','y'}
    @property
    def geometry(self):
        arc=self
        class Evaluator:
            def getParameterExtents(self):return True,0.0,1.0
            def getPointsAtParameters(self,parameters):
                center=arc.center();a,b=arc.startSketchPoint.geometry,arc.endSketchPoint.geometry
                start=math.atan2(a.y-center.y,a.x-center.x)
                sweep=(math.atan2(b.y-center.y,b.x-center.x)-start)%(2*math.pi)
                return True,[P3(center.x+arc.radius()*math.cos(start+t*sweep),center.y+arc.radius()*math.sin(start+t*sweep)) for t in parameters]
        return types.SimpleNamespace(radius=self.radius(),evaluator=Evaluator())


class Curves:
    def __init__(self):self.created=[]
    def __iter__(self):return iter(self.created)
    @property
    def count(self):return len(self.created)
    def addByThreePoints(self,start,middle,end):
        result=register(Arc(start,middle,end,self.native_points));self.created.append(result);return result
    def addByTwoPoints(self,a,b):
        result=register(types.SimpleNamespace(points=[a,b],startSketchPoint=a,endSketchPoint=b,isConstruction=False))
        self.created.append(result);return result
    def add(self,ps,degree):
        assert len(ps)==4 and degree==3
        assert all(p.isFullyConstrained for p in ps)
        result=register(types.SimpleNamespace(points=ps,controlPoints=ps,degree=3,isConstruction=False))
        self.created.append(result);return result
    def addByCenterRadius(self,center,r):
        assert center.isFullyConstrained
        class Circle:
            initial_radius=r
            centerSketchPoint=center
            radius=lambda self:r
            @property
            def geometry(self):return types.SimpleNamespace(radius=self.radius())
        result=register(Circle());self.created.append(result);return result


class Plane:
    def __init__(self,xd,yd):self.xDirection,self.yDirection=xd,yd


class Sketch:
    healthState=0
    def __init__(self,plane,units):
        self.name='';self.isComputeDeferred=False
        self.xDirection,self.yDirection=plane.xDirection,plane.yDirection
        self.sketchPoints=Points()
        origin=self.sketchPoints.add(P3(0,0));origin.isFixed=True
        self.sketchDimensions=Dimensions(units);self.geometricConstraints=Constraints()
        self.lines,self.splines,self.circles=Curves(),Curves(),Curves()
        self.arcs=Curves();self.arcs.native_points=self.sketchPoints
        self.sketchCurves=types.SimpleNamespace(sketchLines=self.lines,sketchControlPointSplines=self.splines,sketchCircles=self.circles,sketchArcs=self.arcs)
        self.profiles=types.SimpleNamespace(count=1)
        register(self)
    def compute(self):return True
    @property
    def isFullyConstrained(self):return all(p.isFullyConstrained for p in self.sketchPoints)


class Sketches(Collection):
    def __init__(self,units):super().__init__();self.units=units
    def add(self,plane):
        sk=Sketch(plane,self.units);self.append(sk);return sk


def load_script():
    adsk=types.ModuleType('adsk');core=types.ModuleType('adsk.core');fusion=types.ModuleType('adsk.fusion')
    core.Point3D=types.SimpleNamespace(create=P3)
    core.ValueInput=types.SimpleNamespace(createByString=lambda expr:expr)
    fusion.DimensionOrientations=types.SimpleNamespace(HorizontalDimensionOrientation='x',VerticalDimensionOrientation='y')
    fusion.SplineDegrees=types.SimpleNamespace(SplineDegreeThree=3)
    adsk.core,adsk.fusion=core,fusion
    sys.modules.update({'adsk':adsk,'adsk.core':core,'adsk.fusion':fusion})
    spec=importlib.util.spec_from_file_location('case_under_test',ROOT/'FusionIPhone16Case/FusionIPhone16Case.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
    return mod


SCRIPT=load_script()
DATA=json.loads((ROOT/'FusionIPhone16Case/drawing_data.json').read_text())
FITTING_CUTOUT_METHODS = {
    'u_notch','button_notch','button_group_notch','usb_notch','notch_definitions','notch_sides',
    'check_cutout_layout','check_original_access_envelopes','wall_box','verify_open_cutouts','button',
}
FITTING_PARAMETERS = {
    'buttonCutoutExtraClearance','bottomCutoutExtraClearance','openCutoutTransitionLength',
    'openCutoutButtonLipHeight','openCutoutControlLipHeight','openCutoutBottomLipHeight',
    'openCutoutBottomUsableLipHeight','leftOpeningLow','leftOpeningHigh','bottomOpeningHalfWidth',
}
THIN_SHELL_PARAMETER_CHANGES = {
    'wallThickness','backThickness','magSafePocketDepth','controlFlare','flashOpeningR',
    'cameraClearance','plateauEnvelopeR',
}
THIN_SHELL_ADDITIONS = {'controlOpeningMinFlare'}

def builder(log=None):
    units=Units(SCRIPT.specs.PARAMETERS)
    xy=Plane(P3(1,0,0),P3(0,1,0));yz=Plane(P3(0,1,0),P3(0,0,1));xz=Plane(P3(1,0,0),P3(0,0,1))
    component=types.SimpleNamespace(sketches=Sketches(units),xYConstructionPlane=xy,yZConstructionPlane=yz,xZConstructionPlane=xz)
    design=types.SimpleNamespace(unitsManager=units,userParameters=Parameters(units),
                                 findEntityByToken=resolve,timeline=Timeline(),computeAll=lambda:True,
                                 modifyParameters=modify_parameters)
    class Harness(SCRIPT.Builder):
        # Exercise every real sketch-building route while explicitly omitting
        # native BRep operations. This test makes no native geometry claim.
        def extrude(self,*args,**kwargs):pass
        def add_opening_blend(self,*args):pass
        def fillet_at_z(self,*args,**kwargs):pass
        # Native Boolean verification has separate contract tests.
        def verify_camera_opening(self,context):return dict(offline_stub=True)
        def revolve_aperture(self,*args):pass
        def require_one_optical_body(self,*args):pass
        def finish(self,state,count=None):
            sketch = state.sketch
            if sketch.name in ('12 Camera meridian 1','13 Camera meridian 2','17 Flash frustum meridian'):
                boundary = [c for c in sketch.lines if not c.isConstruction]+list(sketch.splines.created)
                axis = boundary[0]
                def x(p):
                    return state.basis[0][0]*p.geometry.x+state.basis[1][0]*p.geometry.y
                ref = x(axis.points[0])
                sections = []
                for sign in (1,-1) if count==2 else (1,):
                    entities = [axis]+[c for c in boundary[1:] if any(sign*(x(p)-ref)>1e-7 for p in c.points)]
                    loop = types.SimpleNamespace(profileCurves=Collection(
                        types.SimpleNamespace(sketchEntity=c) for c in entities))
                    sections.append(types.SimpleNamespace(profileLoops=Collection([loop])))
                sketch.profiles = Collection(sections)
            return super().finish(state,count)
        def add_magsafe(self):self.mag_safe_sketches()
        def verify_magsafe(self,context):return dict(offline_stub=True)
        def verify_built_open_cutouts(self,layout):pass
        def verify_housing_wall_sections(self):pass
        def axis_plane(self,base,*args):return base
    return Harness(design,component,DATA,log),units


class Regression(unittest.TestCase):
    def test_symbolic_keys_and_equal_value_independence(self):
        key=SCRIPT.coordinates.coordinate_key
        self.assertEqual(key(' phoneWidth - (0.0 mm) '),key('phoneWidth'))
        self.assertEqual(key('(0.04/17.4)*cornerRadius'),key('(2/870)*cornerRadius'))
        self.assertNotEqual(key('phoneThickness'),key('7.81 mm'))
        with self.assertRaises(ValueError):key('phoneWidth*phoneHeight')

    def test_zero_ordinates_aliases_and_parameter_change(self):
        b,u=builder();s=b.sketch('Zero and aliases')
        origin=b.xy(s,'0 mm','0 mm')
        self.assertIsNot(origin,s[0].sketchPoints[0])
        self.assertTrue(origin.isFullyConstrained)
        p=b.xy(s,'phoneThickness','0 mm')
        before=len(s[0].sketchDimensions)
        self.assertIs(p,b.xy(s,'phoneThickness-(0.0 mm)','0.00 mm'))
        self.assertEqual(before,len(s[0].sketchDimensions))
        constant=b.xy(s,'7.81 mm','0 mm')
        self.assertIsNot(p,constant)
        u.reset(phoneThickness='8.00 mm')
        b.verify_coordinates(s)
        self.assertAlmostEqual(p.geometry.x,.8)
        self.assertAlmostEqual(constant.geometry.x,.781)

    def test_every_sketch_route_and_bezier_coordinates_survive_sweeps(self):
        b,u=builder();b.build()
        self.assertEqual(len(b.states),28)
        outlines=[s for s in b.states if hasattr(s.sketch.geometricConstraints,'offset')]
        self.assertEqual(len(outlines),3)
        self.assertEqual([s.sketch.geometricConstraints.offset.offset for s in outlines],
                         ['fitClearance+wallThickness','fitClearance','fitClearance-retentionInset'])
        for overrides in [{},{'phoneWidth':'72 mm','phoneHeight':'148 mm','cornerRadius':'17.5 mm'},
                          {'fitClearance':'.4 mm','wallThickness':'1.8 mm','retentionInset':'.8 mm'}]:
            u.reset(**overrides)
            for s in b.states:
                self.assertFalse(s.sketch.isComputeDeferred)
                self.assertTrue(all(p.isFullyConstrained for p in s.sketch.sketchPoints))
                b.verify_coordinates(s)
            w,h,r=[u.params[k] for k in ['phoneWidth','phoneHeight','cornerRadius']]
            transforms=[lambda a,c:(w-a,c),lambda a,c:(w-c,h-a),lambda a,c:(a,h-c),lambda a,c:(c,a)]
            expected=[[transform(a*r/17.4,c*r/17.4) for a,c in segment]
                      for transform in transforms for segment in DATA['bezier_segments_mm']]
            for s in outlines:
                self.assertEqual(len(s.sketch.splines.created),28)
                for curve,points in zip(s.sketch.splines.created,expected):
                    for p,(x,y) in zip(curve.points,points):
                        self.assertAlmostEqual(p.geometry.x*10,x,places=9)
                        self.assertAlmostEqual(p.geometry.y*10,y,places=9)

    def test_failure_log_identifies_exact_constraint_and_point(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'diagnostics.jsonl'
            b,u=builder(SCRIPT.DiagnosticLog(path));s=b.sketch('Failing sketch')
            b.coordinate_datum(s,'x','3 mm');b.coordinate_datum(s,'y','4 mm')
            def fail(*args):raise RuntimeError('injected VCS_SKETCH_OVER_CONSTRAINTS')
            s.sketch.geometricConstraints.addHorizontalPoints=fail
            with self.assertRaisesRegex(RuntimeError,'point Y: addHorizontalPoints'):
                b.xy(s,'3 mm','4 mm',label='Bezier control test')
            failed=[json.loads(row) for row in path.read_text().splitlines() if json.loads(row)['event']=='operation_failed'][-1]
            self.assertEqual(failed['sketch'],'Failing sketch')
            self.assertEqual(failed['label'],'Bezier control test')
            self.assertEqual(failed['x_expression'],'3 mm')
            self.assertEqual(failed['y_expression'],'4 mm')
            self.assertIn('point_before',failed)

    def test_reversed_and_swapped_sketch_axes(self):
        b,u=builder()
        for plane,axes,expected in [
            (Plane(P3(0,-1,0),P3(0,0,1)),('y','z'),(-14.764,.39)),
            (Plane(P3(0,0,-1),P3(0,1,0)),('y','z'),(-.39,14.764)),
        ]:
            s=b.sketch('Reversed axes',plane,axes)
            p=b.xy(s,'147.64 mm','3.90 mm')
            b.verify_coordinates(s)
            self.assertAlmostEqual(p.geometry.x,expected[0])
            self.assertAlmostEqual(p.geometry.y,expected[1])


if __name__=='__main__':unittest.main(verbosity=2)
