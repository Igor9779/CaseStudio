"""Extract the actual 1.2.2 failing operation prefix; no CAD emulation."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('spline_plan', ROOT/'FusionSplineExperiment/experiment_plan.py')
plan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(plan)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract(run, source):
    rows = [json.loads(line) for line in (run/'diagnostics.jsonl').read_text().splitlines()]
    failure = json.loads((run/'control_dimension_failures.json').read_text())[-1]
    start = next(row for row in rows if row['event'] == 'run_started')
    for name, expected in start['script_sha256'].items():
        if digest(source/name) != expected:
            raise ValueError('Source no longer matches the native run: ' + name)
    data = json.loads((source/'drawing_data.json').read_text())
    count = len(data['bezier_segments_mm'])
    shapes = plan.polygons(data)
    failed_span, failed_control = plan.label_indices(failure['label'], count)
    events, frames = [], []
    for row in rows:
        event = row['event']
        if event == 'control_frame_created':
            frame = dict(span=row['span'], controls_mm=[p['point']['position_mm'] for p in row['controls']],
                         expressions=shapes[row['span']-1])
            frames.append(frame)
            events.append(dict(operation='spline', span=row['span']))
        elif event == 'control_dimension_start':
            span, control = plan.label_indices(row['label'], count)
            if row['stage'] != 'create':
                raise ValueError('Unexpected formula assignment before recorded failure')
            events.append(dict(operation='dimension', span=span, control=control, axis=row['axis'],
                               expression=row['coordinate_expression']))
        elif event == 'control_dimensions_reused':
            span, control = plan.label_indices(row['label'], count)
            events.append(dict(operation='reuse', span=span, control=control))
        elif event == 'operation_start' and row['operation'] == 'outline connecting line':
            events.append(dict(operation='line', from_span=row['span']-1, to_span=row['span']))
        elif event == 'control_dimension_failed':
            break
    final = events[-1]
    if final != dict(operation='dimension', span=failed_span, control=failed_control,
                     axis=failure['axis'], expression=failure['coordinate_expression']):
        raise ValueError('The operation stream does not end at the diagnosed failure')
    if len(frames) != failed_span:
        raise ValueError('Missing native control frames')
    return dict(schema=1, source_run=run.name, generator_version=start['generator_version'],
                fusion_version=next(r['version'] for r in rows if r['event']=='fusion_version'),
                source_sha256=start['script_sha256'],
                evidence_sha256={name:digest(run/name) for name in
                                 ('diagnostics.jsonl', 'control_dimension_failures.json')},
                anchor_mm=next(r['anchor']['position_mm'] for r in rows if r['event']=='sketch_created'),
                failure=dict(span=failed_span, control=failed_control, axis=failure['axis'],
                             stage=failure['stage'], label=failure['label'], error=failure['error']),
                native_dimensions_created=sum(r['event']=='control_dimension_ok' for r in rows),
                native_dimension_attempts=sum(r['event']=='control_dimension_start' for r in rows),
                frames=frames, events=events)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run', type=Path, default=ROOT/'exports/20261109-161203-367289')
    parser.add_argument('--output', type=Path, default=ROOT/'FusionSplineExperiment/recorded_case.json')
    args = parser.parse_args()
    result = extract(args.run, ROOT/'FusionIPhone16Case')
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
    print(f"Extracted {len(result['frames'])} splines and {result['native_dimension_attempts']} dimension attempts")
