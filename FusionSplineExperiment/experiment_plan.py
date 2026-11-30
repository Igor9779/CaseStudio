"""Pure experiment inputs/orders. This module does not emulate Fusion's solver."""
import re


def polygons(data):
    """The unchanged 1.2.2 factory contour expressions, in creation order."""
    def scale(n):
        return '0 mm' if abs(n) < 1e-12 else f'({n:.12g}/17.4)*cornerRadius'
    transforms = [
        lambda a, b: (f'phoneWidth-({scale(a)})', scale(b)),
        lambda a, b: (f'phoneWidth-({scale(b)})', f'phoneHeight-({scale(a)})'),
        lambda a, b: (scale(a), f'phoneHeight-({scale(b)})'),
        lambda a, b: (scale(b), scale(a)),
    ]
    return [[dict(x=x, y=y, label=f'corner {corner}, Bezier {span}, control {i}')
             for i, (x, y) in enumerate([transform(a, b) for a, b in bezier], 1)]
            for corner, transform in enumerate(transforms, 1)
            for span, bezier in enumerate(data['bezier_segments_mm'], 1)]


def label_indices(label, spans_per_corner):
    match = re.fullmatch(r'corner (\d+), Bezier (\d+), control (\d+)', label)
    if match is None:
        raise ValueError('Unknown native control label: ' + label)
    corner, span, control = map(int, match.groups())
    return (corner - 1) * spans_per_corner + span, control


def dimensions(order, controls):
    if order == 'xy':
        return [(i, axis) for i in controls for axis in ('x', 'y')]
    if order == 'yx':
        return [(i, axis) for i in controls for axis in ('y', 'x')]
    if order == 'axes_first':
        return [(i, axis) for axis in ('x', 'y') for i in controls]
    if order == 'end_first':
        return [(i, axis) for i in reversed(controls) for axis in ('x', 'y')]
    raise ValueError(order)


CASES = [
    dict(name='isolated_xy', kind='minimal', order='xy', inherited=False),
    dict(name='inherited_xy', kind='minimal', order='xy', inherited=True),
    dict(name='inherited_yx', kind='minimal', order='yx', inherited=True),
    dict(name='inherited_axes_first', kind='minimal', order='axes_first', inherited=True),
    dict(name='inherited_end_first', kind='minimal', order='end_first', inherited=True),
    # These two deliberately incomplete systems diagnose rank. They can NEVER
    # qualify as a production architecture, even if every attempted call succeeds.
    dict(name='inherited_omit_end_x', kind='minimal', order='xy', inherited=True, omit=(4, 'x')),
    dict(name='inherited_omit_end_y', kind='minimal', order='xy', inherited=True, omit=(4, 'y')),
    dict(name='recorded_prefix', kind='prefix'),
    dict(name='direct_target_xy', kind='target'),
    dict(name='support_before_spline', kind='support'),
]


def case_dimensions(case):
    controls = [2, 3, 4] if case.get('inherited') else [1, 2, 3, 4]
    return [slot for slot in dimensions(case.get('order', 'xy'), controls)
            if slot != case.get('omit')]


TRIALS = [('phoneWidth', '72.00 mm'), ('phoneHeight', '148.00 mm'),
          ('cornerRadius', '17.50 mm')]
