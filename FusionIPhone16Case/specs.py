"""Audited drawing facts and explicit prototype design choices (millimetres)."""
import math
import json
from pathlib import Path

CAMERA_PROFILE_V51 = json.loads(Path(__file__).with_name('camera_profile_v51.json').read_text())
_meridian = CAMERA_PROFILE_V51['camera_bezier_spans_mm']
if (not _meridian or any(not (a<b and r[0]>=r[1]>=r[2]>=r[3]) for a,b,r in _meridian)
        or any(a[1]!=b[0] or a[2][-1]!=b[2][0] for a,b in zip(_meridian,_meridian[1:]))):
    raise ValueError('The V5.1 camera meridian must be continuous and monotonically narrowing')


def flash_keepout_expression(depth, axis):
    return (f'2.75 mm+min({depth};flashTransition{axis})*tan(flashInner{axis}/2)'
            f'+max(0 mm;{depth}-flashTransition{axis})*tan(flashConeAngle/2)')


def flash_optical_radius(depth, transition_h=1.85, transition_v=2.05,
                         angle_h=math.radians(96), angle_v=math.radians(112),
                         angle_outer=math.radians(157), device_radius=3.14):
    return max(device_radius, *(2.75+min(depth,transition)*math.tan(angle/2)
                +max(0,depth-transition)*math.tan(angle_outer/2)
                for transition,angle in ((transition_h,angle_h),(transition_v,angle_v))))

# Preserve the existing side Camera Control envelope.
CONTROL_OPENING_MIN_FLARE_MM = 1.26037356877748

