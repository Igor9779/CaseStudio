"""Code-native engineering preview. A plan diagram, NOT a rendered Fusion solid."""
from pathlib import Path
import json
import sys
import html
import pymupdf

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'FusionIPhone16Case'))
from specs import expected
d=json.loads((ROOT/'FusionIPhone16Case/drawing_data.json').read_text())
p=expected()
W,H=71.63,147.64
parts=[]
for transform in [lambda a,b:(W-a,b),lambda a,b:(W-b,H-a),lambda a,b:(a,H-b),lambda a,b:(b,a)]:
    for i,c in enumerate(d['bezier_segments_mm']):
        ps=[transform(a,b) for a,b in c]
        if not parts:parts.append(f'M{ps[0][0]},{ps[0][1]}')
        elif i==0:parts.append(f'L{ps[0][0]},{ps[0][1]}')
        parts.append('C'+' '.join(f'{x},{y}' for x,y in ps[1:]))
parts.append('Z')
path=' '.join(parts)
R=13.05
cc_half=12.5+p['control_flare']+.3
text_rows=[('Phone body','71.63 × 147.64 × 7.81 mm'),('Case envelope','75.23 × 151.24 × 10.51 mm'),
           ('Side wall / back panel','1.50 / 1.50 mm'),('Per-side fitting clearance','0.30 mm'),
           ('Full rear stand-off','1.90 mm ≤ 2.10 mm'),('Flash opening radius',f'{p["flash_opening_radius"]:.3f} mm'),
           ('Corner trace deviation','0.01367 mm (sampled)')]
rows=''.join(f'<text x="770" y="{265+i*53}" class="small">{html.escape(a)}</text><text x="1170" y="{265+i*53}" class="value">{html.escape(b)}</text>' for i,(a,b) in enumerate(text_rows))
cornerpath='M17.4,0 '+' '.join('C'+' '.join(f'{x},{y}' for x,y in c[1:]) for c in d['bezier_segments_mm'])
pdfpath='M'+' L'.join(f'{x},{y}' for x,y in d['pdf_trace_mm'])
svg=f'''<svg xmlns="http://www.w3.org/2000/svg" width="1640" height="1040" viewBox="0 0 1640 1040">
<style>text{{font-family:Arial,sans-serif;fill:#18283e}}.small{{font-size:19px;fill:#62728b}}.value{{font-size:20px;font-weight:bold}}.note{{font-size:18px;fill:#556983}}</style>
<rect width="1640" height="1040" fill="#f4f7fb"/>
<text x="64" y="68" font-size="32" font-weight="bold">iPhone 16 · TPU fitting prototype V1</text>
<text x="64" y="103" class="small">Calculated plan layout · source: supplied Apple PDF, pages 2–5 · units: mm</text>
<rect x="45" y="143" width="665" height="845" rx="20" fill="white"/>
<rect x="737" y="143" width="858" height="530" rx="20" fill="white"/>
<rect x="737" y="700" width="858" height="288" rx="20" fill="white"/>
<text x="73" y="184" font-size="22" font-weight="bold">Rear view — +Z points toward the screen</text>
<g transform="translate(235,232) scale(4.5)">
<path d="{path}" fill="#d9cef8" stroke="#b5a0e5" stroke-width="3.6"/>
<rect x="{13.62-R}" y="{13.62-R}" width="{2*R}" height="{31.34-13.62+2*R}" rx="{R}" fill="white"/>
<circle cx="30.01" cy="22.48" r="{p['flash_opening_radius']}" fill="white"/>
<rect x="-3" y="{96.23-cc_half}" width="3.5" height="{2*cc_half}" fill="white"/>
<path d="{path}" fill="none" stroke="#405575" stroke-width=".18" stroke-dasharray="1.2,1.2"/>
<circle cx="13.62" cy="13.62" r="8" fill="none" stroke="#425a78" stroke-width=".22"/>
<circle cx="13.62" cy="31.34" r="8" fill="none" stroke="#425a78" stroke-width=".22"/>
<circle cx="30.01" cy="22.48" r="3.14" fill="#fff4cf" stroke="#ab8627" stroke-width=".22"/>
<circle cx="20.54" cy="22.48" r=".5" fill="#425a78"/>
<rect x="-.8" y="50" width="1.45" height="30" fill="#397a98" fill-opacity=".4"/>
<rect x="70.98" y="50" width="1.45" height="30" fill="#397a98" fill-opacity=".4"/>
<path d="M74,34.08 H84 M74,48.23 H84 M74,62.43 H84" stroke="#7e659e" stroke-width=".2"/>
<path d="M-2,55.33 H-15 M0,96.23 H-15" stroke="#7e659e" stroke-width=".2"/>
<text x="85" y="34.8" font-size="2.8">Action</text><text x="85" y="49" font-size="2.8">Vol +</text><text x="85" y="63.2" font-size="2.8">Vol −</text>
<text x="-39" y="56" font-size="2.8">Side button</text><text x="-39" y="97" font-size="2.8">Camera Control</text>
<path d="M-1.8,154 V158 H73.43 V154" fill="none" stroke="#405575" stroke-width=".18"/>
<text x="27" y="163" font-size="3.5">75.23</text>
</g>
<text x="770" y="191" font-size="23" font-weight="bold">Calculated dimensions — not native CAD measurements</text>
{rows}
<text x="770" y="645" class="note">TPU prototype · no magnets or conductive fillers · physical fitting required</text>
<g transform="translate(795,760) scale(9)">
<path d="{pdfpath}" fill="none" stroke="#e57252" stroke-width=".22"/>
<path d="{cornerpath}" fill="none" stroke="#325ebb" stroke-width=".12"/>
<g fill="#325ebb">{''.join(f'<circle cx="{x}" cy="{y}" r=".16"/>' for x,y in d['anchors_mm'])}</g>
</g>
<text x="1020" y="752" font-size="23" font-weight="bold">Noncircular corner profile</text>
<text x="1020" y="793" class="note">8 dimensioned Apple ordinates · 7 cubic spans</text>
<text x="1020" y="826" class="note">Blue: reconstructed spline · orange: PDF linework</text>
<text x="1020" y="859" class="note">cornerRadius = 17.40 controls template reach</text>
<text x="1020" y="892" class="note">It is not a constant circular fillet radius.</text>
<text x="1020" y="941" font-size="19" font-weight="bold" fill="#aa543b">Fusion run: not executed · printed fit: not tested</text>
</svg>'''
(ROOT/'analysis/case-layout.svg').write_text(svg)
doc=pymupdf.open(stream=svg.encode(),filetype='svg')
doc[0].get_pixmap().save(ROOT/'analysis/case-layout.png')
