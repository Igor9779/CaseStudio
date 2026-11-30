"""Fusion script: new, native, parametric TPU fitting prototype.

Run ONLY inside Autodesk Fusion (Design workspace -> Scripts and Add-Ins).
Uses cm internally, mm in every dimensional expression. Read README_RU.md.
Does not claim to be an exact Apple solid or a production-qualified case.
"""
from pathlib import Path
from datetime import datetime
import importlib.util
import json
import math
import re
import traceback

import adsk.core
import adsk.fusion

HERE = Path(__file__).resolve().parent
module_spec = importlib.util.spec_from_file_location('iphone16_case_specs', HERE/'specs.py')
specs = importlib.util.module_from_spec(module_spec)
module_spec.loader.exec_module(specs)
coordinates_spec = importlib.util.spec_from_file_location('iphone16_sketch_coordinates', HERE/'sketch_coordinates.py')
coordinates = importlib.util.module_from_spec(coordinates_spec)
coordinates_spec.loader.exec_module(coordinates)
EXPORT_ON_SUCCESS = True
# A successful native run can optionally exercise updates and restore the originals.
RUN_PARAMETER_SWEEP = True
MODEL_NAME = 'iPhone_16_TPU_MagSafe_V5_1'
COORDINATE_TOLERANCE_CM = 1e-6  # 0.00001 mm; not a change to the fitting clearance.
BBOX_TOLERANCE_MM = .03  # Unchanged geometric acceptance threshold.
CAMERA_PROFILE_TOLERANCE_MM = .008
CAMERA_MIN_WEB_MM = .60
CHECK_INSET_MM = .01  # Keep validation boxes off coincident analytic surfaces.
CHECK_VOLUME_TOLERANCE_MM3 = 1e-5
MAGSAFE_MIN_REAR_SKIN_MM = .35
BUTTONS = [('Action','actionY','3.45 mm',True),
           ('Volume up','volumeUpY','5.60 mm',True),
           ('Volume down','volumeDownY','5.60 mm',True),
           ('Side button','sideButtonY','8.85 mm',False)]
BUTTON_GROUP_NAME = 'Action and Volume'
LEFT_OPENING_NAME = 'Side Button and Camera Control'
BOTTOM_OPENING_NAME = 'USB-C and acoustics'


def vi(expression):
    return adsk.core.ValueInput.createByString(expression)


def point(x, y, z=0):
    return adsk.core.Point3D.create(x, y, z)


def objects(items):
    result = adsk.core.ObjectCollection.create()
    for item in items:
        result.add(item)
    return result


class DiagnosticLog:
    def __init__(self, path):
        self.path = Path(path)

    def emit(self, event, **fields):
        entry = dict(time=datetime.now().isoformat(timespec='milliseconds'), event=event, **fields)
        # Open/flush each record: a failing native solver must leave its last
        # attempted operation on disk. Logging errors must not be swallowed.
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(entry, ensure_ascii=False, default=str)+'\n')
            stream.flush()


class SketchState:
    def __init__(self, sketch, anchor, basis):
        self.sketch, self.anchor, self.basis = sketch, anchor, basis
        self.cache, self.datums = {}, {'x': {}, 'y': {}}
        self.datum_bindings = {'x': {}, 'y': {}}
        self.points, self.radii = [], []
        self.beziers = []
        self.serial = 0

    def __getitem__(self, index):
        # Existing feature builders access their sketch as state[0].
        if index == 0:
            return self.sketch
        raise IndexError(index)


