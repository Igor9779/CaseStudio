"""Extract the supplied drawing and recover a C1 cubic corner through Apple ordinates.

Run with the project venv. The Fusion script itself has no third-party dependencies.
The line indices are tied to the SHA256 recorded in the resulting JSON, not to other
versions of Apple's online PDF. PDF stroke width is not a dimensional tolerance.
"""
from pathlib import Path
import hashlib
import json
import numpy as np
import pymupdf

if __package__:
    from .iphone16_drawing import drawing_pdf
else:
    from iphone16_drawing import drawing_pdf

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_SHA256 = '61e491a19889a8ab002533480ba8b3669fcc6041760854f1bd1671e60099236f'
ANCHORS = np.array([[17.40, 0], [13.21, .04], [9.06, .59], [5.24, 2.29],
                    [2.29, 5.24], [.59, 9.06], [.04, 13.21], [0, 17.40]])


def distances_to_polyline(points, polyline):
    a, b = polyline[:-1], polyline[1:]
    ab = b-a
    nonzero = np.sum(ab*ab, axis=1) > 1e-20
    a, ab = a[nonzero], ab[nonzero]
    t = np.clip(np.sum((points[:, None]-a)*ab, axis=2)/np.sum(ab*ab, axis=1), 0, 1)
    return np.sqrt(np.min(np.sum((points[:, None]-a-t[:, :, None]*ab)**2, axis=2), axis=1))


