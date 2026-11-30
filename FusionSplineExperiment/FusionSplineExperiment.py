"""Run inside Fusion: isolated native experiments, NEVER the case generator.

Each case gets a NEW document, retained for inspection. Expected CAD failures
are recorded per case; they do not qualify an architecture or a finished case.
See README_RU.md in this directory. No production source file is modified.
"""
from datetime import datetime
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import re
import traceback

import adsk.core
import adsk.fusion


HERE = Path(__file__).resolve().parent
SOURCE = HERE.parent/'FusionIPhone16Case'
TOLERANCE_CM = 1e-6  # Exactly the production tolerance; not a solver workaround.
# Empty means all ten cases. To inspect only one: ('inherited_xy',).
ONLY_CASES = ()


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def point_mm(xyz):
    return adsk.core.Point3D.create(*[v/10 for v in xyz])


def vi(expression):
    return adsk.core.ValueInput.createByString(expression)


def identity(entity):
    if entity is None:
        return None
    result = {}
    for name in ('objectType', 'entityToken'):
        try:
            result[name] = getattr(entity, name)
        except Exception as exc:
            result[name+'_error'] = str(exc)
    return result


def typed(entity):
    name = entity.objectType.split('::')[-1]
    cast = getattr(getattr(adsk.fusion, name, None), 'cast', None)
    return (cast(entity) or entity) if cast else entity


def dimension_info(item):
    item = typed(item)
    parameter = item.parameter
    return dict(identity(item), is_driving=item.isDriving,
                orientation=str(getattr(item, 'orientation', None)),
                expression=parameter.expression, name=parameter.name,
                native_value_internal=parameter.value,
                entity_one=identity(getattr(item, 'entityOne', None)),
                entity_two=identity(getattr(item, 'entityTwo', None)))


def constraint_info(item):
    item = typed(item)
    return dict(identity(item), entities={name:identity(entity) for name in
        ('point', 'pointOne', 'pointTwo', 'entity', 'line', 'lineOne', 'lineTwo',
         'curveOne', 'curveTwo') if (entity := getattr(item, name, None)) is not None})


def point_info(p):
    result = identity(p)
    for name in ('isValid', 'isFixed', 'isReference', 'isFullyConstrained'):
        try:
            result[name] = getattr(p, name)
        except Exception as exc:
            result[name+'_error'] = str(exc)
    try:
        g = p.geometry
        result['position_mm'] = [g.x*10, g.y*10, g.z*10]
    except Exception as exc:
        result['position_error'] = str(exc)
    return result


class Log:
    def __init__(self, folder, case):
        self.path, self.case = folder/'diagnostics.jsonl', case

    def emit(self, event, **fields):
        with self.path.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(dict(time=datetime.now().isoformat(timespec='milliseconds'),
                                         case=self.case, event=event, **fields),
                                    ensure_ascii=False, default=str)+'\n')
            stream.flush()