class Builder:
    def __init__(self, design, component, data, diagnostic_log=None):
        self.d, self.c, self.data = design, component, data
        self.features, self.sketches = [], []
        self.body = None
        self.states = []
        self.diagnostic_log = diagnostic_log
        self.sweep_results = []
        self._entity_refs = {}
        self.coordinate_failures = []

    def remember(self, entity):
        # Store the token when the object is created, while the wrapper is valid.
        # Tokens are used to resolve entities, never compared to establish identity.
        self._entity_refs[id(entity)] = (entity,entity.entityToken)
        return entity

    def fresh(self, entity, memo=None):
        record = self._entity_refs.get(id(entity))
        if record is None:
            self.remember(entity)
            record = self._entity_refs[id(entity)]
        token = record[1]
        if memo is not None and token in memo:
            return memo[token]
        found = list(self.d.findEntityByToken(token))
        if len(found) != 1 or not found[0].isValid:
            raise RuntimeError(f'Cannot resolve one valid current entity for token: {token}; matches={len(found)}')
        current = found[0]
        # findEntityByToken is declared to return Base[]. Require the original
        # API type before reading geometry from the resolved entity.
        cast = getattr(type(entity),'cast',None)
        if cast is not None:
            current = cast(current)
            if current is None:
                raise RuntimeError('Resolved entity has a different API type: '+token)
        self._entity_refs[id(current)] = (current,token)
        if memo is not None:
            memo[token] = current
        return current

    def refresh_state(self, state, context, memo):
        state.sketch = self.fresh(state.sketch,memo)
        state.anchor = self.fresh(state.anchor,memo)
        refreshed = []
        for p,x,y,label in state.points:
            cached = self.snapshot(p)
            current = self.fresh(p,memo)
            live = self.snapshot(current)
            a,b = cached.get('position_mm'),live.get('position_mm')
            if a is not None and b is not None and math.dist(a,b)>10*COORDINATE_TOLERANCE_CM:
                self.log('point_reference_refreshed',context=context,sketch=state.sketch.name,label=label,
                         cached=cached,current=live)
            refreshed.append((current,x,y,label))
        state.points = refreshed
        state.cache = {key:self.fresh(p,memo) for key,p in state.cache.items()}
        for axis in ('x','y'):
            state.datums[axis] = {key:self.fresh(p,memo) for key,p in state.datums[axis].items()}
            for binding in state.datum_bindings[axis].values():
                for name in ('point','line','dimension'):
                    binding[name] = self.fresh(binding[name],memo)
        state.radii = [(self.fresh(c,memo),r,self.fresh(p,memo)) for c,r,p in state.radii]
        state.beziers = [(self.fresh(c,memo),[self.fresh(p,memo) for p in ps],i) for c,ps,i in state.beziers]

    def recompute_for_validation(self, context):
        timeline = self.d.timeline
        self.log('recompute_start',context=context,marker_position=timeline.markerPosition,
                 timeline_count=timeline.count)
        if timeline.markerPosition != timeline.count and not timeline.moveToEnd():
            raise RuntimeError('Cannot move to the end of the timeline before validation')
        if timeline.markerPosition != timeline.count:
            raise RuntimeError('Timeline is not at its end after moveToEnd')
        for state in self.states:
            sk = self.fresh(state.sketch)
            if sk.isComputeDeferred:
                sk.isComputeDeferred = False
                self.log('sketch_compute_resumed',context=context,sketch=sk.name)
        if not self.d.computeAll():
            raise RuntimeError('Fusion computeAll failed')
        memo = {}
        for state in self.states:
            sk = self.fresh(state.sketch,memo)
            # Sketch.compute refreshes constraint-status analysis, NOT the solid
            # solver. Design.computeAll above remains the mandatory full rebuild.
            status_supported = hasattr(sk,'compute')
            if status_supported and not sk.compute():
                raise RuntimeError('Sketch constraint-status analysis failed: '+sk.name)
            self.refresh_state(state,context,memo)
            self.log('sketch_recomputed',context=context,sketch=sk.name,
                     is_compute_deferred=state.sketch.isComputeDeferred,
                     constraint_status_refreshed=status_supported)
        self.sketches = [state.sketch for state in self.states]
        self.features = [self.fresh(feature,memo) for feature in self.features]
        self._entity_refs = {id(entity):(entity,token) for token,entity in memo.items()}
        self.log('recompute_completed',context=context,sketch_count=len(self.states),
                 marker_position=timeline.markerPosition,timeline_count=timeline.count)

    def log(self, event, **fields):
        if self.diagnostic_log:
            self.diagnostic_log.emit(event, **fields)

    @staticmethod
    def snapshot(p):
        result = {}
        for name in ('isValid','isFixed','isReference','isFullyConstrained'):
            try:
                result[name] = getattr(p,name)
            except Exception as exc:
                result[name] = str(exc)
        try:
            g = p.geometry
            result['position_mm'] = [g.x*10,g.y*10,g.z*10]
        except Exception as exc:
            result['position_error'] = str(exc)
        return result

    def operation(self, state, operation, action, p=None, **context):
        sk = state.sketch
        details = dict(sketch=sk.name, operation=operation, **context)
        if p is not None:
            details['point_before'] = self.snapshot(p)
        self.log('operation_start', **details)
        try:
            result = action()
            if result is None or result is False:
                raise RuntimeError('Fusion returned no result')
        except Exception as exc:
            details['error'] = str(exc)
            if p is not None:
                details['point_after'] = self.snapshot(p)
            try:
                details['geometric_constraint_types'] = [c.objectType for c in sk.geometricConstraints]
                details['dimension_expressions'] = [d.parameter.expression for d in sk.sketchDimensions]
            except Exception as snapshot_error:
                details['constraint_snapshot_error'] = str(snapshot_error)
            self.log('operation_failed', **details)
            raise RuntimeError(f"Sketch '{sk.name}', {operation}, {context}: {exc}") from exc
        self.log('operation_ok', sketch=sk.name, operation=operation,
                 point_after=self.snapshot(p) if p is not None else None, **context)
        return result

    @staticmethod
    def internal_unit(unit):
        # All generated user parameters are lengths (mm) or angles (deg).
        # Explicit internal units retain dimensional meaning during substitution.
        if unit in ('mm','cm','m','in','inch','ft','um'):
            return 'cm'
        if unit in ('deg','rad'):
            return 'rad'
        if unit == '':
            return ''
        raise ValueError('Unsupported user parameter unit: '+unit)

    def evaluate_live(self, expression, unit='mm', definitions=None, memo=None, stack=()):
        """Resolve CURRENT parameter expressions before using Fusion's parser.

        Never ask evaluateExpression to resolve a bare parameter name. That path
        returned the baseline caseWidth/caseHeight during the supplied sweep run.
        No persistent numeric cache is kept across parameter edits or restores.
        Native feature expressions and user parameters themselves are untouched.
        """
        memo = {} if memo is None else memo
        def replace(match):
            name = match.group(0)
            if definitions is not None:
                definition = definitions.get(name)
                if definition is None:
                    return name
                source, parameter_unit = definition['expression'], definition['unit']
            else:
                p = self.d.userParameters.itemByName(name)
                if p is None:
                    return name
                source, parameter_unit = p.expression, p.unit
            if name in stack:
                raise ValueError('Cyclic parameter expression: '+' -> '.join(stack+(name,)))
            if name not in memo:
                memo[name] = self.evaluate_live(source,parameter_unit,definitions,memo,stack+(name,))
            return f'({memo[name]:.17g} {self.internal_unit(parameter_unit)})'
        expanded = re.sub(r'\b[A-Za-z_][A-Za-z_0-9]*\b',replace,expression)
        if not self.d.unitsManager.isValidExpression(expanded,unit):
            raise ValueError(f'Invalid expression: {expression}; expanded: {expanded}')
        value = self.d.unitsManager.evaluateExpression(expanded,unit)
        if not math.isfinite(value):
            raise ValueError('Non-finite expression result: '+expression)
        return value

    def value(self, expression):
        return self.evaluate_live(expression)

    def mm(self, expression):
        return 10*self.value(expression)

    def parameter_snapshot(self):
        # Read definitions once for a coherent validation step. Native .value is
        # recorded independently so stale named evaluations can be diagnosed.
        definitions = {p.name:dict(expression=p.expression,unit=p.unit,native_value_internal=p.value)
                       for p in self.d.userParameters}
        memo = {}
        for name,record in definitions.items():
            record['resolved_value_internal'] = self.evaluate_live(name,record['unit'],definitions,memo)
            if self.internal_unit(record['unit']) == 'cm':
                record['value_mm'] = 10*record['resolved_value_internal']
        return definitions

    def expected_dimensions(self, parameters):
        # Same contract as specs.py. Recompute from the current base parameters;
        # never replace the baseline dimensions or widen the acceptance tolerance.
        p = {name:parameters[name]['value_mm'] for name in specs.DEFAULTS}
        contract = specs.expected(p)
        expected = [contract['width'],contract['height'],contract['depth']]
        declared = [parameters[name]['value_mm'] for name in ('caseWidth','caseHeight','caseDepth')]
        if max(abs(a-b) for a,b in zip(expected,declared)) > 10*COORDINATE_TOLERANCE_CM:
            raise RuntimeError(f'Derived dimension formulas differ from the case contract: {declared} vs {expected}')
        return expected

    def sketch(self, name, plane=None, axes=('x','y')):
        self.log('sketch_start',sketch=name,logical_axes=axes)
        sk = self.c.sketches.add(plane or self.c.xYConstructionPlane)
        sk.name = name
        # Dimension/constraint creation needs a live solver. Do not defer compute
        # while establishing coordinate references or constructing dependent curves.
        sk.isComputeDeferred = False
        # Positive coordinate dimensions from this fixed reference avoid relying on
        # Fusion's signed-distance convention for points to the left of the origin.
        anchor = sk.sketchPoints.add(point(-20, -20))  # -200 mm
        anchor.isFixed = True
        self.sketches.append(sk)
        # A sketch's axes can reverse on origin planes. Store the mapping from
        # logical model axes to the actual sketch basis instead of mirroring ports.
        basis = []
        for direction in (sk.xDirection,sk.yDirection):
            basis.append(tuple(getattr(direction,a) for a in axes))
        if any(abs(sum(abs(v) for v in row)-1)>1e-6 for row in basis):
            raise RuntimeError('Unexpected non-orthogonal sketch basis')
        state = SketchState(sk, anchor, basis)
        self.remember(sk)
        self.remember(anchor)
        self.states.append(state)
        self.log('sketch_created', sketch=name, basis=basis, anchor=self.snapshot(anchor), compute_deferred=False)
        return state

    def seed_point(self, state, label, **context):
        # Create away from axes, real geometry and previously created points.
        # Moving a point with driving constraints does not invoke UI snapping.
        # Only temporary solver coordinates change; final dimensions are untouched.
        while True:
            state.serial += 1
            n = state.serial
            seed = point(-15+n*.000137, -15.4+n*.000193)
            if all(seed.distanceTo(p.geometry)>1e-5 for p in state.sketch.sketchPoints):
                break
        p = self.operation(state, 'SketchPoints.add(staging)',
                           lambda: state.sketch.sketchPoints.add(seed), label=label,
                           staging_position_mm=[seed.x*10,seed.y*10], **context)
        if p.isFixed or p.isReference or p.isFullyConstrained:
            raise RuntimeError(f"{state.sketch.name}: staging point '{label}' unexpectedly constrained: {self.snapshot(p)}")
        return self.remember(p)

    def coordinate_datum(self, state, axis, expression):
        key = coordinates.coordinate_key(expression)
        if key in state.datums[axis]:
            return state.datums[axis][key]
        if self.value(expression) <= -20+COORDINATE_TOLERANCE_CM:
            raise ValueError('Coordinate is outside the -200 mm datum range: '+expression)
        label = f'{axis.upper()}-datum-{len(state.datums[axis])+1}'
        context = dict(label=label, axis=axis, expression=expression)
        p = self.seed_point(state, **context)
        gc = state.sketch.geometricConstraints
        # Drive actual construction curves, so parameter dependencies are attached
        # to sketch geometry rather than only to isolated point-to-point supports.
        line = self.operation(state,'coordinate construction line',
                              lambda: state.sketch.sketchCurves.sketchLines.addByTwoPoints(state.anchor,p),
                              p,**context)
        line.isConstruction = True
        self.remember(line)
        if axis == 'x':
            align = lambda: gc.addHorizontal(line)
            orientation = adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation
        else:
            align = lambda: gc.addVertical(line)
            orientation = adsk.fusion.DimensionOrientations.VerticalDimensionOrientation
        self.operation(state, 'datum alignment', align, p, **context)
        dim = self.operation(state, 'datum '+axis.upper()+' driving dimension',
                             lambda: state.sketch.sketchDimensions.addDistanceDimension(
                                 state.anchor,p,orientation,point(p.geometry.x+.1,p.geometry.y+.1),True),
                             p, **context)
        target = f'({expression}) + 200 mm'
        def assign():
            dim.parameter.expression = target
            return True
        self.operation(state, 'assign datum '+axis.upper()+' expression', assign, p,
                       target_expression=target, **context)
        self.remember(dim)
        state.datum_bindings[axis][key] = dict(point=p,line=line,dimension=dim,
                                              expression=expression,target_expression=target)
        state.datums[axis][key] = p
        return p

    def xy(self, state, x, y, label='point'):
        sk, basis = state.sketch, state.basis
        logical = (x,y)
        def mapped(row):
            for c,e in zip(row,logical):
                if abs(c-1)<1e-6:
                    return e
                if abs(c+1)<1e-6:
                    return f'-({e})'
            raise RuntimeError('Cannot map sketch coordinates')
        x,y = (mapped(row) for row in basis)
        key = (coordinates.coordinate_key(x),coordinates.coordinate_key(y))
        if key in state.cache:
            self.log('point_reused', sketch=sk.name, label=label, x=x, y=y)
            return state.cache[key]
        # One driving dimension per unique symbolic ordinate, not two additional
        # dimensions on every spline/line/circle point. Actual points get exactly
        # two linear alignment constraints to independent coordinate datums.
        x_datum = self.coordinate_datum(state,'x',x)
        y_datum = self.coordinate_datum(state,'y',y)
        context = dict(label=label, x_expression=x, y_expression=y)
        p = self.seed_point(state, **context)
        self.operation(state, 'point X: addVerticalPoints',
                       lambda: sk.geometricConstraints.addVerticalPoints(x_datum,p), p, **context)
        self.operation(state, 'point Y: addHorizontalPoints',
                       lambda: sk.geometricConstraints.addHorizontalPoints(y_datum,p), p, **context)
        state.points.append((p,x,y,label))
        state.cache[key] = p
        return p

    def rect(self, state, x1, y1, x2, y2):
        ps = [self.xy(state,x,y,label=f'rectangle vertex {i+1}')
              for i,(x,y) in enumerate([(x1,y1),(x2,y1),(x2,y2),(x1,y2)])]
        return [self.operation(state,'rectangle edge',
                               lambda a=a,b=b: state[0].sketchCurves.sketchLines.addByTwoPoints(a,b),
                               edge=i+1) for i,(a,b) in enumerate(zip(ps,ps[1:]+ps[:1]))]

    def circle(self, state, x, y, radius):
        center = self.xy(state,x,y,label='circle center')
        c = self.operation(state,'SketchCircles.addByCenterRadius',
                           lambda: state[0].sketchCurves.sketchCircles.addByCenterRadius(center,self.value(radius)),
                           center,radius_expression=radius)
        self.remember(c)
        rd = self.operation(state,'circle radial driving dimension',
                            lambda: state[0].sketchDimensions.addRadialDimension(
                                c,point(center.geometry.x+.2,center.geometry.y+.2)),
                            center,radius_expression=radius)
        def assign():
            rd.parameter.expression = radius
            return True
        self.operation(state,'assign circle radius expression',assign,center,radius_expression=radius)
        state.radii.append((c,radius,center))
        return c

    def datum_diagnostic(self, state, axis, expression):
        binding = state.datum_bindings[axis].get(coordinates.coordinate_key(expression))
        if binding is None:
            return None
        result = dict(axis=axis,expression=expression,target_expression=binding['target_expression'],
                      point=self.snapshot(binding['point']))
        try:
            parameter = binding['dimension'].parameter
            result.update(native_dimension_expression=parameter.expression,
                          native_dimension_value_mm=parameter.value*10,
                          expected_dimension_value_mm=self.mm(binding['target_expression']),
                          construction_line_end=self.snapshot(binding['line'].endSketchPoint))
            result['dependency_parameters'] = [p.name for p in parameter.dependencyParameters]
        except Exception as exc:
            result['diagnostic_error'] = str(exc)
        return result

    def coordinate_failure(self, state, label, x, y, actual, expected,
                           context, parameters, sweep_step, bbox):
        delta = [(a-b)*10 for a,b in zip((actual.x,actual.y,actual.z),(expected.x,expected.y,expected.z))]
        parameters = parameters if parameters is not None else self.parameter_snapshot()
        payload = dict(context=context,sweep=sweep_step,sketch=state.sketch.name,label=label,
                       x_expression=x,y_expression=y,actual_mm=[actual.x*10,actual.y*10,actual.z*10],
                       expected_mm=[expected.x*10,expected.y*10,expected.z*10],delta_mm=delta,
                       deviation_mm=math.sqrt(sum(d*d for d in delta)),
                       tolerance_mm=10*COORDINATE_TOLERANCE_CM,parameters=parameters,bbox=bbox,
                       is_compute_deferred=state.sketch.isComputeDeferred,
                       x_datum=self.datum_diagnostic(state,'x',x),
                       y_datum=self.datum_diagnostic(state,'y',y))
        witnesses = []
        for spline,points,index in state.beziers:
            for i,p in enumerate(points):
                g = p.geometry
                if g.distanceTo(actual)<=COORDINATE_TOLERANCE_CM:
                    try:
                        witness = spline.controlPoints[i].geometry
                        witnesses.append(dict(bezier=index,control=i+1,
                                              native_control_mm=[witness.x*10,witness.y*10,witness.z*10]))
                    except Exception as exc:
                        witnesses.append(dict(bezier=index,control=i+1,error=str(exc)))
        payload['bezier_witnesses'] = witnesses
        self.coordinate_failures.append(payload)
        self.log('coordinate_mismatch',**payload)
        if self.diagnostic_log:
            try:
                path = self.diagnostic_log.path.parent/'coordinate_failures.json'
                path.write_text(json.dumps(self.coordinate_failures,ensure_ascii=False,indent=2),encoding='utf-8')
            except Exception as exc:
                self.log('coordinate_report_write_failed',error=str(exc))
        raise RuntimeError(f'{state.sketch.name}: coordinate mismatch at {label}; '
                           f"context={context}, actual_mm={payload['actual_mm']}, expected_mm={payload['expected_mm']}, "
                           f"deviation_mm={payload['deviation_mm']}; X={x}, Y={y}")

    def verify_coordinates(self, state, context='sketch_build', parameters=None, sweep_step=None, bbox=None):
        for p,x,y,label in state.points:
            expected = point(self.value(x),self.value(y))
            actual = p.geometry
            if actual.distanceTo(expected)>COORDINATE_TOLERANCE_CM:
                self.coordinate_failure(state,label,x,y,actual,expected,context,parameters,sweep_step,bbox)
        for circle,radius,center in state.radii:
            if abs(circle.geometry.radius-self.value(radius))>COORDINATE_TOLERANCE_CM:
                raise RuntimeError(f'{state.sketch.name}: radius mismatch: {radius}')
            if circle.centerSketchPoint.geometry.distanceTo(center.geometry)>COORDINATE_TOLERANCE_CM:
                raise RuntimeError(f'{state.sketch.name}: circle center lost its coordinate dependency')
        for spline,points,index in state.beziers:
            controls = spline.controlPoints
            if spline.degree != adsk.fusion.SplineDegrees.SplineDegreeThree or len(controls) != 4:
                raise RuntimeError(f'{state.sketch.name}: Bezier {index} is not the original four-point cubic')
            for i,(actual,expected) in enumerate(zip(controls,points),1):
                if actual.geometry.distanceTo(expected.geometry)>COORDINATE_TOLERANCE_CM:
                    raise RuntimeError(f'{state.sketch.name}: Bezier {index}, control {i} lost its coordinate dependency')

    def capsule(self, state, x1, y1, x2, y2, radius, vertical):
        # Union of two circles and the connecting rectangle. Selecting ALL sketch
        # profile cells yields precisely the stadium; all geometry stays native.
        self.circle(state, x1, y1, radius)
        self.circle(state, x2, y2, radius)
        if vertical:
            self.rect(state, f'({x1})-({radius})', y1, f'({x2})+({radius})', y2)
        else:
            self.rect(state, x1, f'({y1})-({radius})', x2, f'({y2})+({radius})')

    def opening_spline(self, state, points, label):
        """Use the same four driven poles as the established housing splines."""
        curve = self.operation(state, label, lambda: state.sketch.sketchCurves.sketchControlPointSplines.add(
            points, adsk.fusion.SplineDegrees.SplineDegreeThree))
        self.remember(curve)
        state.beziers.append((curve, points, len(state.beziers)+1))
        return curve

    def opening_line(self, state, start, end):
        return self.operation(state, 'opening section line',
                              lambda: state.sketch.sketchCurves.sketchLines.addByTwoPoints(start, end))

    def wall_opening_profile(self, state, notch):
        """Three cubics per shoulder, with zero slope and curvature at both ends."""
        length = 'openCutoutTransitionLength'
        top = 'caseTop'
        lip = self.notch_lip_top(notch)
        # X increases uniformly in each cubic. Adjacent derivatives in model
        # length units match even though the middle cubic is twice as long.
        segments = (
            (('0','0'),('1/12','0'),('1/6','0'),('1/4','1/12')),
            (('1/4','1/12'),('5/12','1/4'),('7/12','3/4'),('3/4','11/12')),
            (('3/4','11/12'),('5/6','1'),('11/12','1'),('1','1')),
        )
        arms = []
        for boundary, sign in ((notch['low'],1),(notch['high'],-1)):
            arm = []
            for span in segments:
                arm.append([self.xy(state,
                    f'({boundary})+({sign})*(({u})-1)*{length}',
                    f'(1-({z}))*{top}+({z})*({lip})', label='opening shoulder pole') for u,z in span])
            arms.append(arm)
        low, high = [arm[0][0] for arm in arms]
        caps = [self.xy(state, f"({notch[key]}){sign}{length}", 'caseTop+cutoutOverrun',
                        label='opening closure above wall') for key,sign in (('low','-'),('high','+'))]
        for arm in arms:
            for poles in arm:
                self.opening_spline(state, poles, 'opening shoulder G2 spline')
        self.opening_line(state, arms[0][-1][-1], arms[1][-1][-1])
        for start,end in ((low,caps[0]),(caps[0],caps[1]),(caps[1],high)):
            self.opening_line(state, start, end)
        return self.finish(state,1)

    @staticmethod
    def notch_definitions():
        return [
            dict(name=BUTTON_GROUP_NAME,wall='right',along='y',normal='x',outward=1,
                 base='phoneWidth',lip_height='openCutoutButtonLipHeight',low='buttonGroupLow-buttonCutoutExtraClearance',
                 high='buttonGroupHigh+buttonCutoutExtraClearance',depth='cutoutDepth'),
            dict(name=LEFT_OPENING_NAME,wall='left',along='y',normal='x',outward=-1,
                 base='0 mm',lip_height='openCutoutControlLipHeight',low='leftOpeningLow-buttonCutoutExtraClearance',
                 high='leftOpeningHigh+buttonCutoutExtraClearance',
                 depth='max(cutoutDepth;fitClearance+wallThickness+cutoutOverrun+1.5 mm)'),
            dict(name=BOTTOM_OPENING_NAME,wall='bottom',along='x',normal='y',outward=1,
                 base='phoneHeight',lip_height='openCutoutBottomUsableLipHeight',low='phoneWidth/2-bottomOpeningHalfWidth-bottomCutoutExtraClearance',
                 high='phoneWidth/2+bottomOpeningHalfWidth+bottomCutoutExtraClearance',
                 depth='cutoutDepth+openCutoutTransitionLength/2'),
        ]

    @staticmethod
    def notch_outside(notch):
        return f"{notch['base']}+fitClearance+wallThickness+cutoutOverrun"

    @staticmethod
    def notch_lip_top(notch):
        return f"-rearAirGap+{notch['lip_height']}"

    def check_cutout_layout(self, context):
        minimum, overrun, transition, bend = map(self.mm,(
            'minCutoutWeb','cutoutOverrun','openCutoutTransitionLength','innerFillet'))
        eps = CHECK_INSET_MM
        tol = 10*COORDINATE_TOLERANCE_CM
        if min(minimum,overrun,transition,bend) <= 2*eps:
            raise RuntimeError('Opening transition, inner bend, web and overrun must exceed the validation inset')
        if min(self.mm('buttonCutoutExtraClearance'),self.mm('bottomCutoutExtraClearance')) < 0:
            raise RuntimeError('Additional per-side clearance cannot be negative')
        wall,back,outer_fillet = map(self.mm,('wallThickness','backThickness','outerFillet'))
        if wall<minimum-tol or back<minimum-tol:
            raise RuntimeError('Wall or rear panel is thinner than minCutoutWeb')
        if min(wall,back)+bend<=outer_fillet+2*eps:
            raise RuntimeError('Opening bend must clear the existing outside fillet')
        if not 2*eps < self.mm('cutoutRadius') <= self.mm('buttonHalfZ+buttonClearance')+tol:
            raise RuntimeError('cutoutRadius would obstruct the original button capsule keepout')

        floor,top = map(self.mm,('-rearAirGap','caseTop'))
        notches = []
        for definition in self.notch_definitions():
            name,side = definition['name'],definition['wall']
            low,high = map(self.mm,(definition['low'],definition['high']))
            outer,depth,lip = map(self.mm,(self.notch_outside(definition),definition['depth'],self.notch_lip_top(definition)))
            if high-low<2*minimum or not floor+4*eps<lip<top-4*eps:
                raise RuntimeError('Opening has no continuous low lip: '+name)
            if side!='bottom' and lip<=floor+bend+eps:
                raise RuntimeError('Side lip must leave room for the full bend and upright segment: '+name)
            corner = self.mm('fitClearance+wallThickness+cutoutRadius' if side=='bottom' else 'cornerRadius')
            limit = self.mm('phoneWidth' if side=='bottom' else 'phoneHeight')
            start,end = low-transition,high+transition
            if min(start-corner,limit-corner-end)<minimum-tol:
                raise RuntimeError('Opening transition reaches a housing corner: '+name)
            if depth>=min(self.mm('phoneWidth'),self.mm('phoneHeight')):
                raise RuntimeError('Opening depth could reach the opposite wall: '+name)
            notch = dict(definition,low_mm=low,high_mm=high,start_mm=start,end_mm=end,outer_mm=outer,
                         depth_mm=depth,floor_mm=floor,lip_top_mm=lip,transition_mm=transition)
            if side=='bottom':
                fit = self.mm('fitClearance')
                rim = self.mm('fitClearance-retentionInset')
                deepest_rim = min(self.bottom_outline_station(u,rim) for u in (start,end))
                if outer-depth>=self.mm('phoneHeight')+deepest_rim-eps:
                    raise RuntimeError('Bottom shoulder cut does not pass through the rounded retaining rim')
                drift = max(fit-self.bottom_outline_station(u,fit) for u in (low,high))
                if drift>.05+tol:
                    raise RuntimeError('Bottom lip overlaps a plan corner by more than the transverse profile tolerance')
                notch['corner_projection_mm'] = drift
            self.check_original_access_envelopes(notch)
            notches.append(notch)
        self.check_cutout_protected_features(notches,minimum)
        result = dict(notches=notches,minimum_web_mm=minimum,inner_bend_mm=bend,
                      outer_bend_normal_mm=bend+wall,outer_bend_vertical_mm=bend+back)
        self.log('cutout_layout_checked',context=context,**result)
        # Worst first increment of the convex outer bend, with the rear plane down.
        layer = min(.20,bend+back)
        run = (bend+wall)*math.sqrt(1-(1-layer/(bend+back))**2)
        self.log('opening_fdm_diagnostic',context=context,nominal_wall_mm=wall,
                 reference_layer_mm=layer,outer_bend_first_horizontal_run_mm=run,
                 max_longitudinal_grade=max(2*(top-n['lip_top_mm'])/transition for n in notches))
        return result

    def check_original_access_envelopes(self, notch):
        """Keep the entire enlarged functional interval on the low plateau."""
        wall = notch['wall']
        envelopes = []
        if wall == 'bottom':
            envelopes.extend([
                ('usbCenterX-usbWidth/2-bottomCutoutExtraClearance',
                 'usbCenterX+usbWidth/2+bottomCutoutExtraClearance','usbNotchFloor-bottomCutoutExtraClearance'),
                *[(f'phoneWidth-{hi} mm-(0.675 mm+buttonClearance+bottomCutoutExtraClearance)',
                   f'phoneWidth-{lo} mm+(0.675 mm+buttonClearance+bottomCutoutExtraClearance)',
                   'buttonCenterZ-(0.675 mm+buttonClearance+bottomCutoutExtraClearance)')
                  for lo,hi in ((19.75,24.26),(47.37,56.39))],
            ])
        else:
            for _,center,half,right in BUTTONS:
                if right == (wall=='right'):
                    reach = f'({half})+buttonClearance+buttonCutoutExtraClearance'
                    envelopes.append((f'{center}-({reach})',f'{center}+({reach})',
                                      'buttonCenterZ-buttonHalfZ-buttonClearance-buttonCutoutExtraClearance'))
        keepouts = [tuple(map(self.mm,e)) for e in envelopes]

        if wall == 'left':
            # Standard Apple Camera Control keepout (sheet 3, detail E), with
            # R2.20 corners, legacy Y flare and clearance. Use conservative
            # horizontal bands above the phone's rear datum, Z=0.
            center, reach, spring, r = map(self.mm,(
                'controlY','controlHalfY+controlFlare+buttonClearance+buttonCutoutExtraClearance',
                'buttonCenterZ-controlHalfZ+2.20 mm','2.20 mm+buttonClearance+buttonCutoutExtraClearance'))
            z0 = max(0,spring-r)
            for i in range(32):
                low = z0+(spring-z0)*i/32
                high = z0+(spring-z0)*(i+1)/32
                inset = r-math.sqrt(max(0,r*r-(spring-high)**2))
                keepouts.append((center-reach+inset,center+reach-inset,low))
            keepouts.append((center-reach,center+reach,max(z0,spring)))

        tol = 10*COORDINATE_TOLERANCE_CM
        for low,high,z in keepouts:
            if low<notch['low_mm']-tol or high>notch['high_mm']+tol or z<notch['lip_top_mm']-tol:
                raise RuntimeError('Low lip or transition obstructs the functional envelope: '+notch['name'])
        notch['functional_boxes_mm'] = keepouts[:len(envelopes)]
        notch['minimum_clearance_above_lip_mm'] = min(z-notch['lip_top_mm'] for _,_,z in keepouts)

    def check_cutout_protected_features(self, notches, minimum):
        openings = self.camera_opening_geometry()
        apertures = [(name,[x,lo,x,hi],r) for name,(x,lo,hi,r) in
                     (('camera seat',openings['camera']),('flash aperture',openings['flash']))]
        pocket_bounds = self.mag_safe_layout()['bounds_mm']
        bend_start = self.mm('fitClearance-innerFillet')
        tol = 10*COORDINATE_TOLERANCE_CM

        def gap(bounds, core, r):
            a,b,c,d = bounds
            x,y,u,v = core
            return math.hypot(max(0,x-c,a-u),max(0,y-d,b-v))-r

        for notch in notches:
            start,end = notch['start_mm'],notch['end_mm']
            outer = notch['outer_mm']
            edge = self.mm(notch['base'])+bend_start
            bounds = self.notch_box(notch,start,end,edge,outer,0,1)
            bend_bounds = [*bounds[0][:2],*bounds[1][:2]]
            for label,core,r in apertures+[('MagSafe ring',pocket_bounds[0],0),('MagSafe alignment',pocket_bounds[1],0)]:
                if gap(bend_bounds,core,r)<minimum-tol:
                    raise RuntimeError(f"{notch['name']} exterior bend conflicts with {label}")
            # The upper Cut starts above the phone-facing floor. Only the
            # exterior bend can reach the optical apertures in the rear panel.
            if notch['wall']!='bottom':
                inside=self.mm(notch['base']+'-supportInset-cutoutOverrun')
                bounds=self.notch_box(notch,notch['low_mm'],notch['high_mm'],inside,outer,0,1)
                if any(gap([*bounds[0][:2],*bounds[1][:2]],box,0)<minimum-tol for box in pocket_bounds):
                    raise RuntimeError(f"{notch['name']} lip clearance cut conflicts with MagSafe")

    def check_solid_box(self, label, bounds, solid, context):
        """Native Boolean volume test; only a transient box is ever modified.

        Unlike isolated point probes, a full-width, full-depth box detects a roof
        anywhere across the opening, including material in the retaining lip.
        """
        low,high = bounds
        lengths = [b-a for a,b in zip(low,high)]
        if min(lengths) <= 0:
            raise RuntimeError('Invalid cutout validation box: '+label)
        expected = math.prod(lengths) if solid else 0.0
        self.log('cutout_box_start',context=context,label=label,bounds_mm=bounds,expect_solid=solid)
        manager = adsk.fusion.TemporaryBRepManager.get()
        box = adsk.core.OrientedBoundingBox3D.create(
            point(*[(a+b)/20 for a,b in zip(low,high)]),
            adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),
            *[length/10 for length in lengths])
        target = manager.createBox(box)
        if target is None:
            raise RuntimeError('Cannot create temporary validation box: '+label)
        if not manager.booleanOperation(target,self.body,adsk.fusion.BooleanTypes.IntersectionBooleanType):
            raise RuntimeError('Native cutout validation Boolean failed: '+label)
        actual = 0.0 if target.faces.count == 0 else 1000*abs(target.volume)
        if not math.isfinite(actual):
            raise RuntimeError('Non-finite cutout validation volume: '+label)
        result = dict(label=label,bounds_mm=bounds,expect_solid=solid,
                      expected_volume_mm3=expected,actual_volume_mm3=actual,
                      tolerance_mm3=CHECK_VOLUME_TOLERANCE_MM3)
        passed = abs(actual-expected) <= CHECK_VOLUME_TOLERANCE_MM3
        self.log('cutout_box_checked',context=context,passed=passed,**result)
        if not passed:
            raise RuntimeError(f'{label}: '+('missing protective material' if solid else 'obstructed open cutout')+
                               f'; actual={actual} mm^3, expected={expected} mm^3')
        return result

    @staticmethod
    def notch_box(notch, low, high, inner, outer, zlow, zhigh):
        """Box in world coordinates from along-wall and signed outward coordinates."""
        if notch['wall']=='left':
            return [-outer,low,zlow],[-inner,high,zhigh]
        if notch['wall']=='right':
            return [inner,low,zlow],[outer,high,zhigh]
        return [low,inner,zlow],[high,outer,zhigh]

    def bottom_outline_station(self, u, offset):
        """Outward coordinate of the original bottom offset at rear-view X=u."""
        x = min(u,self.mm('phoneWidth')-u)
        reach = self.mm('cornerRadius')
        if x>=reach:
            return offset
        scale = reach/17.4

        def at(poles,t):
            weights = ((1-t)**3,3*t*(1-t)**2,3*t*t*(1-t),t**3)
            a,b = [sum(w*p[k] for w,p in zip(weights,poles))*scale for k in (0,1)]
            da,db = [sum(w*(q[k]-p[k]) for w,p,q in zip(
                ((1-t)**2,2*t*(1-t),t*t),poles,poles[1:])) for k in (0,1)]
            norm = math.hypot(da,db)
            return a-offset*db/norm, -b-offset*da/norm

        for poles in self.data['bezier_segments_mm']:
            if at(poles,1)[0]>x:
                continue
            lo,hi = 0.0,1.0
            for _ in range(32):
                mid = (lo+hi)/2
                if at(poles,mid)[0]>x:
                    lo = mid
                else:
                    hi = mid
            return at(poles,(lo+hi)/2)[1]
        raise RuntimeError('Bottom opening section falls outside the original rounded outline')

    def verify_cutout_material(self, layout, context):
        results,eps = [],CHECK_INSET_MM
        top,body_top,panel,fit,wall = map(self.mm,(
            'caseTop+cutoutOverrun/2','bodyTop','-rearStandOff','fitClearance','wallThickness'))
        bend = layout['inner_bend_mm']
        rx,rz = layout['outer_bend_normal_mm'],layout['outer_bend_vertical_mm']
        for notch in layout['notches']:
            name = notch['name']
            low,high,floor,lip = [notch[k] for k in ('low_mm','high_mm','floor_mm','lip_top_mm')]
            outer = notch['outer_mm']
            inner = outer-notch['depth_mm']
            base = self.mm(notch['base'])
            is_bottom = notch['wall']=='bottom'

            def probe(label, start, stop, inward, outward, z1, z2, solid=False):
                bounds = self.notch_box(notch,start,stop,inward,outward,z1,z2)
                results.append(self.check_solid_box(name+' '+label,bounds,solid,context))

            # A full-length void and a full-length solid strip prove both the
            # absence of a bridge and the presence of the raised edge.
            probe('continuous opening above lip',low+eps,high-eps,inner+eps,outer-eps,lip+eps,top)
            rise = lip-floor
            strip = base+fit+wall/3
            probe('continuous low lip',low+eps,high-eps,strip-eps,strip+eps,
                  floor+rise/3,floor+2*rise/3,True)
            bend_start = base+fit-bend
            probe('rear panel preserved',low+eps,high-eps,bend_start-layout['minimum_web_mm'],
                  bend_start-2*eps,panel+eps,floor-eps,True)
            probe('phone clearance inside lip',low+eps,high-eps,inner+eps,base-eps,
                  eps,top)
            if not is_bottom:
                upright = (floor+bend+lip)/2
                probe('upright full thickness',low+eps,high-eps,base+fit+eps,
                      base+fit+wall-eps,upright-eps/2,upright+eps/2,True)
                probe('upright cavity clearance',low+eps,high-eps,inner+eps,
                      base+fit-eps,upright-eps/2,upright+eps/2)
            for i,(a,b,z) in enumerate(notch['functional_boxes_mm'],1):
                probe(f'expanded functional envelope {i}',a+eps,b-eps,inner+eps,outer-eps,z+eps,top)

            # The midpoint of each longitudinal shoulder has exactly half the
            # height drop. Probe on both sides of it; stock bottom follows the
            # original spline there rather than a straight rectangular wall.
            transition = notch['transition_mm']
            cap_mid = (self.mm('caseTop')+lip)/2
            span = .04
            shoulder_guard = 2*(self.mm('caseTop')-lip)/transition*span+.03
            for label,station,retained in [('entry',low-transition/2,low-transition-.08),
                                            ('exit',high+transition/2,high+transition+.08)]:
                for u,z,kind in ((station,cap_mid,'shoulder'),(retained,body_top-.10,'retained wall')):
                    offset = fit+wall/2
                    if is_bottom:
                        offset = self.bottom_outline_station(u,offset)
                    v = base+offset
                    separation = shoulder_guard if kind=='shoulder' else .03
                    probe(label+' '+kind+' material',u-span,u+span,v-eps,v+eps,
                          z-separation-.03,z-separation,True)
                    if kind=='shoulder':
                        probe(label+' '+kind+' void',u-span,u+span,inner+eps,outer-eps,
                              z+separation,z+separation+.03)

            # Read both faces of the bend along the same normals on straight
            # spans. The nominal outer radius adds 1 mm to the inner radius.
            arc_angle = math.acos(max(0,1-rise/bend))
            for k in (.25,.5,.75):
                u = low+(high-low)*k
                for fraction in (.35,.65):
                    angle = arc_angle*fraction
                    dx,dz = math.sin(angle),-math.cos(angle)
                    outer_radius = 1/math.hypot(dx/rx,dz/rz)
                    for label,radius,solid_sign in [('inner',bend,1),('outer',outer_radius,-1)]:
                        for solid in (True,False):
                            r = radius+solid_sign*(3*eps if solid else -3*eps)
                            v,z = bend_start+r*dx,floor+bend+r*dz
                            probe(f'{label} bend normal {k}/{fraction} '+('solid' if solid else 'void'),
                                  u-.20,u+.20,v-eps,v+eps,z-eps,z+eps,solid)
        self.log('open_cutout_material_verified',context=context,box_count=len(results),boxes=results)
        return results

    def verify_open_cutouts(self, context):
        layout = self.check_cutout_layout(context)
        results = self.verify_cutout_material(layout,context)
        return dict(layout=layout,boxes=results,box_count=len(results),camera=self.verify_camera_opening(context),
                    limitations=['Local cutout ligaments checked; no global wall-thickness certification'])

    def check_camera_empty(self, label, target, context, **shape):
        manager = adsk.fusion.TemporaryBRepManager.get()
        if target is None or not manager.booleanOperation(
                target,self.body,adsk.fusion.BooleanTypes.IntersectionBooleanType):
            raise RuntimeError('Camera through-opening Boolean failed: '+label)
        faces = target.faces.count
        volume = 1000*abs(target.volume) if faces else 0.0
        self.log('camera_void_checked',context=context,label=label,
                 remaining_faces=faces,remaining_volume_mm3=volume,**shape)
        if faces or not math.isfinite(volume):
            raise RuntimeError('Camera opening contains residual material or faces: '+label)
        return dict(label=label,remaining_faces=faces,remaining_volume_mm3=volume)

    @staticmethod
    def capsule_gap(first, second):
        """Signed plan-view gap between vertical capsules (disks have zero span)."""
        x, low, high, radius = first
        u, start, end, other_radius = second
        return math.hypot(x-u, max(low-end, start-high, 0))-radius-other_radius

    @staticmethod
    def camera_radius(fraction, inner_radius):
        """Cubic Hermite rendering of the full audited radius table, in mm."""
        profile = specs.CAMERA_PROFILE_V51
        reference = profile['stations'][0][2]
        start, end = profile['stations'][0][0], profile['stations'][-1][0]
        depth = start+fraction*(end-start)
        for lo,hi,control in profile['camera_bezier_spans_mm']:
            if depth<=hi or hi==end:
                t = (depth-lo)/(hi-lo)
                u = 1-t
                return inner_radius-reference+sum(w*r for w,r in zip((u**3,3*u*u*t,3*u*t*t,t**3),control))

    def camera_opening_geometry(self):
        x,top,bottom,lens,plateau_z,lens_z = map(self.mm, (
            'cameraX','camera1Y','camera2Y','cameraDiameter','plateauProtrusion','cameraGlassProtrusion'))
        flash_x,flash_y,inner_flash,outer_flash,device_r = map(self.mm, (
            'flashX','flashY','flashOpeningInnerR','flashOpeningR','flashR'))
        mic_x,mic_y,mic_r = map(self.mm,('rearMicX','rearMicY','rearMicDiameter/2'))
        air,back,inner_radius = map(self.mm,('rearAirGap','backThickness','cameraOpeningR'))
        outer_radius = self.camera_radius(1,inner_radius)
        profile = specs.CAMERA_PROFILE_V51
        source = profile['stations']
        if self.data['source_sha256']!=profile['source_sha256']:
            raise RuntimeError('V5.1 profile and housing drawing have different revisions')
        if (bottom-top<=2*CHECK_INSET_MM or not 0<lens/2<=outer_radius<inner_radius
                or back<=2*CHECK_INSET_MM or not 0<plateau_z<lens_z or air+back>=lens_z):
            raise RuntimeError('Invalid V5.1 camera/case dimensions or panel reaches the camera glass')
        tol = 10*COORDINATE_TOLERANCE_CM
        if air<source[0][0]-tol:
            raise RuntimeError('Phone-facing panel reaches below the audited camera plateau profile')

        # Translate an axis edit into an upper bound on the required radial
        # envelope. For deeper sections the last measured plateau stays as a
        # conservative bound for the receding transition.
        axis_shift = max(math.hypot(x-13.62,top-13.62),math.hypot(x-13.62,bottom-31.34))
        fit_station_depths = [(z-source[0][0])/(source[-1][0]-source[0][0]) for z,*_ in source]
        depth_samples = sorted(set(fit_station_depths+[i/128 for i in range(129)]
                               +[(z-air)/back for z,*_ in source if air<z<air+back]))
        block_gap = float('inf')
        i = 1
        for t in depth_samples:
            z = air+back*t
            while i<len(source)-1 and z>source[i][0]:
                i += 1
            za,ra,*_ = source[i-1]
            zb,rb,*_ = source[i]
            weight = max(0,min(1,(z-za)/(zb-za)))
            block_gap = min(block_gap,self.camera_radius(t,inner_radius)-((1-weight)*ra+weight*rb)-axis_shift)
        if block_gap<=CHECK_INSET_MM:
            raise RuntimeError('V5.1 camera aperture intersects the audited plateau envelope')

        clearance = self.mm('cameraClearance')
        flash_base = self.mm('flashInnerDepth')
        th,tv = map(self.mm,('flashTransitionH','flashTransitionV'))
        ah,av,ao = (self.evaluate_live(name,'rad') for name in ('flashInnerH','flashInnerV','flashConeAngle'))
        if (min(device_r,mic_r)<=CHECK_INSET_MM or flash_base<0 or clearance<CHECK_INSET_MM
                or min(th,tv)<=0 or not 0<min(ah,av)<=max(ah,av)<ao<math.pi or not 0<inner_flash<=outer_flash):
            raise RuntimeError('Invalid V5.1 flash cone or optical clearance')
        # A straight frustum between the two optical radii covers the full
        # convex, piecewise-linear cone, including any branch change in a trial.
        optical_at = [specs.flash_optical_radius(d,th,tv,ah,av,ao,device_r)
                      for d in (flash_base,flash_base+back)]
        optical_margin = min(r-o for r,o in zip((inner_flash,outer_flash),optical_at))
        if optical_margin<clearance-tol:
            raise RuntimeError('V5.1 flash aperture clips the optical envelope')
        mic_clearance = outer_radius-math.hypot(x-mic_x,max(top-mic_y,mic_y-bottom,0))-mic_r
        if mic_clearance<=CHECK_INSET_MM:
            raise RuntimeError('Rear microphone is outside the through-opening')
        return dict(camera=(x,top,bottom,inner_radius), flash=(flash_x,flash_y,flash_y,outer_flash),
                    camera_radii_mm=[inner_radius,outer_radius], flash_radii_mm=[inner_flash,outer_flash],
                    camera_widths_mm=[2*r for r in (inner_radius,outer_radius)],
                    camera_lengths_mm=[bottom-top+2*r for r in (inner_radius,outer_radius)],
                    flash_diameters_mm=[2*r for r in (inner_flash,outer_flash)],
                    microphone=(mic_x,mic_y,mic_y,mic_r), microphone_clearance_mm=mic_clearance,
                    minimum_plateau_gap_mm=block_gap, flash_optical_margin_mm=optical_margin,
                    panel_depths_mm=[air,air+back], depth_samples=depth_samples)

    @staticmethod
    def aperture_segment_gap(camera_points, flash_line):
        """Minimum XZ distance for section walls (flash Y is in the stadium span).

        The result remains conservative for a flash axis outside that span.
        Each pair of disjoint segments has a closest point on an endpoint.
        """
        def distance(p,a,b):
            dx,dz = b[0]-a[0],b[1]-a[1]
            length_squared = dx*dx+dz*dz
            if not length_squared:
                return math.dist(p,a)
            projection = ((p[0]-a[0])*dx+(p[1]-a[1])*dz)/length_squared
            t = max(0,min(1,projection))
            return math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dz)
        fa,fb = flash_line
        if any(r>=fa[0]+(fb[0]-fa[0])*(z-fa[1])/(fb[1]-fa[1]) for r,z in camera_points):
            return 0.0
        return min(
            min(distance(p,fa,fb) for p in camera_points),
            min(distance(p,a,b) for p in flash_line for a,b in zip(camera_points,camera_points[1:])))

    def camera_native_bands(self, g):
        # Narrow subslabs conservatively bracket the continuous spline walls
        # with two stadiums. Monotonicity was checked on the cubic controls.
        inner = g['camera_radii_mm'][0]
        back = g['panel_depths_mm'][1]-g['panel_depths_mm'][0]
        count = math.ceil(back/.02)
        return [(i/count,(i+1)/count,self.camera_radius((i+1)/count,inner),
                 self.camera_radius(i/count,inner)) for i in range(count)]

    def camera_housing_margins(self, shapes, offset):
        """Conservative sampled chords of the convex spline's normal offset."""
        width, height, scale = self.mm('phoneWidth'), self.mm('phoneHeight'), self.mm('cornerRadius')/17.4
        corners = (lambda a,b:(width-a,b), lambda a,b:(width-b,height-a),
                   lambda a,b:(a,height-b), lambda a,b:(b,a))
        outline = []
        for transform in corners:
            for span in self.data['bezier_segments_mm']:
                poles = [transform(a*scale,b*scale) for a,b in span]
                for i in range(65):
                    t = i/64
                    u = 1-t
                    weights = (u**3,3*u*u*t,3*u*t*t,t**3)
                    position = [sum(w*p[k] for w,p in zip(weights,poles)) for k in (0,1)]
                    dx,dy = [sum(w*(b[k]-a[k]) for w,a,b in zip((u*u,2*u*t,t*t),poles,poles[1:])) for k in (0,1)]
                    length = math.hypot(dx,dy)
                    outline.append((position[0]+offset*dy/length,position[1]-offset*dx/length))
        edges = []
        for (a,b),(c,d) in zip(outline,outline[1:]+outline[:1]):
            length = math.hypot(c-a,d-b)
            if length>1e-12:
                edges.append((a,b,(b-d)/length,(c-a)/length))
        return [min(nx*(x-a)+min(ny*(lo-b),ny*(hi-b))-radius for a,b,nx,ny in edges)
                for x,lo,hi,radius in shapes]

    def check_camera_layout(self, context):
        g = self.camera_opening_geometry()
        camera,flash = g['camera'],g['flash']
        minimum = max(CAMERA_MIN_WEB_MM,self.mm('minCutoutWeb'))
        back = g['panel_depths_mm'][1]-g['panel_depths_mm'][0]
        separation = abs(flash[0]-camera[0])
        r_in,r_out = g['flash_radii_mm']
        samples = g.pop('depth_samples')
        nominal = [(self.camera_radius(t,camera[3]),t*back) for t in samples]
        flash_line = ((separation-r_in,0),(separation-r_out,back))
        flash_bound = tuple((x-CAMERA_PROFILE_TOLERANCE_MM,z) for x,z in flash_line)
        bands = self.camera_native_bands(g)
        bound = []
        for start,end,_,maximum in bands:
            r = maximum+CAMERA_PROFILE_TOLERANCE_MM
            bound.extend(((r,start*back),(r,end*back)))
        nominal_web = self.aperture_segment_gap(nominal,flash_line)
        allowed_web = self.aperture_segment_gap(bound,flash_bound)
        xy_min = min(separation-r-r_in-(r_out-r_in)*z/back for r,z in nominal)
        outer = self.mm('fitClearance+wallThickness-outerFillet')
        inner = self.mm('fitClearance-innerFillet')
        c_outer,f_outer = self.camera_housing_margins((camera,flash),outer)
        c_inner,f_inner = self.camera_housing_margins((camera,flash),inner)
        pocket_shapes = self.mag_safe_layout()['clearance_envelopes']
        g.update(minimum_web_mm=minimum, camera_to_flash_mm=nominal_web,
                 camera_to_flash_xy_mm=xy_min, native_envelope_web_lower_bound_mm=allowed_web,
                 camera_to_exterior_mm=c_outer, camera_to_sidewall_mm=c_inner,
                 flash_to_exterior_mm=f_outer, flash_to_sidewall_mm=f_inner,
                 camera_to_magsafe_mm=min(self.capsule_gap(camera,p) for p in pocket_shapes),
                 flash_to_magsafe_mm=min(self.capsule_gap(flash,p) for p in pocket_shapes))
        self.log('camera_layout_checked',context=context,**g)
        for label,gap in (
            ('camera and flash openings (3D validation envelope)',allowed_web),
            ('camera seat and outer rear edge',c_outer),
            ('flash and outer rear edge',f_outer),
        ):
            if gap<minimum-10*COORDINATE_TOLERANCE_CM:
                raise RuntimeError(f'V5.1 {label}: clearance {gap:.5f} mm, required TPU web {minimum:.2f} mm')
        if min(c_inner,f_inner)<=CHECK_INSET_MM:
            raise RuntimeError('V5.1 through-opening reaches the phone-facing wall transition')
        return g

    def optical_cut_sketch(self, name, x, y, meridian, both_sides=False):
        """XZ profile with its Z-axis line shared by the adjoining profiles."""
        plane = self.axis_plane(self.c.xZConstructionPlane,y,'y',name+' plane')
        state = self.sketch(name,plane,('x','z'))
        point_sets = []
        for sign in (('+','-') if both_sides else ('+',)):
            point_sets.append([[self.xy(state,f'{x}{sign}({r})',z,label='aperture profile pole')
                                for r,z in controls] for controls in meridian])
        axis = [self.xy(state,x,z,label='aperture revolution axis')
                for _,z in (meridian[0][0],meridian[-1][-1])]
        centerline = self.opening_line(state,*axis)
        positive_edge = None
        for spans in point_sets:
            self.opening_line(state,axis[0],spans[0][0])
            for i,controls in enumerate(spans):
                if i and spans[i-1][-1]!=controls[0]:
                    raise RuntimeError('Camera spline segments must share their endpoints')
                if len(controls)==4:
                    curve = self.opening_spline(state,controls,'camera aperture meridian cubic')
                else:
                    curve = self.opening_line(state,*controls)
                if positive_edge is None:
                    positive_edge = curve
            self.opening_line(state,spans[-1][-1],axis[1])
        sketch = self.finish(state,2 if both_sides else 1)
        matches = [p for p in sketch.profiles if any(c.sketchEntity==positive_edge
                   for loop in p.profileLoops for c in loop.profileCurves)]
        if len(matches)!=1:
            raise RuntimeError('Cannot identify the half profile for '+name)
        return sketch,matches[0],centerline

    @staticmethod
    def camera_meridian():
        data = specs.CAMERA_PROFILE_V51
        start,_,reference,_ = data['stations'][0]
        finish = data['stations'][-1][0]
        span = finish-start
        # The in-panel spline uses exactly the audited spans and slopes.
        # Extend each end along its tangent beyond the material for a clean Cut.
        meridian = []
        for lo,hi,radii in data['camera_bezier_spans_mm']:
            controls = []
            for i,r in enumerate(radii):
                z = lo if i==0 else hi if i==3 else lo+i*(hi-lo)/3
                controls.append((f'cameraOpeningR+({r-reference:.15g} mm)',
                                 f'-rearAirGap-({(z-start)/span:.15g})*backThickness'))
            meridian.append(controls)
        for before,(lo,hi,radii),controls in (
                (True,data['camera_bezier_spans_mm'][0],meridian[0]),
                (False,data['camera_bezier_spans_mm'][-1],meridian[-1])):
            i,j = (0,1) if before else (3,2)
            _,z = controls[i]
            radial_delta = radii[i]-reference-(radii[j]-radii[i])*.09*span/(hi-lo)
            extension = f'cameraOpeningR+({radial_delta:.15g} mm)'
            pole = (extension,z+('+.03*backThickness' if before else '-.03*backThickness'))
            if before:
                meridian.insert(0,[pole,controls[i]])
            else:
                meridian.append([controls[i],pole])
        return meridian

    def require_one_optical_body(self, label):
        if self.c.bRepBodies.count!=1:
            raise RuntimeError(label+' must leave one case body')
        self.body = self.c.bRepBodies.item(0)
        if not self.body.isSolid or self.body.volume<=0 or self.body.lumps.count!=1:
            raise RuntimeError(label+' must leave one connected solid')

    def revolve_aperture(self, profile, axis, name):
        revolves = self.c.features.revolveFeatures
        self.log('optical_revolve_start',feature=name)
        inp = revolves.createInput(profile,axis,adsk.fusion.FeatureOperations.CutFeatureOperation)
        if inp is None or not inp.setAngleExtent(False,vi('360 deg')):
            raise RuntimeError('Cannot define the optical Revolve Cut: '+name)
        inp.participantBodies = [self.body]
        feature = revolves.add(inp)
        if not feature:
            raise RuntimeError('Optical Revolve Cut failed: '+name)
        feature.name = name
        self.remember(feature)
        self.features.append(feature)
        self.require_one_optical_body(name)
        self.log('optical_revolve_created',feature=name,remaining_bodies=1)

    def add_camera_openings(self):
        meridian = self.camera_meridian()
        first,first_half,axis1 = self.optical_cut_sketch('12 Camera meridian 1','cameraX','camera1Y',meridian,True)
        _,second_half,axis2 = self.optical_cut_sketch('13 Camera meridian 2','cameraX','camera2Y',meridian)
        label = '14 Camera profiled straight span'
        self.extrude(first,'0 mm','camera2Y-camera1Y',label,True,world_direction=('y',1))
        self.require_one_optical_body(label)
        self.revolve_aperture(first_half,axis1,'15 Camera profiled cap 1')
        self.revolve_aperture(second_half,axis2,'16 Camera profiled cap 2')

        delta = '0.03*(flashOpeningR-flashOpeningInnerR)'
        flash_meridian = [[(f'flashOpeningInnerR-{delta}','-rearAirGap+.03*backThickness'),
                           (f'flashOpeningR+{delta}','-rearStandOff-.03*backThickness')]]
        _,profile,axis = self.optical_cut_sketch('17 Flash frustum meridian','flashX','flashY',flash_meridian)
        self.revolve_aperture(profile,axis,'18 Flash conical through Cut')

    @staticmethod
    def temporary_aperture_frustum(x,y,zlow,zhigh,lower_radius,upper_radius):
        manager = adsk.fusion.TemporaryBRepManager.get()
        target = manager.createCylinderOrCone(point(x/10,y/10,zlow/10),lower_radius/10,
                                              point(x/10,y/10,zhigh/10),upper_radius/10)
        if target is None:
            raise RuntimeError('Cannot create temporary optical cylinder/frustum')
        return target

    def camera_temporary_capsule(self, shape, zlow, zhigh):
        """Transient constant-radius stadium bounding one full Z subslab."""
        x,y1,y2,r = shape
        manager = adsk.fusion.TemporaryBRepManager.get()
        target = self.temporary_aperture_frustum(x,y1,zlow,zhigh,r,r)
        cap = self.temporary_aperture_frustum(x,y2,zlow,zhigh,r,r)
        box = adsk.core.OrientedBoundingBox3D.create(point(x/10,(y1+y2)/20,(zlow+zhigh)/20),
            adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),2*r/10,(y2-y1)/10,(zhigh-zlow)/10)
        for part in (cap,manager.createBox(box)):
            if part is None or not manager.booleanOperation(target,part,adsk.fusion.BooleanTypes.UnionBooleanType):
                raise RuntimeError('Cannot create temporary camera stadium')
        return target

    def require_optical_material(self, label, ring, inner):
        manager = adsk.fusion.TemporaryBRepManager.get()
        difference = adsk.fusion.BooleanTypes.DifferenceBooleanType
        if not manager.booleanOperation(ring,inner,difference) or not ring.faces.count:
            raise RuntimeError('Cannot construct required TPU material strip: '+label)
        if not manager.booleanOperation(ring,self.body,difference) or ring.faces.count:
            raise RuntimeError('Optical aperture lacks a continuous full-thickness TPU strip: '+label)

    def verify_optical_sections(self, g, exterior, interior):
        """Probe all cap quadrants and both straight walls at cubic seams and mid-spans."""
        x,y1,y2,inner_radius = g['camera']
        fx,fy,_,_ = g['flash']
        fr1,fr2 = g['flash_radii_mm']
        profile = specs.CAMERA_PROFILE_V51
        start,end = profile['stations'][0][0],profile['stations'][-1][0]
        depths = [start]+[d for a,b,_ in profile['camera_bezier_spans_mm'] for d in ((a+b)/2,b)]
        outside = adsk.fusion.PointContainment.PointOutsidePointContainment
        inside = adsk.fusion.PointContainment.PointInsidePointContainment
        eps = CAMERA_PROFILE_TOLERANCE_MM
        for depth in depths:
            t = (depth-start)/(end-start)
            t = max(.0005,min(.9995,t))
            z = interior+(exterior-interior)*t
            camera_r = self.camera_radius(t,inner_radius)
            flash_r = fr1+t*(fr2-fr1)
            witnesses = [(x,(y1+y2)/2,sign,0,camera_r) for sign in (-1,1)]
            for center_y,side in ((y1,-1),(y2,1)):
                witnesses.extend((x,center_y,math.cos(a),math.sin(a),camera_r)
                                 for a in (side*math.pi/4,side*math.pi/2,side*3*math.pi/4))
            witnesses.extend((fx,fy,math.cos(a),math.sin(a),flash_r) for a in (0,math.pi/2,math.pi,3*math.pi/2))
            for cx,cy,ux,uy,r in witnesses:
                for actual_r,expected in ((r-eps,outside),(r+eps,inside)):
                    p = point((cx+ux*actual_r)/10,(cy+uy*actual_r)/10,z/10)
                    if self.body.pointContainment(p)!=expected:
                        raise RuntimeError(f'Native aperture radius differs from the V5.1 profile at Z={z:.5f} mm')
        return len(depths)

    def verify_camera_opening(self, context):
        g = self.check_camera_layout(context)
        exterior,interior = self.mag_safe_panel_planes(context)
        back = interior-exterior
        x,y1,y2,_ = g['camera']
        fx,fy,_,_ = g['flash']
        eps = CAMERA_PROFILE_TOLERANCE_MM
        zpad = .0005
        web = g['minimum_web_mm']
        bands = self.camera_native_bands(g)
        for i,(a,b,rmin,rmax) in enumerate(bands,1):
            lo,hi = interior-b*back,interior-a*back
            label = f'camera continuous slab {i}/{len(bands)}'
            def slab(r,zl=lo,zh=hi):
                return self.camera_temporary_capsule((x,y1,y2,r),zl,zh)
            # Inset in Z only at the two real panel planes. Adjacent bands
            # share boundaries. Caps at the real planes are also probed below.
            vlo,vhi = max(lo,exterior+zpad),min(hi,interior-zpad)
            self.check_camera_empty(label,slab(rmin-eps,vlo,vhi),context)
            self.require_optical_material(label,slab(rmin+web,vlo,vhi),
                                          slab(rmax+eps,vlo-zpad,vhi+zpad))

        r1,r2 = g['flash_radii_mm']
        def flash(zlo,zhi,offset):
            slope = (r2-r1)/back
            return self.temporary_aperture_frustum(fx,fy,zlo,zhi,
                r1+(interior-zlo)*slope+offset,r1+(interior-zhi)*slope+offset)
        lo,hi = exterior+zpad,interior-zpad
        flash_void = self.check_camera_empty('flash continuous conical through-opening',flash(lo,hi,-eps),context)
        self.require_optical_material('flash conical TPU strip',flash(lo,hi,web),flash(exterior,interior,eps))
        witnesses = self.verify_optical_sections(g,exterior,interior)
        report = dict(layout=g,camera_verified_band_count=len(bands),profile_section_count=witnesses,
                      flash_through_check=flash_void,panel_thickness_mm=back,radial_native_tolerance_mm=eps)
        self.log('camera_openings_verified',context=context,**report)
        return report

    def rear_panel_plane(self, context):
        """Read the real planar outside face, including its topological sense."""
        z = self.value('-rearStandOff')
        matches = []
        for face in self.body.faces:
            surface = adsk.core.Plane.cast(face.geometry)
            if surface is None or abs(surface.origin.z-z)>COORDINATE_TOLERANCE_CM:
                continue
            normal = surface.normal
            sign = -1 if face.isParamReversed else 1
            if (abs(normal.x)>1e-7 or abs(normal.y)>1e-7 or
                    abs(sign*normal.z+1)>1e-7):
                continue
            box = face.boundingBox
            if max(abs(box.minPoint.z-z),abs(box.maxPoint.z-z))<=COORDINATE_TOLERANCE_CM:
                matches.append(face)
        if not matches:
            raise RuntimeError('Cannot identify the actual outside rear plane with normal -Z')
        self.log('outside_rear_panel_plane',context=context,z_mm=z*10,normal=[0,0,-1],faces=len(matches))
        return z*10

    def mag_safe_layout(self):
        """Insert dimensions and conservative preflight; never move/resize to fit."""
        x,y,od,di,depth,width,length,r,gap,offset = map(self.mm,(
            'magSafeCenterX','magSafeCenterY','magSafeOuterDiameter','magSafeInnerDiameter',
            'magSafePocketDepth','magSafeAlignmentWidth','magSafeAlignmentLength',
            'magSafeAlignmentRadius','magSafeAlignmentGap','magSafeAlignmentCenterOffset'))
        tol=10*COORDINATE_TOLERANCE_CM;minimum=self.mm('minCutoutWeb')
        remaining=self.mm('backThickness')-depth
        if not 0<di<od or min(depth,width,length,r,gap)<=2*CHECK_INSET_MM or length<=width or gap<minimum-tol:
            raise RuntimeError('Invalid MagSafe ring/capsule dimensions')
        if abs(2*r-width)>tol or abs(offset-(od/2+gap+length/2))>tol:
            raise RuntimeError('MagSafe capsule radius or edge-to-edge spacing is inconsistent')
        if remaining<MAGSAFE_MIN_REAR_SKIN_MM-tol:
            raise RuntimeError(f'MagSafe pocket leaves {remaining} mm of {self.mm("backThickness")} mm panel; '
                               f'required minimum rear skin is {MAGSAFE_MIN_REAR_SKIN_MM} mm')
        insert_protrusion=self.mm('magSafeInsertThickness')-depth
        glass_gap=self.mm('rearAirGap')-max(0,insert_protrusion)
        if glass_gap<=tol:
            raise RuntimeError('MagSafe insert reaches the rear glass before adding adhesive')
        if abs(x-self.mm('phoneWidth/2'))>tol:
            raise RuntimeError('MagSafe center must remain on the phone vertical centerline')
        cy=y+offset;ro,ri=od/2,di/2
        bounds=[[x-ro,y-ro,x+ro,y+ro],[x-width/2,cy-length/2,x+width/2,cy+length/2]]
        for box in bounds:
            if min(box[0],box[1],self.mm('phoneWidth')-box[2],self.mm('phoneHeight')-box[3])<minimum-tol:
                raise RuntimeError('MagSafe pocket reaches the outer housing envelope; dimensions were not adjusted')
        geometry=self.camera_opening_geometry()
        # The ring outer disk is a conservative envelope for the annulus.
        pockets=((x,y,y,ro),(x,cy-(length-width)/2,cy+(length-width)/2,r))
        camera_gap=min(self.capsule_gap(geometry[aperture],pocket)
                       for aperture in ('camera','flash') for pocket in pockets)
        if camera_gap<minimum-tol:
            raise RuntimeError('MagSafe pocket conflicts with a rear aperture')
        exterior,interior=map(self.mm,('-rearStandOff','-rearAirGap'))
        return dict(center_mm=[x,y],center_status='PROVISIONAL_PRODUCT_CENTER_NOT_CONFIRMED_MAGSAFE',
                    outer_radius_mm=ro,inner_radius_mm=ri,ring_width_mm=ro-ri,
                    alignment_center_mm=[x,cy],alignment_radius_mm=r,alignment_length_mm=length,
                    alignment_straight_mm=length-width,edge_gap_mm=gap,center_offset_mm=offset,
                    exterior_z_mm=exterior,interior_z_mm=interior,pocket_floor_z_mm=interior-depth,
                    depth_mm=depth,remaining_back_mm=remaining,
                    insert_protrusion_without_glue_mm=insert_protrusion,
                    gap_to_glass_without_glue_mm=glass_gap,
                    bounds_mm=bounds,clearance_envelopes=pockets,camera_aperture_gap_mm=camera_gap)

    def mag_safe_sketches(self):
        self.mag_safe_layout()
        plane=self.axis_plane(self.c.xYConstructionPlane,'-rearAirGap','z','MagSafe inside pocket plane')
        ring=self.sketch('24 MagSafe annular pocket',plane)
        self.circle(ring,'magSafeCenterX','magSafeCenterY','magSafeOuterDiameter/2')
        self.circle(ring,'magSafeCenterX','magSafeCenterY','magSafeInnerDiameter/2')
        self.finish(ring)
        alignment=self.sketch('26 MagSafe alignment capsule pocket',plane)
        self.capsule(alignment,'magSafeCenterX',
            'magSafeCenterY+magSafeAlignmentCenterOffset-(magSafeAlignmentLength/2-magSafeAlignmentRadius)',
            'magSafeCenterX','magSafeCenterY+magSafeAlignmentCenterOffset+(magSafeAlignmentLength/2-magSafeAlignmentRadius)',
            'magSafeAlignmentRadius',True)
        self.finish(alignment)
        return ring,alignment

    def mag_safe_ring_profile(self, state):
        """Select ONLY the annulus; extruding every cell would erase the center."""
        sk=state.sketch
        matches=[p for p in sk.profiles if p.profileLoops.count==2]
        if sk.profiles.count!=2 or len(matches)!=1 or len(state.radii)!=2:
            raise RuntimeError('MagSafe ring requires exactly one annulus and one untouched center disk')
        circles=[c for c,r,p in state.radii];found=[]
        for loop in matches[0].profileLoops:
            if loop.profileCurves.count!=1:
                raise RuntimeError('MagSafe annulus boundary is not a full circle')
            found.append(loop.profileCurves.item(0).sketchEntity)
        if any(sum(c==other for other in found)!=1 for c in circles):
            raise RuntimeError('MagSafe annulus lost its two dimensioned circular boundaries')
        return matches[0]

    def mag_safe_cut(self, state, profiles, name):
        # Local selected-profile Cut; the original extrude() remains unchanged.
        sk=state.sketch;normal=sk.xDirection.crossProduct(sk.yDirection)
        if abs(abs(normal.z)-1)>1e-6:
            raise RuntimeError('MagSafe pocket plane is not parallel to the phone-facing panel')
        inp=self.c.features.extrudeFeatures.createInput(objects(profiles),adsk.fusion.FeatureOperations.CutFeatureOperation)
        if inp is None:raise RuntimeError('Cannot create MagSafe blind-cut input')
        inp.startExtent=adsk.fusion.OffsetStartDefinition.create(vi('0 mm'))
        extent=adsk.fusion.DistanceExtentDefinition.create(vi('magSafePocketDepth'))
        direction=(adsk.fusion.ExtentDirections.PositiveExtentDirection if normal.z<0
                   else adsk.fusion.ExtentDirections.NegativeExtentDirection)
        if not inp.setOneSideExtent(extent,direction):raise RuntimeError('Cannot set MagSafe blind cut toward the exterior')
        inp.participantBodies=[self.body]
        feature=self.operation(state,'MagSafe selected-profile blind Cut',
            lambda:self.c.features.extrudeFeatures.add(inp),feature_name=name,
            depth_expression='magSafePocketDepth',world_direction='-Z (opposite phone-facing normal)',profile_count=len(profiles))
        feature.name=name;self.remember(feature);self.features.append(feature)
        if self.c.bRepBodies.count!=1:raise RuntimeError('MagSafe Cut changed the case body count')
        self.body=self.c.bRepBodies.item(0)
        return feature

    def mag_safe_temporary(self, part, zlow, zhigh, inset=0):
        """Transient ring/capsule mask in mm; never a new document body."""
        g=self.mag_safe_layout();manager=adsk.fusion.TemporaryBRepManager.get()
        x,y=g['center_mm'];eps=CHECK_INSET_MM
        def cylinder(cx,cy,r,lo=zlow,hi=zhigh):
            return manager.createCylinderOrCone(point(cx/10,cy/10,lo/10),r/10,point(cx/10,cy/10,hi/10),r/10)
        if part=='ring':
            ro,ri=g['outer_radius_mm']-inset,g['inner_radius_mm']+inset
            if not 0<ri<ro:raise RuntimeError('Invalid MagSafe temporary annulus radii')
            target=cylinder(x,y,ro);inner=cylinder(x,y,ri,zlow-eps,zhigh+eps)
            if target is None or inner is None or not manager.booleanOperation(target,inner,adsk.fusion.BooleanTypes.DifferenceBooleanType):
                raise RuntimeError('Cannot construct MagSafe temporary annulus')
            return target
        if part!='alignment':raise ValueError('Unknown MagSafe temporary shape: '+part)
        x,y=g['alignment_center_mm'];r=g['alignment_radius_mm']-inset;a=g['alignment_straight_mm']/2
        if r<=0:raise RuntimeError('Invalid MagSafe temporary capsule radius')
        target=cylinder(x,y-a,r);other=cylinder(x,y+a,r)
        box=adsk.core.OrientedBoundingBox3D.create(point(x/10,y/10,(zlow+zhigh)/20),
            adsk.core.Vector3D.create(1,0,0),adsk.core.Vector3D.create(0,1,0),2*r/10,2*a/10,(zhigh-zlow)/10)
        middle=manager.createBox(box)
        for body in (other,middle):
            if target is None or body is None or not manager.booleanOperation(target,body,adsk.fusion.BooleanTypes.UnionBooleanType):
                raise RuntimeError('Cannot construct MagSafe temporary capsule')
        return target

    def mag_safe_material_check(self, target, solid, label, context):
        manager=adsk.fusion.TemporaryBRepManager.get()
        operation=(adsk.fusion.BooleanTypes.DifferenceBooleanType if solid
                   else adsk.fusion.BooleanTypes.IntersectionBooleanType)
        if target is None or not manager.booleanOperation(target,self.body,operation):
            raise RuntimeError('MagSafe material verification Boolean failed: '+label)
        faces=target.faces.count
        self.log('magsafe_material_checked',context=context,label=label,expect_solid=solid,remaining_faces=faces)
        if faces:raise RuntimeError('MagSafe '+('missing retained panel' if solid else 'pocket is obstructed')+': '+label)
        return dict(label=label,expect_solid=solid,remaining_faces=faces)

    def mag_safe_panel_planes(self, context):
        exterior = self.rear_panel_plane(context)
        z = self.value('-rearAirGap')
        for face in self.body.faces:
            plane = adsk.core.Plane.cast(face.geometry)
            if plane is None or abs(plane.origin.z-z)>COORDINATE_TOLERANCE_CM:
                continue
            sign = -1 if face.isParamReversed else 1
            if abs(plane.normal.x)>1e-7 or abs(plane.normal.y)>1e-7 or abs(sign*plane.normal.z-1)>1e-7:
                continue
            thickness = 10*plane.origin.z-exterior
            if abs(thickness-self.mm('backThickness'))>10*COORDINATE_TOLERANCE_CM:
                raise RuntimeError('Measured rear panel thickness differs from backThickness')
            self.log('magsafe_panel_planes_checked',context=context,interior_z_mm=10*plane.origin.z,
                     interior_normal=[0,0,1],exterior_z_mm=exterior,exterior_normal=[0,0,-1],
                     panel_thickness_mm=thickness)
            return exterior,10*plane.origin.z
        raise RuntimeError('Cannot identify the actual phone-facing rear plane with normal +Z')

    def mag_safe_floor_faces(self, context):
        g=self.mag_safe_layout();tol=10*COORDINATE_TOLERANCE_CM;found={'ring':[],'alignment':[]}
        for face in self.body.faces:
            plane=adsk.core.Plane.cast(face.geometry)
            if plane is None or abs(abs(plane.normal.z)-1)>1e-7:
                continue
            sign=-1 if face.isParamReversed else 1
            if sign*plane.normal.z<1-1e-7 or abs(10*plane.origin.z-g['pocket_floor_z_mm'])>tol:
                continue
            p=face.pointOnFace;x,y=10*p.x,10*p.y;cx,cy=g['center_mm']
            radius=math.hypot(x-cx,y-cy)
            if g['inner_radius_mm']-tol<=radius<=g['outer_radius_mm']+tol:
                found['ring'].append(g['interior_z_mm']-10*plane.origin.z)
            cx,cy=g['alignment_center_mm'];a=g['alignment_straight_mm']/2
            if math.hypot(x-cx,max(abs(y-cy)-a,0))<=g['alignment_radius_mm']+tol:
                found['alignment'].append(g['interior_z_mm']-10*plane.origin.z)
        if any(not depths for depths in found.values()):
            raise RuntimeError('MagSafe pocket is missing its actual phone-facing BRep floor at the requested depth')
        self.log('magsafe_floor_faces_checked',context=context,actual_depths_mm=found)
        return found

    def verify_magsafe(self, context):
        g=self.mag_safe_layout();eps=CHECK_INSET_MM;results=[]
        exterior,interior=self.mag_safe_panel_planes(context)
        floor=g['pocket_floor_z_mm']
        floors=self.mag_safe_floor_faces(context)
        for part in ('ring','alignment'):
            results.append(self.mag_safe_material_check(self.mag_safe_temporary(
                part,floor+eps,interior+eps,eps),False,part+' full inside blind pocket',context))
            results.append(self.mag_safe_material_check(self.mag_safe_temporary(
                part,exterior+eps,floor-eps,eps),True,part+' residual rear panel',context))
            # Cover the full XY footprint close to the outside skin.
            results.append(self.mag_safe_material_check(self.mag_safe_temporary(
                part,exterior+eps,exterior+2*eps),True,part+' intact outside skin',context))
            # A thin land just outside each recess rejects an enlarged/merged cut.
            manager=adsk.fusion.TemporaryBRepManager.get()
            land=self.mag_safe_temporary(part,exterior+eps,interior-eps,-2*eps)
            inner=self.mag_safe_temporary(part,exterior,interior,-eps)
            if not manager.booleanOperation(land,inner,adsk.fusion.BooleanTypes.DifferenceBooleanType):
                raise RuntimeError('Cannot construct MagSafe unchanged surrounding land')
            results.append(self.mag_safe_material_check(land,True,part+' unchanged surrounding land',context))
        manager=adsk.fusion.TemporaryBRepManager.get();x,y=g['center_mm']
        center=manager.createCylinderOrCone(point(x/10,y/10,(exterior+eps)/10),(g['inner_radius_mm']-eps)/10,
            point(x/10,y/10,(interior-eps)/10),(g['inner_radius_mm']-eps)/10)
        results.append(self.mag_safe_material_check(center,True,'untouched central disk',context))
        if self.c.bRepBodies.count!=1 or not self.body.isSolid or self.body.lumps.count!=1:
            raise RuntimeError('MagSafe pockets must leave one connected solid')
        self.log('magsafe_verified',context=context,**g)
        return dict(**g,actual_floor_depths_mm=floors,checks=results,
                    limitations=['Provisional MagSafe center; charging/magnetic performance and physical fit untested'])

    def add_magsafe(self):
        g=self.mag_safe_layout();self.log('magsafe_layout',**g)
        self.body=self.c.bRepBodies.item(0);eps=CHECK_INSET_MM
        exterior,interior=self.mag_safe_panel_planes('before MagSafe pockets')
        reference_layer=.20
        self.log('magsafe_fdm_diagnostic',rear_skin_mm=g['remaining_back_mm'],
                 reference_layer_height_mm=reference_layer,
                 rear_skin_in_reference_layers=g['remaining_back_mm']/reference_layer,
                 below_two_reference_layers=g['remaining_back_mm']<2*reference_layer,
                 slicer_review='Check continuous skin under both pockets in the chosen orientation and layer height')
        # Prove that both complete footprints AND a minCutoutWeb border have
        # full panel support. This also catches curved housing/cutout collisions.
        for part in ('ring','alignment'):
            self.mag_safe_material_check(self.mag_safe_temporary(part,exterior+eps,
                interior-eps,-self.mm('minCutoutWeb')),True,part+' pre-cut panel support','before MagSafe pockets')
        manager=adsk.fusion.TemporaryBRepManager.get();before=manager.copy(self.body)
        if before is None:raise RuntimeError('Cannot retain panel before MagSafe cuts')
        ring,alignment=self.mag_safe_sketches()
        self.recompute_for_validation('MagSafe sketches before selecting Cut profiles')
        self.body=self.c.bRepBodies.item(0)
        self.mag_safe_cut(ring,[self.mag_safe_ring_profile(ring)],'25 MagSafe annular blind pocket')
        self.mag_safe_cut(alignment,list(alignment.sketch.profiles),'27 MagSafe alignment blind pocket')
        self.recompute_for_validation('MagSafe pockets after blind cuts');self.body=self.c.bRepBodies.item(0)
        removed=manager.copy(before)
        if removed is None or not manager.booleanOperation(removed,self.body,adsk.fusion.BooleanTypes.DifferenceBooleanType):
            raise RuntimeError('Cannot isolate material removed by MagSafe cuts')
        if removed.faces.count==0 or not removed.isSolid:raise RuntimeError('MagSafe cuts removed no solid material')
        masks=[self.mag_safe_temporary(part,g['pocket_floor_z_mm'],g['interior_z_mm']) for part in ('ring','alignment')]
        volume=1000*removed.volume
        if not math.isfinite(volume) or volume<=0:raise RuntimeError('Invalid MagSafe removed volume')
        # Exact Boolean containments prove dimensions/depth/scope without
        # assuming numerical accuracy of the curved BRep volume property.
        for mask in masks:
            target=manager.copy(mask)
            if target is None or not manager.booleanOperation(target,removed,adsk.fusion.BooleanTypes.DifferenceBooleanType) or target.faces.count:
                raise RuntimeError('Actual MagSafe removal differs from the exact ring/capsule masks')
        target=manager.copy(removed)
        for mask in masks:
            if target is None or not manager.booleanOperation(target,mask,adsk.fusion.BooleanTypes.DifferenceBooleanType):
                raise RuntimeError('Cannot check the scope of MagSafe material removal')
        if target.faces.count:raise RuntimeError('MagSafe cuts removed material outside the two pockets')
        added=manager.copy(self.body)
        if added is None or not manager.booleanOperation(added,before,adsk.fusion.BooleanTypes.DifferenceBooleanType) or added.faces.count:
            raise RuntimeError('MagSafe cuts unexpectedly added material')
        self.log('magsafe_removed_material',volume_mm3=volume,volume_property_is_informational=True,
                 exact_removal_mask_matched=True,remaining_back_mm=g['remaining_back_mm'])
        self.verify_magsafe('immediately after MagSafe cuts')

    def finish(self, state, count=None):
        sk = state[0]
        sk.isComputeDeferred = False
        self.verify_coordinates(state)
        self.log('sketch_finished',sketch=sk.name,profiles=sk.profiles.count,
                 points=len(state.points),x_datums=len(state.datums['x']),y_datums=len(state.datums['y']))
        if sk.profiles.count == 0 or (count is not None and sk.profiles.count != count):
            raise RuntimeError(f'{sk.name}: expected {count or "one or more"} profiles, got {sk.profiles.count}')
        sk.isLightBulbOn = False
        return sk

    def plane(self, base, offset, name):
        inp = self.c.constructionPlanes.createInput()
        if not inp.setByOffset(base, vi(offset)):
            raise RuntimeError('Cannot define plane '+name)
        p = self.c.constructionPlanes.add(inp)
        p.name, p.isLightBulbOn = name, False
        return p

    def axis_plane(self, base, coordinate, axis, name):
        n = getattr(base.geometry.normal,axis)
        if abs(abs(n)-1)>1e-6:
            raise RuntimeError('Construction plane does not match '+axis)
        offset = coordinate if n>0 else f'-({coordinate})'
        return self.plane(base,offset,name)

    def outline(self, name, offset):
        """Cubic Bezier chains, not a rounded rectangle; live normal offset."""
        state = self.sketch(name)
        sk = state[0]
        scale = lambda n: '0 mm' if abs(n)<1e-12 else f'({n:.12g}/17.4)*cornerRadius'
        # CCW in XY so positive offset is outward. Corners keep their shape when
        # phoneWidth/Height change; cornerRadius scales the noncircular template.
        transforms = [
            lambda a,b: (f'phoneWidth-({scale(a)})', scale(b)),
            lambda a,b: (f'phoneWidth-({scale(b)})', f'phoneHeight-({scale(a)})'),
            lambda a,b: (scale(a), f'phoneHeight-({scale(b)})'),
            lambda a,b: (scale(b), scale(a)),
        ]
        curves = []
        first, last = None, None
        # Build and constrain ALL shared control points before contour curves.
        # This prevents curve control frames from entering coordinate construction.
        polygons = []
        for corner,transform in enumerate(transforms,1):
            for span,bezier in enumerate(self.data['bezier_segments_mm'],1):
                polygons.append([self.xy(state,*transform(a,b),label=f'corner {corner}, Bezier {span}, control {i+1}')
                                 for i,(a,b) in enumerate(bezier)])
        for index,ps in enumerate(polygons):
            if last is not None and last.geometry.distanceTo(ps[0].geometry) > 1e-7:
                curves.append(self.operation(state,'outline connecting line',
                                             lambda: sk.sketchCurves.sketchLines.addByTwoPoints(last,ps[0]),span=index+1))
            elif last is not None and last != ps[0]:
                raise RuntimeError('Corner endpoint expressions do not match')
            spline = self.operation(state,'SketchControlPointSplines.add',
                                    lambda: sk.sketchCurves.sketchControlPointSplines.add(
                                        ps,adsk.fusion.SplineDegrees.SplineDegreeThree),span=index+1)
            self.remember(spline)
            state.beziers.append((spline,ps,index+1))
            curves.append(spline)
            if first is None:
                first = ps[0]
            last = ps[-1]
        curves.append(self.operation(state,'outline closing line',
                                     lambda: sk.sketchCurves.sketchLines.addByTwoPoints(last,first)))
        # Solve the source curves before constructing the dependent offset.
        sk.isComputeDeferred = False
        inp = self.operation(state,'GeometricConstraints.createOffsetInput',
                             lambda: sk.geometricConstraints.createOffsetInput(curves,vi(offset)),offset_expression=offset)
        constraint = self.operation(state,'GeometricConstraints.addOffset2',
                                    lambda: sk.geometricConstraints.addOffset2(inp),offset_expression=offset)
        for curve in curves:
            curve.isConstruction = True
        for curve in constraint.childCurves:
            curve.isConstruction = False
        return self.finish(state, 1)

    def extrude(self, sk, start, distance, name, cut=False, negative=False, world_direction=None):
        op = adsk.fusion.FeatureOperations
        operation = op.CutFeatureOperation if cut else (op.JoinFeatureOperation if self.body else op.NewBodyFeatureOperation)
        profiles = [sk.profiles.item(i) for i in range(sk.profiles.count)]
        inp = self.c.features.extrudeFeatures.createInput(objects(profiles), operation)
        inp.startExtent = adsk.fusion.OffsetStartDefinition.create(vi(start))
        extent = adsk.fusion.DistanceExtentDefinition.create(vi(distance))
        if world_direction:
            axis,sign = world_direction
            n = getattr(sk.xDirection.crossProduct(sk.yDirection),axis)
            if abs(abs(n)-1)>1e-6:
                raise RuntimeError('Extrusion does not match requested model direction')
            negative = n*sign<0
        direction = (adsk.fusion.ExtentDirections.NegativeExtentDirection if negative
                     else adsk.fusion.ExtentDirections.PositiveExtentDirection)
        if not inp.setOneSideExtent(extent, direction):
            raise RuntimeError('Invalid extrusion extent: '+name)
        if cut:
            inp.participantBodies = [self.body]
        feature = self.c.features.extrudeFeatures.add(inp)
        if not feature:
            raise RuntimeError('Extrusion failed: '+name)
        feature.name = name
        self.remember(feature)
        self.features.append(feature)
        if self.body is None:
            self.body = feature.bodies.item(0)
            self.body.name = 'TPU fitting prototype — physical validation required'
        return feature

    def fillet_at_z(self, zexpr, radius, name):
        z = self.value(zexpr)
        edges = [e for e in self.body.edges if abs(e.boundingBox.minPoint.z-z)<1e-6
                 and abs(e.boundingBox.maxPoint.z-z)<1e-6]
        if not edges:
            raise RuntimeError('Cannot locate fillet edges: '+name)
        inp = self.c.features.filletFeatures.createInput()
        inp.edgeSetInputs.addConstantRadiusEdgeSet(objects(edges), vi(radius), True)
        f = self.c.features.filletFeatures.add(inp)
        if not f:
            raise RuntimeError('Fillet failed: '+name)
        f.name = name
        self.remember(f)
        self.features.append(f)

    def yz(self, name, xexpr):
        plane = self.axis_plane(self.c.yZConstructionPlane, xexpr, 'x', name+' plane')
        return self.sketch(name, plane, ('y','z'))

    def opening_section_sketch(self, notch, station, suffix):
        along, normal = notch['along'], notch['normal']
        base = self.c.yZConstructionPlane if along=='x' else self.c.xZConstructionPlane
        name = notch['name']+' '+suffix
        plane = self.axis_plane(base, station, along, name+' plane')
        return self.sketch(name, plane, (normal,'z'))

    def opening_bend_curve(self, state, outward, end, start_z, radius_xy, radius_z):
        """Quarter ellipse with tangent end poles; circular at equal wall/back thickness."""
        # 1 - (4/3)*tan(pi/8). For the default radii, circular error < 0.0004 mm.
        remaining = '0.4477152501692066'
        coords = [
            (f'({end})-({radius_xy})',start_z),
            (f'({end})-{remaining}*({radius_xy})',start_z),
            (end,f'({start_z})+{remaining}*({radius_z})'),
            (end,f'({start_z})+({radius_z})'),
        ]
        poles = [self.xy(state,v if outward>0 else f'-({v})',z,label='opening bend pole')
                 for v,z in coords]
        self.opening_spline(state,poles,'opening transverse bend spline')
        return poles[0],poles[-1]

    def opening_outer_profile(self, state, notch, radius_xy, radius_z):
        outward = notch['outward']
        end = f"{notch['base']}+fitClearance+wallThickness"
        first,last = self.opening_bend_curve(state,outward,end,'-rearStandOff',radius_xy,radius_z)
        out = self.notch_outside(notch)
        lower = '-rearStandOff-cutoutOverrun'
        coords = [(out,f'-rearStandOff+({radius_z})'),(out,lower),(f'({end})-({radius_xy})',lower)]
        points = [self.xy(state,v if outward>0 else f'-({v})',z,label='exterior tool boundary') for v,z in coords]
        vertices = [last,*points,first]
        for p,q in zip(vertices,vertices[1:]):
            self.opening_line(state,p,q)
        return self.finish(state,1)

    def add_opening_blend(self, start, end, name):
        """Blend the old outer rounding into the new lip below the visible rim."""
        lofts = self.c.features.loftFeatures
        inp = lofts.createInput(adsk.fusion.FeatureOperations.CutFeatureOperation)
        if not inp:
            raise RuntimeError('Cannot create opening shoulder Loft Cut: '+name)
        inp.isSolid = True
        for sk in (start,end):
            section = inp.loftSections.add(sk.profiles.item(0))
            if not section or not section.setDirectionEndCondition(vi('0 deg'),vi('1')):
                raise RuntimeError('Cannot set the opening loft section normal: '+name)
        inp.participantBodies = [self.body]
        feature = lofts.add(inp)
        if not feature:
            raise RuntimeError('Opening shoulder Loft Cut failed: '+name)
        feature.name = name
        self.remember(feature)
        self.features.append(feature)
        self.body = self.c.bRepBodies.item(0)

    def clear_opening_support(self, notch):
        """Restore the original curved cavity section through any support pad in the plateau."""
        state = self.opening_section_sketch(notch,notch['low'],'support clearance profile')
        outward = notch['outward']
        end = f"{notch['base']}+fitClearance"
        floor = '-rearAirGap'
        first,last = self.opening_bend_curve(state,outward,end,floor,'innerFillet','innerFillet')
        inside = notch['base']+'-supportInset-cutoutOverrun'
        top = 'caseTop+cutoutOverrun'
        coords = [(end,top),(inside,top),(inside,floor)]
        points = [self.xy(state,v if outward>0 else f'-({v})',z,label='support clearance boundary')
                  for v,z in coords]
        vertices = [last,*points,first]
        for p,q in zip(vertices,vertices[1:]):
            self.opening_line(state,p,q)
        self.extrude(self.finish(state,1),'0 mm',f"({notch['high']})-({notch['low']})",
                     notch['name']+' support clearance cut',True,world_direction=(notch['along'],1))

    def add_open_cutout(self, notch):
        name,wall = notch['name'],notch['wall']
        low,high = notch['low'],notch['high']
        outer = self.notch_outside(notch)
        outward = notch['outward']
        if wall=='bottom':
            plane = self.axis_plane(self.c.xZConstructionPlane,outer,'y','18 USB-C access plane')
            state = self.sketch(name+' wall profile',plane,('x','z'))
        else:
            state = self.yz(name+' wall profile',outer if outward>0 else f'-({outer})')
        self.extrude(self.wall_opening_profile(state,notch),'0 mm',notch['depth'],name+' curved open cut',True,
                     world_direction=(notch['normal'],-outward))

        overlap = min(notch['high_mm'],self.mm('supportY2'))-max(notch['low_mm'],self.mm('supportY1'))
        if wall!='bottom' and overlap>2*CHECK_INSET_MM:
            self.clear_opening_support(notch)

        length = 'openCutoutTransitionLength'
        stations = (
            (f'({low})-{length}','outerFillet','outerFillet','before blend'),
            (low,'innerFillet+wallThickness','innerFillet+backThickness','lip start'),
            (high,'innerFillet+wallThickness','innerFillet+backThickness','lip end'),
            (f'({high})+{length}','outerFillet','outerFillet','after blend'),
        )
        profiles = [self.opening_outer_profile(self.opening_section_sketch(notch,station,suffix),notch,rx,rz)
                    for station,rx,rz,suffix in stations]
        self.add_opening_blend(*profiles[:2],name+' exterior entry blend')
        self.add_opening_blend(*profiles[2:],name+' exterior exit blend')
        self.extrude(profiles[1],'0 mm',f'({high})-({low})',name+' exterior lip bend cut',True,
                     world_direction=(notch['along'],1))

    def verify_built_open_cutouts(self, layout):
        context = 'after open cutouts before MagSafe'
        if self.c.bRepBodies.count != 1:
            raise RuntimeError('Open cutouts must leave one connected case body')
        self.body = self.c.bRepBodies.item(0)
        if not self.body.isSolid or self.body.volume<=0 or self.body.lumps.count!=1:
            raise RuntimeError('Open cutouts must leave one connected case body')
        self.verify_cutout_material(layout,context)

    def verify_housing_wall_sections(self):
        """Verify four straight wall sections before the access cuts remove material."""
        context = 'housing before open cutouts'
        self.body = self.c.bRepBodies.item(0)
        fit,wall,width,height,body_top = map(self.mm,(
            'fitClearance','wallThickness','phoneWidth','phoneHeight','bodyTop'))
        eps = CHECK_INSET_MM
        sections = [
            ('left',0,0,-1,height/2),('right',0,width,1,height/2),
            ('top',1,0,-1,width/2),('bottom',1,height,1,width/2),
        ]
        for label,axis,edge,sign,mid in sections:
            for zone,start,end,solid in [
                ('wall',fit+eps,fit+wall-eps,True),
                ('cavity',fit-3*eps,fit-eps,False),
                ('outside',fit+wall+eps,fit+wall+3*eps,False),
            ]:
                low,high = [mid-.1,mid-.1,body_top/2-.1],[mid+.1,mid+.1,body_top/2+.1]
                low[axis],high[axis] = sorted((edge+sign*start,edge+sign*end))
                self.check_solid_box(label+' straight '+zone,(low,high),solid,context)
        self.log('housing_wall_sections_checked',context=context,wall_thickness_mm=wall,fit_clearance_mm=fit)

    def build(self):
        # Rear view: +X right, +Y towards bottom; rear glass Z=0, front is +Z.
        self.check_camera_layout('before_build')
        cutouts = self.check_cutout_layout('before_build')
        outer = self.outline('01 Outer housing profile', 'fitClearance+wallThickness')
        self.extrude(outer, '-rearStandOff', 'caseDepth', '02 Full case blank')
        cavity = self.outline('03 Max-envelope cavity profile', 'fitClearance')
        self.extrude(cavity, '-rearAirGap', 'rearAirGap+bodyTop', '04 Cavity cut — conservative Z envelope', True)
        rim = self.outline('05 Retaining rim opening profile', 'fitClearance-retentionInset')
        self.extrude(rim, 'bodyTop', 'lipHeight+1 mm', '06 Open front / retaining rim', True)
        self.fillet_at_z('-rearStandOff', 'outerFillet', '07 Outside rear transition')
        self.fillet_at_z('-rearAirGap', 'innerFillet', '08 Inner floor transition')
        self.fillet_at_z('caseTop', 'lipFillet', '09 Comfortable front rim')
        for right in [False, True]:
            s = self.sketch('10 Housing support pad '+('R' if right else 'L'))
            x1, x2 = (('phoneWidth-supportInset', 'phoneWidth+fitClearance+wallThickness/2') if right
                      else ('-fitClearance-wallThickness/2', 'supportInset'))
            self.rect(s, x1, 'supportY1', x2, 'supportY2')
            self.extrude(self.finish(s), '-rearAirGap', 'rearAirGap+supportTop', '11 Housing support — check glass clearance')
        self.add_camera_openings()
        self.verify_housing_wall_sections()
        for notch in cutouts['notches']:
            self.add_open_cutout(notch)
        self.verify_built_open_cutouts(cutouts)
        self.add_magsafe()
        # Keep the documented side-edge ordinates as editable native reference
        # geometry. Do not silently invent the missing 3D corner/edge blending law.
        s = self.sketch('23 REFERENCE ONLY — Apple edge detail B', self.c.xZConstructionPlane, ('x','z'))
        pairs = [(0,1.62),(0,2.12),(.02,2.61),(.13,3.09),(.40,3.50),(.81,3.77)]
        ps = [self.xy(s,f'{x} mm',f'phoneThickness/2+({sign*z:.12g} mm)')
              for sign,rows in [(-1,list(reversed(pairs))),(1,pairs)] for x,z in rows]
        for a,bp in zip(ps[:-1],ps[1:]):
            self.operation(s,'reference edge segment',
                           lambda: s[0].sketchCurves.sketchLines.addByTwoPoints(a,bp)).isConstruction = True
        s[0].isComputeDeferred, s[0].isLightBulbOn = False, False
        self.verify_coordinates(s)

    def verify(self, context='validation', sweep_step=None):
        self.recompute_for_validation(context)
        parameters = self.parameter_snapshot()
        expected = self.expected_dimensions(parameters)
        self.log('verification_state',context=context,parameters=parameters,expected_bbox_mm=expected)
        healthy = adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState
        bad = [(f.name, getattr(f,'errorOrWarningMessage','')) for f in self.features+self.sketches if f.healthState != healthy]
        if bad:
            raise RuntimeError('Unhealthy timeline items: '+str(bad))
        if self.c.bRepBodies.count != 1:
            raise RuntimeError('Expected exactly one closed positive-volume solid')
        self.body = self.c.bRepBodies.item(0)
        if not self.body.isSolid or self.body.volume <= 0 or self.body.lumps.count != 1:
            raise RuntimeError('Expected exactly one closed positive-volume solid')
        measured = self.body.preciseBoundingBox
        actual = [10*(getattr(measured.maxPoint,a)-getattr(measured.minPoint,a)) for a in ['x','y','z']]
        self.log('verification_bbox',context=context,actual_bbox_mm=actual,
                 expected_bbox_mm=expected,tolerance_mm=BBOX_TOLERANCE_MM)
        bbox = dict(actual_mm=actual,expected_mm=expected,tolerance_mm=BBOX_TOLERANCE_MM)
        for state in self.states:
            self.verify_coordinates(state,context,parameters,sweep_step,bbox)
        if max(abs(a-b) for a,b in zip(actual,expected)) > BBOX_TOLERANCE_MM:
            raise RuntimeError(f'Bounding box mismatch: {actual} vs {expected}')
        if self.mm('rearStandOff') > 2.1+1e-7:
            raise RuntimeError('Back envelope exceeds Apple 2.10 mm maximum')
        open_cutouts = self.verify_open_cutouts(context)
        magsafe = self.verify_magsafe(context)
        # Check the actual native solid at optical axes and unobstructed ports.
        probes = [('camera1',self.mm('cameraX'),self.mm('camera1Y'),-self.mm('rearStandOff')/2),
                  ('camera2',self.mm('cameraX'),self.mm('camera2Y'),-self.mm('rearStandOff')/2),
                  ('flash',self.mm('flashX'),self.mm('flashY'),-self.mm('rearStandOff')/2),
                  ('rear mic',self.mm('rearMicX'),self.mm('rearMicY'),-self.mm('rearStandOff')/2),
                  ('USB',self.mm('usbCenterX'),self.mm('phoneHeight+fitClearance+wallThickness/2'),self.mm('buttonCenterZ')),
                  ('Camera Control',-self.mm('fitClearance+wallThickness/2'),self.mm('controlY'),self.mm('buttonCenterZ'))]
        outside = adsk.fusion.PointContainment.PointOutsidePointContainment
        for label,x,y,z in probes:
            result = self.body.pointContainment(point(x/10,y/10,z/10))
            if result != outside:
                raise RuntimeError('Obstructed or indeterminate probe: '+label)
        return dict(status='native_checks_passed_prototype_only', measured_bbox_mm=actual,
                    expected_bbox_mm=expected, volume_mm3=1000*self.body.volume,
                    rear_envelope_mm=self.mm('rearStandOff'), probe_count=len(probes),
                    connected_lump_count=self.body.lumps.count,open_cutouts=open_cutouts,magsafe=magsafe,
                    fully_constrained_sketches={s.name:s.isFullyConstrained for s in self.sketches},
                    checked_coordinate_points=sum(len(s.points) for s in self.states),
                    coordinate_tolerance_mm=10*COORDINATE_TOLERANCE_CM,
                    parameter_snapshot=parameters,
                    limitations=['Max-width Z-envelope cavity, not a full Apple 3D solid',
                                 'No global wall-thickness or full optical-volume certification',
                                 'Physical TPU fitting, retention and rear-glass clearance tests required'])

    @staticmethod
    def expressions_match(a, b):
        if a == b:
            return True
        # Fusion can normalize literal formatting on assignment. Preserve symbolic
        # dependence while accepting e.g. 1.50 mm -> 1.5 mm, not a formula -> value.
        try:
            return coordinates.coordinate_key(a) == coordinates.coordinate_key(b)
        except (ValueError,SyntaxError,ZeroDivisionError):
            return re.sub(r'\s+','',a) == re.sub(r'\s+','',b)

    def check_restored(self, baseline, restored):
        before,after = baseline['parameter_snapshot'],restored['parameter_snapshot']
        if set(before) != set(after):
            raise RuntimeError('User parameter set changed during sweep restoration')
        for name,original in before.items():
            current = after[name]
            if not self.expressions_match(original['expression'],current['expression']):
                raise RuntimeError(f'Original expression was not restored: {name}: '
                                   f"{current['expression']} vs {original['expression']}")
            tolerance = (COORDINATE_TOLERANCE_CM if self.internal_unit(original['unit']) == 'cm' else 1e-10)
            if abs(original['resolved_value_internal']-current['resolved_value_internal']) > tolerance:
                raise RuntimeError('Original parameter value was not restored: '+name)
        if max(abs(a-b) for a,b in zip(baseline['measured_bbox_mm'],restored['measured_bbox_mm'])) > BBOX_TOLERANCE_MM:
            raise RuntimeError('Restored geometry differs from the baseline bounding box')

    def save_sweep_results(self):
        if self.diagnostic_log:
            path = self.diagnostic_log.path.parent/'sweep_results.json'
            path.write_text(json.dumps(self.sweep_results,ensure_ascii=False,indent=2),encoding='utf-8')

    def set_parameter_expression(self, name, expression, context):
        parameter = self.d.userParameters.itemByName(name)
        if parameter is None:
            raise RuntimeError('Missing parameter: '+name)
        self.log('parameter_edit_start',context=context,parameter=name,expression=expression)
        if not self.d.modifyParameters([parameter],[vi(expression)]):
            raise RuntimeError('Fusion modifyParameters rejected expression for '+name+': '+expression)
        self.log('parameter_edit_completed',context=context,parameter=name,expression=parameter.expression)

    def sweep(self, baseline_report=None):
        baseline = baseline_report if baseline_report is not None else self.verify(context='sweep_baseline')
        results = []
        self.sweep_results = []
        # Exercise independent dimensional, wall, clearance and lip dependencies.
        trials = [('wallThickness','1.80 mm'),('fitClearance','0.40 mm'),
                                 ('phoneWidth','72.00 mm'),('phoneHeight','148.00 mm'),
                                 ('phoneThickness','8.00 mm'),('backThickness','1.60 mm'),
                                 ('buttonClearance','0.40 mm'),('cameraClearance','0.60 mm'),
                                 ('cornerRadius','17.50 mm'),('retentionInset','0.80 mm'),
                                 ('cutoutRadius','1.20 mm'),('cutoutOverrun','1.20 mm')]
        for index,(name, expression) in enumerate(trials,1):
            p = self.d.userParameters.itemByName(name)
            if p is None:
                raise RuntimeError('Missing sweep parameter: '+name)
            original = p.expression
            entry = dict(step=index,parameter=name,trial_expression=expression,original_expression=original,status='started')
            self.sweep_results.append(entry)
            trial_error, restore_error = None, None
            try:
                self.log('parameter_trial',step=index,parameter=name,expression=expression,original=original,
                         baseline_parameters=baseline['parameter_snapshot'],baseline_bbox_mm=baseline['measured_bbox_mm'])
                self.set_parameter_expression(name,expression,f'sweep {index}: trial')
                applied = self.parameter_snapshot()
                entry['applied_parameters'] = applied
                entry['expected_bbox_mm'] = self.expected_dimensions(applied)
                self.log('parameter_trial_applied',step=index,parameter=name,parameters=applied,
                         expected_bbox_mm=entry['expected_bbox_mm'])
                result = self.verify(context=f'sweep {index}: {name}={expression}',
                                     sweep_step=dict(step=index,parameter=name,expression=expression,phase='trial'))
                entry['trial_validation'] = result
                entry['status'] = 'trial_passed'
            except Exception as exc:
                trial_error = exc
                entry['status'],entry['trial_error'] = 'trial_failed',traceback.format_exc()
                self.log('parameter_trial_failed',step=index,parameter=name,error=str(exc),
                         traceback=entry['trial_error'])
            finally:
                try:
                    # Reacquire after recompute; restore the original expression,
                    # never just a numeric value which could break dependencies.
                    self.set_parameter_expression(name,original,f'sweep {index}: restore')
                    restored = self.verify(context=f'sweep {index}: restore {name}',
                                           sweep_step=dict(step=index,parameter=name,expression=original,phase='restore'))
                    self.check_restored(baseline,restored)
                    entry['restored_validation'],entry['restoration_ok'] = restored,True
                    self.log('parameter_restored',step=index,parameter=name,expression=original,
                             parameters=restored['parameter_snapshot'],actual_bbox_mm=restored['measured_bbox_mm'],
                             expected_bbox_mm=restored['expected_bbox_mm'],all_geometry_checks_passed=True)
                except Exception as exc:
                    restore_error = exc
                    entry['restoration_ok'],entry['restoration_error'] = False,traceback.format_exc()
                    entry['status'] = 'trial_and_restoration_failed' if trial_error is not None else 'restoration_failed'
                    self.log('parameter_restore_failed',step=index,parameter=name,error=str(exc),
                             traceback=entry['restoration_error'])
                try:
                    self.save_sweep_results()
                except Exception as exc:
                    entry['report_write_error'] = str(exc)
                    self.log('sweep_report_write_failed',step=index,error=str(exc))
                    if trial_error is None and restore_error is None:
                        raise
            if trial_error is not None and restore_error is not None:
                raise RuntimeError(f'Sweep {name} failed: {trial_error}; restoration ALSO failed: {restore_error}.\n'
                                   +entry['trial_error']+'\nRestoration:\n'+entry['restoration_error']) from trial_error
            if restore_error is not None:
                raise RuntimeError(f'Sweep {name} could not restore the baseline: {restore_error}') from restore_error
            if trial_error is not None:
                raise trial_error
            entry['status'] = 'passed_and_restored'
            results.append(dict(parameter=name,trial=expression,bbox_mm=result['measured_bbox_mm'],
                                expected_bbox_mm=result['expected_bbox_mm'],
                                restored_bbox_mm=restored['measured_bbox_mm']))
            self.save_sweep_results()
        return results