def recover():
    pdf = drawing_pdf(Path.home()/'Desktop'/'iphone-16.pdf')
    if hashlib.sha256(pdf.read_bytes()).hexdigest() != EXPECTED_SHA256:
        raise ValueError('Different PDF revision: re-audit drawing/path indices before recovery')
    doc = pymupdf.open(pdf)
    for i, page in enumerate(doc):
        (ROOT/'analysis'/f'page-{i+1}-raw.txt').write_text(page.get_text())
    lines = doc[1].get_drawings()[279]['items'][502:546]
    assert all(it[0] == 'l' for it in lines)
    raw = np.array([[lines[0][1].x, lines[0][1].y]] + [[it[2].x, it[2].y] for it in lines])
    # Detail A: origin is its nominal outer-side/top intersection; each span = 17.40.
    origin = np.array([raw[-1, 0], raw[0, 1]])
    scale = np.array([(raw[0, 0]-origin[0])/17.4, (raw[-1, 1]-origin[1])/17.4])
    trace = (raw-origin)/scale
    trace[0], trace[-1] = ANCHORS[0], ANCHORS[-1]
    # Densify the original PDF polyline, preserving its piecewise-linear geometry.
    samples = np.concatenate([a+(b-a)*np.linspace(0, 1, 40, endpoint=False)[:, None]
                              for a, b in zip(trace[:-1], trace[1:])] + [trace[-1:]])
    arclength = np.r_[0, np.cumsum(np.linalg.norm(np.diff(samples, axis=0), axis=1))]
    ia = [int(np.argmin(np.linalg.norm(samples-a, axis=1))) for a in ANCHORS]
    times = arclength[ia]
    # Derivatives shared by adjacent spans give C1 continuity. End tangents align
    # with the straight housing sides. Exact Apple ordinates are interpolation nodes.
    basis = np.zeros((len(samples), 8))
    base = np.zeros_like(samples)
    for j in range(7):
        ids = np.arange(ia[j], ia[j+1]+1)
        h = times[j+1]-times[j]
        t = (arclength[ids]-times[j])/h
        h00, h10 = 2*t**3-3*t**2+1, t**3-2*t**2+t
        h01, h11 = -2*t**3+3*t**2, t**3-t**2
        basis[ids] = 0
        basis[ids, j], basis[ids, j+1] = h*h10, h*h11
        base[ids] = h00[:, None]*ANCHORS[j]+h01[:, None]*ANCHORS[j+1]
    derivatives = np.zeros((8, 2))
    derivatives[:7, 0] = np.linalg.lstsq(basis[:, :7], samples[:, 0]-base[:, 0], rcond=None)[0]
    derivatives[1:, 1] = np.linalg.lstsq(basis[:, 1:], samples[:, 1]-base[:, 1], rcond=None)[0]
    # Symmetrize the derivatives exactly. d(s) -> -swap(d(L-s)).
    derivatives = (derivatives-derivatives[::-1, ::-1])/2
    derivatives[0, 1] = derivatives[-1, 0] = 0
    h = np.diff(times)
    h = (h+h[::-1])/2
    # Keep every control polygon within its ordinate cell. This prevents an
    # unconstrained least-squares tangent from bulging outside the nominal size.
    secants = np.diff(ANCHORS, axis=0)/h[:, None]
    for i in range(8):
        adjacent = secants[max(0, i-1):min(7, i+1)]
        for axis in range(2):
            bound = 3*min(abs(adjacent[:, axis]))
            derivatives[i, axis] = np.sign(derivatives[i, axis])*min(abs(derivatives[i, axis]), bound)
    curves = np.array([[ANCHORS[i], ANCHORS[i]+derivatives[i]*h[i]/3,
                        ANCHORS[i+1]-derivatives[i+1]*h[i]/3, ANCHORS[i+1]] for i in range(7)])
    t = np.linspace(0, 1, 501)[:, None]
    dense = np.concatenate([(1-t)**3*c[0]+3*(1-t)**2*t*c[1]+3*(1-t)*t*t*c[2]+t**3*c[3]
                            for c in curves])
    residual = distances_to_polyline(dense, trace)
    reverse = distances_to_polyline(samples, dense)
    result = dict(source=str(pdf), source_sha256=hashlib.sha256(pdf.read_bytes()).hexdigest(),
                  source_page=2, source_detail='A', method='C1 cubic Hermite, exact dimensioned ordinates, least-squares tangents to PDF polyline',
                  units='mm', pdf_points_per_mm=scale.tolist(), anchors_mm=ANCHORS.tolist(),
                  pdf_trace_mm=trace.tolist(), bezier_segments_mm=curves.tolist(),
                  max_sampled_spline_to_pdf_mm=float(max(residual)),
                  max_sampled_pdf_to_spline_mm=float(max(reverse)),
                  sampling='501 points per Bezier; 40 points per PDF line; sampled deviation, NOT an Apple manufacturing tolerance')
    # Detail D camera plateau boundary chains (the original tapered transitions,
    # not an assumed pill). Verify the conservative capsule used by the prototype.
    items = doc[1].get_drawings()[284]['items']
    scale_d = (1064.493896484375-1038.4437255859375)/6.28
    origin_d = np.array([926.9747314453125,82.91265869140625])
    plateau = np.array([[p.x,p.y] for it in items[204:549] if it[0]=='l' for p in it[1:]])
    plateau = (plateau-origin_d)/scale_d
    closest_y = np.clip(plateau[:,1],13.62,31.34)
    radii = np.sqrt((plateau[:,0]-13.62)**2+(plateau[:,1]-closest_y)**2)
    result['plateau_envelope_check'] = dict(source_page=2,source_detail='D',
        sampled_boundary_points=len(plateau), maximum_distance_to_camera_center_segment_mm=float(max(radii)),
        chosen_envelope_radius_mm=12.55, mechanical_clearance_mm=.50,
        minimum_trace_margin_mm=float(13.05-max(radii)),
        note='A conservative mechanically verified envelope, not the exact plateau shape.')
    (ROOT/'FusionIPhone16Case'/'drawing_data.json').write_text(json.dumps(result, indent=2, allow_nan=False))
    print(json.dumps({k:v for k,v in result.items() if k not in ['pdf_trace_mm','bezier_segments_mm','anchors_mm']}, indent=2))


if __name__ == '__main__':
    recover()