class Probe:
    def __init__(self, app, case, fixture, specs, coordinates, log):
        self.log, self.fixture, self.coordinates = log, fixture, coordinates
        self.refs, self.points, self.curves, self.bindings = {}, {}, {}, []
        self.attempts, self.accepted, self.observations = [], [], []
        self.diagnostics_complete = True
        self.doc = app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
        self.doc.name = 'Spline experiment - '+case['name']
        self.design = adsk.fusion.Design.cast(app.activeProduct)
        if self.design is None:
            raise RuntimeError('No Design product in the new experiment document')
        self.design.designType = adsk.fusion.DesignTypes.ParametricDesignType
        self.design.fusionUnitsManager.distanceDisplayUnits = adsk.fusion.DistanceUnits.MillimeterDistanceUnits
        # Same parameter insertion order/component/anchor as the recorded run.
        for name, expression, units, comment in specs.PARAMETERS:
            if self.design.userParameters.add(name, vi(expression), units, comment) is None:
                raise RuntimeError('Cannot create experiment parameter: '+name)
        occurrence = self.design.rootComponent.occurrences.addNewComponent(adsk.core.Matrix3D.create())
        self.component = occurrence.component
        self.component.name = case['name']
        self.sketch = self.remember(self.component.sketches.add(self.component.xYConstructionPlane))
        self.sketch.name = 'Native cubic probe'
        self.sketch.isComputeDeferred = False
        if (abs(self.sketch.xDirection.x-1)>1e-6 or abs(self.sketch.yDirection.y-1)>1e-6):
            raise RuntimeError('Experiment requires the recorded +X/+Y sketch basis')
        self.anchor = self.remember(self.sketch.sketchPoints.add(point_mm(fixture['anchor_mm'])))
        self.anchor.isFixed = True
        self.log.emit('case_document_created', document=self.doc.name, anchor=point_info(self.anchor))

    def remember(self, entity):
        self.refs[id(entity)] = (entity, entity.entityToken)
        return entity

    def fresh(self, entity):
        token = self.refs[id(entity)][1]
        found = list(self.design.findEntityByToken(token))
        if len(found)!=1 or not found[0].isValid:
            raise RuntimeError('Cannot resolve one current experiment entity')
        current = type(entity).cast(found[0])
        if current is None:
            raise RuntimeError('Resolved experiment entity changed API type')
        # Tokens resolve objects; they are never compared to infer identity.
        self.refs[id(current)] = (current, token)
        return current

    def snapshot(self, span, control):
        p = self.points[(span, control)]
        errors = []
        def attached(entity):
            record = identity(entity)
            try:
                record['constraints'] = [constraint_info(c) for c in entity.geometricConstraints]
                record['dimensions'] = [dimension_info(d) for d in entity.sketchDimensions]
            except Exception as exc:
                record['read_error'] = str(exc)
                errors.append(dict(entity=identity(entity), error=str(exc)))
            return record
        result = dict(point=point_info(p), attached=attached(p))
        try:
            result['connected_entities'] = [attached(e) for e in p.connectedEntities]
            result['sketch_constraint_count'] = self.sketch.geometricConstraints.count
            result['sketch_dimensions'] = [dimension_info(d) for d in self.sketch.sketchDimensions]
            frames = []
            # Include every owning frame, particularly the preceding shared cubic.
            for index, curve in self.curves.items():
                if not any(q==p for q in curve.controlPoints):
                    continue
                frames.append(dict(span=index, spline=attached(curve),
                    controls=[dict(attached(q), **point_info(q)) for q in curve.controlPoints],
                    is_control_frame_displayed=curve.isControlFrameDisplayed,
                    lines=[dict(attached(line), start=point_info(line.startSketchPoint),
                                end=point_info(line.endSketchPoint)) for line in curve.controlFrameLines]))
            result['control_frames'] = frames
        except Exception as exc:
            errors.append(dict(error=str(exc)))
        result['read_errors'], result['complete'] = errors, not errors
        if errors:
            self.diagnostics_complete = False
        return result

    def dimension_action(self, span, control, axis, expression, stage, action):
        if hasattr(self.sketch, 'compute') and not self.sketch.compute():
            raise RuntimeError('Sketch constraint-status analysis failed')
        context = dict(span=span, control=control, axis=axis, stage=stage,
                       coordinate_expression=expression, target_expression=f'({expression}) + 200 mm',
                       dimension_type='HorizontalDistance' if axis=='x' else 'VerticalDistance')
        self.attempts.append(context)
        self.log.emit('dimension_start', **context, before=self.snapshot(span, control))
        try:
            result = action()
            if result is None or result is False:
                raise RuntimeError('Fusion returned no result')
            if stage=='create':
                self.remember(result)
                if not result.isDriving:
                    raise RuntimeError('Fusion returned a non-driving dimension')
            self.log.emit('dimension_accepted', **context, after=self.snapshot(span, control),
                          dimension=dimension_info(result) if stage=='create' else None)
            self.accepted.append(context)
            return result
        except Exception as exc:
            self.log.emit('dimension_rejected', **context, error=str(exc),
                          after=self.snapshot(span, control), traceback=traceback.format_exc())
            raise

    def dimension(self, span, control, axis, expression):
        p = self.points[(span, control)]
        if min(p.geometry.x-self.anchor.geometry.x, p.geometry.y-self.anchor.geometry.y)<=TOLERANCE_CM:
            raise RuntimeError('Control left the recorded positive dimension branch')
        orientation = (adsk.fusion.DimensionOrientations.HorizontalDimensionOrientation if axis=='x'
                       else adsk.fusion.DimensionOrientations.VerticalDimensionOrientation)
        dimension = self.dimension_action(span, control, axis, expression, 'create',
            lambda: self.sketch.sketchDimensions.addDistanceDimension(self.anchor, p, orientation,
                adsk.core.Point3D.create(p.geometry.x+.1, p.geometry.y+.1, 0), True))
        binding = dict(span=span, control=control, axis=axis, expression=expression, dimension=dimension)
        self.bindings.append(binding)
        return binding

    def assign(self, binding):
        def action():
            dim = binding['dimension']
            dim.parameter.expression = f"({binding['expression']}) + 200 mm"
            if not dim.isDriving:
                raise RuntimeError('Dimension ceased driving after expression assignment')
            return True
        self.dimension_action(binding['span'], binding['control'], binding['axis'],
                              binding['expression'], 'assign', action)

    def add_spline(self, frame, positions=None, existing=None):
        span = frame['span']
        xyzs = frame['controls_mm'] if positions is None else positions
        existing = {} if existing is None else existing
        inputs = [existing[i] if i in existing else point_mm(xyz) for i, xyz in enumerate(xyzs)]
        self.log.emit('spline_start', span=span, input_points_mm=xyzs, reused_controls=list(existing))
        try:
            curve = self.sketch.sketchCurves.sketchControlPointSplines.add(
                inputs, adsk.fusion.SplineDegrees.SplineDegreeThree)
            if curve is None:
                raise RuntimeError('No native cubic returned')
            self.curves[span] = self.remember(curve)
            controls = list(curve.controlPoints)
            if len(controls)!=4:
                raise RuntimeError('Expected exactly four native controls')
            for i, p in enumerate(controls):
                self.points[(span, i+1)] = self.remember(p)
                if i in existing and p!=existing[i]:
                    raise RuntimeError('Spline replaced its supplied SketchPoint control')
                if p.geometry.distanceTo(point_mm(xyzs[i]))>TOLERANCE_CM:
                    raise RuntimeError('Spline constructor changed a recorded control position')
            self.log.emit('spline_created', span=span,
                          controls=[self.snapshot(span, i) for i in range(1, 5)])
            return controls
        except Exception:
            self.log.emit('spline_failed', span=span, traceback=traceback.format_exc())
            raise

    def value(self, expression):
        # These control formulas depend only on three literal base parameters.
        # Expand their CURRENT definitions, avoiding bare-name evaluation, which
        # produced stale results in earlier native generator runs.
        def replace(match):
            name = match.group(0)
            if name not in ('phoneWidth', 'phoneHeight', 'cornerRadius'):
                return name
            parameter = self.design.userParameters.itemByName(name)
            return '('+parameter.expression+')'
        expanded = re.sub(r'\b[A-Za-z_][A-Za-z_0-9]*\b', replace, expression)
        units = self.design.unitsManager
        if not units.isValidExpression(expanded, 'mm'):
            raise RuntimeError('Invalid expanded control expression: '+expanded)
        value = units.evaluateExpression(expanded, 'mm')
        if not math.isfinite(value):
            raise RuntimeError('Non-finite control expression')
        return value

    def target_positions(self, frame):
        return [[10*self.value(e['x']), 10*self.value(e['y']), 0] for e in frame['expressions']]

    def verify_curve(self, frame, phase, parametric):
        timeline = self.design.timeline
        if timeline.markerPosition!=timeline.count and not timeline.moveToEnd():
            raise RuntimeError('Cannot reach the timeline end')
        if timeline.markerPosition!=timeline.count or not self.design.computeAll():
            raise RuntimeError('Native full recompute failed')
        self.sketch, self.anchor = self.fresh(self.sketch), self.fresh(self.anchor)
        self.curves = {i:self.fresh(c) for i, c in self.curves.items()}
        self.points = {key:self.fresh(p) for key, p in self.points.items()}
        for binding in self.bindings:
            binding['dimension'] = self.fresh(binding['dimension'])
            if not binding['dimension'].isDriving:
                raise RuntimeError('A driving dimension was lost during recompute')
            if parametric and not self.coordinates.coordinate_key(binding['dimension'].parameter.expression)==self.coordinates.coordinate_key(
                    f"({binding['expression']}) + 200 mm"):
                raise RuntimeError('A symbolic dimension expression was lost')
        if hasattr(self.sketch, 'compute') and not self.sketch.compute():
            raise RuntimeError('Native constraint-status analysis failed')
        if self.sketch.healthState!=adsk.fusion.FeatureHealthStates.HealthyFeatureHealthState:
            raise RuntimeError('Unhealthy experiment sketch: '+self.sketch.errorOrWarningMessage)
        curve = self.curves[frame['span']]
        controls = list(curve.controlPoints)
        expected = self.target_positions(frame) if parametric else frame['controls_mm']
        deviations = []
        for i, (p, xyz) in enumerate(zip(controls, expected), 1):
            if p!=self.points[(frame['span'], i)]:
                raise RuntimeError('The dimensioned control is no longer the native control')
            deviations.append(10*p.geometry.distanceTo(point_mm(xyz)))
        g = curve.geometry
        if g.degree!=3 or g.controlPointCount!=4 or len(controls)!=4:
            raise RuntimeError('The native curve is no longer one four-control cubic')
        if g.isRational:
            ok, _, _, _, _, weights, _ = g.getData()
            if not ok or len(weights)!=4 or any(abs(w-weights[0])>1e-12 for w in weights):
                raise RuntimeError('Native cubic has unexpected rational weights')
        ok, begin, end = g.evaluator.getParameterExtents()
        if not ok or end<=begin:
            raise RuntimeError('Invalid native parameter extents')
        ok, samples = g.evaluator.getPointsAtParameters([begin+(end-begin)*i/16 for i in range(17)])
        if not ok or len(samples)!=17:
            raise RuntimeError('Cannot read native cubic samples')
        sample_errors = [10*p.distanceTo(point_mm(self.coordinates.cubic_point(expected, i/16)))
                         for i, p in enumerate(samples)]
        observation = dict(phase=phase, expected_mm=expected,
                           controls=[point_info(p) for p in controls],
                           max_control_error_mm=max(deviations), max_sample_error_mm=max(sample_errors),
                           native_fully_constrained=self.sketch.isFullyConstrained,
                           parameters={name:self.design.userParameters.itemByName(name).expression
                                       for name in ('phoneWidth', 'phoneHeight', 'cornerRadius')})
        self.observations.append(observation)
        self.log.emit('native_curve_observed', **observation)
        if (not all(math.isfinite(v) for v in deviations+sample_errors) or
                max(deviations+sample_errors)>10*TOLERANCE_CM):
            raise RuntimeError('Native control/cubic accuracy check failed')
        if parametric and (not self.sketch.isFullyConstrained or not self.diagnostics_complete):
            raise RuntimeError('Parametric probe is not fully constrained or diagnostics are incomplete')
        return observation

    def parameter_trials(self, frame, trials):
        baseline = self.verify_curve(frame, 'baseline', True)
        for name, expression in trials:
            original = self.design.userParameters.itemByName(name).expression
            trial_error = restore_error = None
            try:
                self.edit_parameter(name, expression)
                self.verify_curve(frame, 'trial '+name+'='+expression, True)
            except Exception as exc:
                trial_error = exc
                self.log.emit('trial_failed', parameter=name, error=str(exc), traceback=traceback.format_exc())
            finally:
                try:
                    self.edit_parameter(name, original)
                    restored = self.verify_curve(frame, 'restore '+name, True)
                    if any(math.dist(a['position_mm'], b['position_mm'])>10*TOLERANCE_CM
                           for a, b in zip(baseline['controls'], restored['controls'])):
                        raise RuntimeError('Restored native cubic differs from the baseline')
                except Exception as exc:
                    restore_error = exc
                    self.log.emit('restoration_failed', parameter=name, error=str(exc), traceback=traceback.format_exc())
            if trial_error is not None or restore_error is not None:
                raise RuntimeError(f'Native trial failed: {trial_error}; restoration error: {restore_error}')

    def edit_parameter(self, name, expression):
        parameter = self.design.userParameters.itemByName(name)
        wanted = self.design.unitsManager.evaluateExpression(expression, 'mm')
        self.log.emit('parameter_edit_start', parameter=name, expression=expression)
        if not self.design.modifyParameters([parameter], [vi(expression)]):
            raise RuntimeError('Native parameter edit rejected: '+name)
        parameter = self.design.userParameters.itemByName(name)
        if (abs(parameter.value-wanted)>TOLERANCE_CM or
                self.coordinates.coordinate_key(parameter.expression)!=self.coordinates.coordinate_key(expression)):
            raise RuntimeError('Native parameter value/expression did not update: '+name)
        self.log.emit('parameter_edit_completed', parameter=name, expression=parameter.expression,
                      native_value_internal=parameter.value)