# (name, expression, units, provenance/comment). Order is dependency order.
PARAMETERS = [
    ('phoneWidth', '71.63 mm', 'mm', 'APPLE p2: body width; excludes buttons'),
    ('phoneHeight', '147.64 mm', 'mm', 'APPLE p2: body length'),
    ('phoneThickness', '7.81 mm', 'mm', 'APPLE p2: excludes camera protrusion'),
    ('fitClearance', '0.30 mm', 'mm', 'DESIGN: radial/per-side clearance; TPU trial required'),
    ('wallThickness', '1.00 mm', 'mm', 'DESIGN: nominal normal wall offset'),
    ('backThickness', '1.00 mm', 'mm', 'DESIGN: solid back panel thickness'),
    ('cornerRadius', '17.40 mm', 'mm', 'PROFILE SCALE / corner reach, NOT a circular fillet radius; APPLE p2 detail A'),
    ('cameraClearance', '0.05 mm', 'mm', 'PROTOTYPE V5.1: flash optical aperture allowance per side'),
    ('buttonClearance', '0.30 mm', 'mm', 'DESIGN: allowance around exposed controls'),
    ('buttonHalfZ', '1.33 mm', 'mm', 'APPLE p2: button capsule half-height; original ordinate retained'),
    ('cutoutRadius', '1.00 mm', 'mm', 'DESIGN: lower U-notch corner radius for TPU; <= buttonHalfZ+buttonClearance'),
    ('cutoutOverrun', '1.00 mm', 'mm', 'DESIGN: cut past outer wall, inner retaining rim and front edge'),
    ('minCutoutWeb', '0.60 mm', 'mm', 'DESIGN: minimum local wall/spacing and floor-to-notch ligament; not a global thickness certificate'),
    ('rearAirGap', '0.40 mm', 'mm', 'DESIGN: nominal rear glass to inner floor; verify housing support'),
    ('frontGlassGap', '0.20 mm', 'mm', 'DESIGN: rim underside above nominal front glass'),
    ('lipHeight', '0.60 mm', 'mm', 'DESIGN: TPU retaining rim height'),
    ('retentionInset', '0.70 mm', 'mm', 'DESIGN: inward offset from cavity to rim opening'),
    ('outerFillet', '0.40 mm', 'mm', 'DESIGN: outside rear edge rounding'),
    ('innerFillet', '0.20 mm', 'mm', 'DESIGN: inner floor transition; below nominal phone'),
    ('lipFillet', '0.15 mm', 'mm', 'DESIGN: top rim edge rounding'),
    ('supportInset', '0.65 mm', 'mm', 'DESIGN: support pads stop before straight glass inset 1.00'),
    ('supportTop', '0.10 mm', 'mm', 'DESIGN: housing support top above rear-glass datum; verify physically'),
    ('supportY1', '50 mm', 'mm', 'DESIGN: straight-side housing support start from top'),
    ('supportY2', '80 mm', 'mm', 'DESIGN: straight-side housing support end from top'),
    ('cameraX', '13.62 mm', 'mm', 'APPLE p2 rear view, from rear-view left'),
    ('camera1Y', '13.62 mm', 'mm', 'APPLE p2 from top'),
    ('camera2Y', '31.34 mm', 'mm', 'APPLE p2 from top'),
    ('cameraDiameter', '16.00 mm', 'mm', 'APPLE p2 Detail D: outside diameter of each of the two cameras'),
    ('cameraGlassProtrusion', '3.48 mm', 'mm', 'APPLE p2: camera glass projection from rear glass, toward -Z'),
    ('plateauProtrusion', '1.85 mm', 'mm', 'APPLE p2: camera plateau projection from rear glass, toward -Z'),
    ('plateauEnvelopeR', '12.55 mm', 'mm', 'DERIVED from 690 vector vertices in Detail D including the full outer transition, rounded up from 12.541895'),
    ('rearMicX', '20.54 mm', 'mm', 'APPLE p2 Detail D: rear microphone X'),
    ('rearMicY', '22.48 mm', 'mm', 'APPLE p2 Detail D: rear microphone Y'),
    ('rearMicDiameter', '1.00 mm', 'mm', 'APPLE p2 Detail D: rear microphone diameter'),
    ('cameraOpeningR', f"{CAMERA_PROFILE_V51['stations'][0][2]:.15g} mm", 'mm',
     'V5.1: radius at phone-facing plane; smooth Bézier profile supplies the radial changes through the TPU'),
    ('flashX', '30.01 mm', 'mm', 'APPLE p2 rear view'),
    ('flashY', '22.48 mm', 'mm', 'APPLE p2 rear view'),
    ('flashR', '3.14 mm', 'mm', 'DERIVED: APPLE diameter 6.28 / 2'),
    ('flashConeAngle', '157 deg', 'deg', 'APPLE p4 outer flash H/V FOV; piecewise cone transitions retained'),
    ('flashInnerH', '96 deg', 'deg', 'APPLE p4 inner flash H-FOV'),
    ('flashInnerV', '112 deg', 'deg', 'APPLE p4 inner flash V-FOV'),
    ('flashBaseToFront', '7.71 mm', 'mm', 'APPLE p4 keepout base to FRONT cover glass'),
    ('flashTransitionHToFront', '9.56 mm', 'mm', 'APPLE p4 N-N transition to front cover glass'),
    ('flashTransitionVToFront', '9.76 mm', 'mm', 'APPLE p4 M-M transition to front cover glass'),
    ('actionY', '34.08 mm', 'mm', 'APPLE p2; rear-view RIGHT wall'),
    ('volumeUpY', '48.23 mm', 'mm', 'APPLE p2; rear-view RIGHT wall'),
    ('volumeDownY', '62.43 mm', 'mm', 'APPLE p2; rear-view RIGHT wall'),
    ('sideButtonY', '55.33 mm', 'mm', 'APPLE p2; rear-view LEFT wall'),
    ('controlY', '96.23 mm', 'mm', 'APPLE p2; rear-view LEFT wall'),
    ('buttonCenterZ', 'phoneThickness - 3.91 mm', 'mm', 'APPLE p2 ordinate measured from front face; rear-to-front Z conversion'),
    ('controlHalfZ', '4.20 mm', 'mm', 'APPLE p3 typical surface keepout half width'),
    ('controlHalfY', '12.50 mm', 'mm', 'DERIVED: APPLE p3 typical 25.00 / 2'),
    ('controlAngle', '55 deg', 'deg', 'APPLE p3 angle from housing surface; flare per outward distance = cot(angle)'),
    ('usbCenterX', 'phoneWidth - 35.81 mm', 'mm', 'APPLE p2 bottom view is mirrored into rear-view X'),
    ('usbWidth', '12.45 mm + 2*buttonClearance', 'mm', 'APPLE p2 connector keepout + DESIGN margin'),
    ('usbHeight', '6.60 mm + 2*buttonClearance', 'mm', 'APPLE p2 connector keepout + DESIGN margin'),
    ('rearStandOff', 'backThickness + rearAirGap', 'mm', 'DERIVED: whole rear envelope; must be <= 2.10 mm'),
    ('bodyTop', 'phoneThickness + frontGlassGap', 'mm', 'DERIVED: main wall / rim underside'),
    ('caseTop', 'bodyTop + lipHeight', 'mm', 'DERIVED'),
    ('caseWidth', 'phoneWidth + 2*(fitClearance + wallThickness)', 'mm', 'DERIVED: excludes no features beyond this envelope'),
    ('caseHeight', 'phoneHeight + 2*(fitClearance + wallThickness)', 'mm', 'DERIVED'),
    ('caseDepth', 'caseTop + rearStandOff', 'mm', 'DERIVED: overall back-to-rim height'),
    ('usbNotchFloor', 'buttonCenterZ-usbHeight/2', 'mm', 'DERIVED: original USB keepout lower Z; rear panel must remain intact'),
    ('usbNotchHalfWidth', 'usbWidth/2+cutoutRadius', 'mm', 'DERIVED: round corners OUTSIDE the full rectangular cable keepout'),
    ('cutoutDepth', 'wallThickness+retentionInset+2*cutoutOverrun', 'mm', 'DERIVED: through wall AND inward retaining rim'),
    ('buttonGroupLow', 'min(actionY-3.45 mm-buttonClearance;min(volumeUpY-5.60 mm-buttonClearance;volumeDownY-5.60 mm-buttonClearance))', 'mm', 'DERIVED: outermost original Action/Volume keepout, rear-view RIGHT'),
    ('buttonGroupHigh', 'max(actionY+3.45 mm+buttonClearance;max(volumeUpY+5.60 mm+buttonClearance;volumeDownY+5.60 mm+buttonClearance))', 'mm', 'DERIVED: outermost original Action/Volume keepout, rear-view RIGHT'),
    ('bottomOpeningLow', 'min(phoneWidth-56.39 mm-(0.675 mm+buttonClearance);usbCenterX-usbNotchHalfWidth)', 'mm', 'DERIVED: original left acoustic capsule edge or original USB rounded keepout'),
    ('bottomOpeningHigh', 'max(phoneWidth-19.75 mm+(0.675 mm+buttonClearance);usbCenterX+usbNotchHalfWidth)', 'mm', 'DERIVED: original right acoustic capsule edge or original USB rounded keepout'),
    ('flashDepth', 'phoneThickness+rearStandOff-flashBaseToFront', 'mm', 'DERIVED: outer case face distance from flash keepout base'),
    ('flashTransitionH', 'flashTransitionHToFront-flashBaseToFront', 'mm', 'DERIVED: 1.85 mm, H'),
    ('flashTransitionV', 'flashTransitionVToFront-flashBaseToFront', 'mm', 'DERIVED: 2.05 mm, V'),
    ('flashInnerDepth', 'flashDepth-backThickness', 'mm', 'DERIVED: phone-facing plane measured from flash cone base'),
    ('flashOpeningInnerR', f'max(flashR;max({flash_keepout_expression("flashInnerDepth","H")};'
                          f'{flash_keepout_expression("flashInnerDepth","V")}))+cameraClearance', 'mm',
     'V5.1: round flash opening radius on the phone-facing plane'),
    ('flashKeepoutH', '2.75 mm+min(flashDepth;flashTransitionH)*tan(flashInnerH/2)+max(0 mm;flashDepth-flashTransitionH)*tan(flashConeAngle/2)', 'mm', 'DERIVED p4 piecewise flash cone, horizontal semiextent'),
    ('flashKeepoutV', '2.75 mm+min(flashDepth;flashTransitionV)*tan(flashInnerV/2)+max(0 mm;flashDepth-flashTransitionV)*tan(flashConeAngle/2)', 'mm', 'DERIVED p4 piecewise flash cone, vertical semiextent'),
    ('flashOpeningR', 'max(flashR;max(flashKeepoutH;flashKeepoutV))+cameraClearance', 'mm', 'V5.1: cone radius at the outside plane'),
    ('controlOpeningMinFlare', f'{CONTROL_OPENING_MIN_FLARE_MM} mm', 'mm', 'DESIGN: V2 lateral Camera Control access beyond its surface keepout'),
    ('controlFlare', 'max(controlOpeningMinFlare;(fitClearance+wallThickness)/tan(controlAngle))', 'mm', 'DERIVED: retain V2 access and cover actual flare at thicker walls'),
    ('magSafeOuterDiameter', '55.00 mm', 'mm', 'INSERT: ring outside diameter; no added XY clearance'),
    ('magSafeInnerDiameter', '45.00 mm', 'mm', 'INSERT: ring inside diameter; center panel must remain intact'),
    ('magSafeInsertThickness', '0.70 mm', 'mm', 'INSERT: physical thickness, excludes adhesive'),
    ('magSafePocketDepth', '0.65 mm', 'mm', 'DESIGN: blind cut from the phone-facing panel toward the outside'),
    ('magSafeAlignmentWidth', '7.07 mm', 'mm', 'INSERT: alignment capsule full width'),
    ('magSafeAlignmentLength', '18.07 mm', 'mm', 'INSERT: alignment capsule full end-to-end length'),
    ('magSafeAlignmentRadius', 'magSafeAlignmentWidth/2', 'mm', 'DERIVED: 3.535 mm at the specified width'),
    ('magSafeAlignmentGap', '6.80 mm', 'mm', 'INSERT: edge-to-edge gap from ring bottom to capsule top'),
    ('magSafeAlignmentCenterOffset', 'magSafeOuterDiameter/2+magSafeAlignmentGap+magSafeAlignmentLength/2', 'mm', 'DERIVED: 43.335 mm at specified dimensions; +Y is toward bottom'),
    ('magSafeCenterX', 'phoneWidth/2', 'mm', 'PROVISIONAL: phone centerline; NOT a confirmed Apple MagSafe center'),
    ('magSafeCenterY', 'phoneHeight/2', 'mm', 'PROVISIONAL: product geometric center; drawing does not specify MagSafe coil center'),
    ('buttonCutoutExtraClearance', '0.50 mm', 'mm', 'DESIGN: additional clearance per side of each side opening; added once to its merged bounds'),
    ('bottomCutoutExtraClearance', '0.50 mm', 'mm', 'DESIGN: additional clearance per side of the centered bottom opening'),
    ('openCutoutTransitionLength', '7.50 mm', 'mm', 'DESIGN: length of each G2 shoulder outside the functional span'),
    ('openCutoutButtonLipHeight', '0.65 mm', 'mm', 'DESIGN: Action/Volume lip rise above the cavity floor'),
    ('openCutoutControlLipHeight', '0.35 mm', 'mm', 'DESIGN: merged Side Button/Camera Control lip rise above the cavity floor'),
    ('openCutoutBottomLipHeight', '0.18 mm', 'mm', 'DESIGN: bottom lip rise above the cavity floor; preserve cable keepout'),
    ('openCutoutBottomUsableLipHeight', 'min(openCutoutBottomLipHeight;rearAirGap+usbNotchFloor-bottomCutoutExtraClearance-0.02 mm)', 'mm', 'DERIVED: retain a 0.02 mm reserve below the expanded cable envelope'),
    ('bottomOpeningHalfWidth', 'max(phoneWidth/2-bottomOpeningLow;bottomOpeningHigh-phoneWidth/2)', 'mm', 'DERIVED: symmetric half-width enclosing the original USB and both acoustic groups'),
    ('leftOpeningLow', 'min(sideButtonY-8.85 mm-buttonClearance;controlY-controlHalfY-controlFlare-buttonClearance)', 'mm', 'DERIVED: original outer low bound of Side Button and Camera Control'),
    ('leftOpeningHigh', 'max(sideButtonY+8.85 mm+buttonClearance;controlY+controlHalfY+controlFlare+buttonClearance)', 'mm', 'DERIVED: original outer high bound of Side Button and Camera Control'),
]