def run(context):
    app, ui, output, diagnostic_log = None, None, None, None
    try:
        output = HERE.parent/'exports'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        output.mkdir(parents=True,exist_ok=False)
        diagnostic_log = DiagnosticLog(output/'diagnostics.jsonl')
        diagnostic_log.emit('run_started',script=str(Path(__file__).resolve()))
        app = adsk.core.Application.get()
        ui = app.userInterface
        diagnostic_log.emit('fusion_version',version=app.version)
        data = json.loads((HERE/'drawing_data.json').read_text())
        if max(data['max_sampled_spline_to_pdf_mm'],data['max_sampled_pdf_to_spline_mm']) > .02:
            raise RuntimeError('Source profile deviates from PDF by more than 0.02 mm')
        # A separate document is the idempotency boundary. Never switch an existing
        # user's designType, remove features, or overwrite global User Parameters.
        doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            raise RuntimeError('No Fusion Design product')
        design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        root = design.rootComponent
        doc.name = MODEL_NAME
        for name,expr,units,comment in specs.PARAMETERS:
            if not design.unitsManager.isValidExpression(expr,units):
                raise RuntimeError('Invalid Fusion expression for '+name+': '+expr)
            if not design.userParameters.add(name,vi(expr),units,comment):
                raise RuntimeError('Cannot add user parameter '+name)
        occurrence = root.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        comp = occurrence.component
        comp.name = MODEL_NAME
        root.attributes.add('iphone16_case','drawing_sha256',data['source_sha256'])
        root.attributes.add('iphone16_case','status','PROTOTYPE — Fusion run and physical fitting required')
        b = Builder(design,comp,data,diagnostic_log)
        b.build()
        report = b.verify(context='baseline_after_build')
        (output/'baseline_validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        report['parameter_sweep'] = b.sweep(baseline_report=report) if RUN_PARAMETER_SWEEP else 'not run'
        report['restored_model'] = b.verify(context='final_restored_model')
        report['app_version'] = app.version
        report['source_sha256'] = data['source_sha256']
        report['spline_deviation_mm'] = max(data['max_sampled_spline_to_pdf_mm'],data['max_sampled_pdf_to_spline_mm'])
        report['parameters'] = {p.name:p.expression for p in design.userParameters}
        root.attributes.add('iphone16_case','status','NATIVE CHECKS PASSED — PROTOTYPE; physical fitting not tested')
        if EXPORT_ON_SUCCESS:
            manager = design.exportManager
            filenames = {ext:f'{MODEL_NAME}.{ext}' for ext in ('f3d','step','3mf','stl')}
            options = [manager.createFusionArchiveExportOptions(str(output/filenames['f3d']),root),
                       manager.createSTEPExportOptions(str(output/filenames['step']),comp),
                       manager.createC3MFExportOptions(b.body,str(output/filenames['3mf'])),
                       manager.createSTLExportOptions(b.body,str(output/filenames['stl']))]
            for opt in options:
                if not opt:
                    raise RuntimeError('Export options unavailable')
                if hasattr(opt,'meshRefinement'):
                    opt.meshRefinement = adsk.fusion.MeshRefinementSettings.MeshRefinementHigh
                    opt.sendToPrintUtility = False
                if hasattr(opt,'unitType'):
                    opt.unitType = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
                if not manager.execute(opt):
                    raise RuntimeError('Export failed: '+str(opt))
            report['exports'] = list(filenames.values())
        (output/'validation.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
        diagnostic_log.emit('run_completed',validation=str(output/'validation.json'))
        app.activeViewport.fit()
        ui.messageBox('TPU fitting prototype created in a NEW document.\nNative checks passed; physical fit is NOT verified.\n\nFiles and report:\n'+str(output)+'\n\nSave this document to your iPhone 16 Case project.','iPhone 16 Case')
    except Exception:
        error = traceback.format_exc()
        if diagnostic_log:
            diagnostic_log.emit('run_failed',traceback=error)
        if output:
            (output/'FAILED.txt').write_text(error)
        if ui:
            ui.messageBox('Build stopped. Existing documents were not edited.\nThe new document is retained for inspection.\nNo successful validation is claimed.\n\nDiagnostics: '+str(output)+'\n\n'+error,'iPhone 16 Case — error')
        else:
            raise