def run_case(probe, case, fixture, plan):
    frame = fixture['frames'][fixture['failure']['span']-1]
    span = frame['span']
    if case['kind']=='prefix':
        cache = {}
        def key(e):
            return (probe.coordinates.coordinate_key(e['x']), probe.coordinates.coordinate_key(e['y']))
        for event in fixture['events']:
            operation = event['operation']
            f = fixture['frames'][event.get('span', 1)-1]
            if operation=='spline':
                existing = {i:cache[key(e)] for i, e in enumerate(f['expressions']) if key(e) in cache}
                controls = probe.add_spline(f, existing=existing)
                cache.update({key(e):p for e, p in zip(f['expressions'], controls)})
            elif operation=='dimension':
                probe.dimension(event['span'], event['control'], event['axis'], event['expression'])
            elif operation=='reuse':
                if probe.points[(event['span'], event['control'])]!=cache[key(f['expressions'][event['control']-1])]:
                    raise RuntimeError('Recorded shared endpoint identity was lost')
                probe.log.emit('shared_control_reused', **event)
            elif operation=='line':
                line = probe.sketch.sketchCurves.sketchLines.addByTwoPoints(
                    probe.points[(event['from_span'], 4)], probe.points[(event['to_span'], 1)])
                if line is None:
                    raise RuntimeError('Recorded connecting line failed')
                probe.log.emit('connecting_line_created', **event)
            else:
                raise ValueError('Unknown fixture operation: '+operation)
        # The recording stops at the rejected X call. Accepting this prefix does
        # NOT mean that the following Y, all 176 dimensions, or Offset succeeded.
        return dict(scope='exact recorded prefix only',
                    recorded_rejection_reproduced=False, complete_coordinate_system=False)
    if case['kind']=='minimal':
        existing = {}
        if case.get('inherited'):
            p = probe.remember(probe.sketch.sketchPoints.add(point_mm(frame['controls_mm'][0])))
            probe.points[(span, 1)] = p
            for axis in ('x', 'y'):
                probe.dimension(span, 1, axis, frame['expressions'][0][axis])
            existing[0] = p
        probe.add_spline(frame, existing=existing)
        for control, axis in plan.case_dimensions(case):
            probe.dimension(span, control, axis, frame['expressions'][control-1][axis])
        probe.verify_curve(frame, 'recorded staging shape', False)
        return dict(scope='four recorded staging controls only',
                    complete_coordinate_system='omit' not in case,
                    deliberately_underconstrained='omit' in case)
    positions = probe.target_positions(frame)
    if case['kind']=='target':
        probe.add_spline(frame, positions=positions)
        for control, axis in plan.dimensions('xy', [1, 2, 3, 4]):
            probe.dimension(span, control, axis, frame['expressions'][control-1][axis])
        for binding in probe.bindings:
            probe.assign(binding)
    elif case['kind']=='support':
        existing = {}
        # Independent support points own coordinates BEFORE the cubic exists.
        # Test actual entity reuse, not just coincident-looking coordinates.
        for i, xyz in enumerate(positions, 1):
            p = probe.remember(probe.sketch.sketchPoints.add(point_mm(xyz)))
            probe.points[(span, i)] = p
            existing[i-1] = p
            for axis in ('x', 'y'):
                binding = probe.dimension(span, i, axis, frame['expressions'][i-1][axis])
                probe.assign(binding)
        probe.add_spline(frame, positions=positions, existing=existing)
    else:
        raise ValueError(case['kind'])
    probe.parameter_trials(frame, plan.TRIALS)
    return dict(scope='four factory controls with three native edits and restores only',
                complete_coordinate_system=True, native_parameter_trials_completed=3,
                full_contour_offset_body_sweep_verified=False)