DEFAULTS = dict(phoneWidth=71.63, phoneHeight=147.64, phoneThickness=7.81,
                fitClearance=.30, wallThickness=1.00, backThickness=1.00,
                rearAirGap=.40, frontGlassGap=.20, lipHeight=.60,
                retentionInset=.70, cameraClearance=.05, buttonClearance=.30)


def expected(p=None):
    p = dict(DEFAULTS, **(p or {}))
    offset = p['fitClearance']+p['wallThickness']
    back = p['backThickness']+p['rearAirGap']
    top = p['phoneThickness']+p['frontGlassGap']+p['lipHeight']
    flash_depth = p['phoneThickness']+back-7.71
    return dict(width=p['phoneWidth']+2*offset, height=p['phoneHeight']+2*offset,
                depth=back+top, rear_standoff=back,
                cavity_width=p['phoneWidth']+2*p['fitClearance'],
                cavity_height=p['phoneHeight']+2*p['fitClearance'],
                rim_opening_width=p['phoneWidth']+2*(p['fitClearance']-p['retentionInset']),
                rim_opening_height=p['phoneHeight']+2*(p['fitClearance']-p['retentionInset']),
                flash_opening_radius=flash_optical_radius(flash_depth)+p['cameraClearance'],
                control_flare=max(CONTROL_OPENING_MIN_FLARE_MM,offset/math.tan(math.radians(55))))