def run(context):
    app, output = None, None
    try:
        app = adsk.core.Application.get()
        plan = module('iphone_spline_experiment_plan', HERE/'experiment_plan.py')
        fixture = json.loads((HERE/'recorded_case.json').read_text(encoding='utf-8'))
        before = {name:sha(SOURCE/name) for name in fixture['source_sha256']}
        if before!=fixture['source_sha256']:
            raise RuntimeError('Production sources differ from the recorded experiment. Regenerate the fixture explicitly.')
        specs = module('iphone_spline_experiment_specs', SOURCE/'specs.py')
        coordinates = module('iphone_spline_experiment_coordinates', SOURCE/'sketch_coordinates.py')
        cases = [case for case in plan.CASES if not ONLY_CASES or case['name'] in ONLY_CASES]
        if not cases or set(ONLY_CASES)-{case['name'] for case in plan.CASES}:
            raise ValueError('Unknown or empty experiment selection')
        output = HERE.parent/'experiments'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        output.mkdir(parents=True, exist_ok=False)
        report = dict(execution_environment='Autodesk Fusion API', fusion_version=app.version,
                      experiment_sha256={name:sha(HERE/name) for name in
                                         ('FusionSplineExperiment.py', 'experiment_plan.py', 'recorded_case.json')},
                      source_run=fixture['source_run'], source_sha256=before, cases=[],
                      selected_architecture=None, production_integration_performed=False,
                      full_contour_offset_body_13_step_sweep='NOT_EXECUTED')
        path = output/'results.json'
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        for case in cases:
            log = Log(output, case['name'])
            entry = dict(case=case, status='started')
            report['cases'].append(entry)
            probe = None
            try:
                log.emit('case_started', fixture_failure=fixture['failure'])
                probe = Probe(app, case, fixture, specs, coordinates, log)
                entry['document'] = probe.doc.name
                entry.update(run_case(probe, case, fixture, plan))
                entry['status'] = 'calls_and_scoped_checks_completed'
            except Exception as exc:
                entry.update(status='failed', error=str(exc), traceback=traceback.format_exc())
                # A rejection is an experimental observation; always keep it in
                # results. Never treat every failed prefix as the same failure.
                last = probe.attempts[-1] if probe and probe.attempts else None
                entry['last_dimension_attempt'] = last
                entry['recorded_rejection_reproduced'] = bool(case['kind']=='prefix' and last and
                    all(last[k]==fixture['failure'][k] for k in ('span', 'control', 'axis', 'stage')) and
                    'VCS_SKETCH_OVER_CONSTRAINTS' in str(exc))
                log.emit('case_failed', result=entry)
            finally:
                if probe:
                    entry.update(dimension_action_attempt_count=len(probe.attempts),
                                 dimension_action_accept_count=len(probe.accepted),
                                 accepted_creation_count=sum(a['stage']=='create' for a in probe.accepted),
                                 accepted_dimension_slots=probe.accepted,
                                 diagnostics_complete=probe.diagnostics_complete,
                                 observations=probe.observations)
                report['source_files_unchanged'] = before=={name:sha(SOURCE/name) for name in before}
                path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            log.emit('case_finished', status=entry['status'])
        report['experiment_completed'] = True
        path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        app.userInterface.messageBox(
            'Нативный эксперимент завершён; отказы отдельных проб сохранены.\n'
            'Архитектура генератора ещё не выбрана и не изменена.\n'
            'Полный контур, Offset, тело и 13 шагов sweep здесь не проверяются.\n\n'+str(path),
            'Spline experiment')
    except Exception:
        error = traceback.format_exc()
        if output:
            (output/'FAILED.txt').write_text(error, encoding='utf-8')
        if app:
            app.userInterface.messageBox(error, 'Spline experiment — error')
        else:
            raise
