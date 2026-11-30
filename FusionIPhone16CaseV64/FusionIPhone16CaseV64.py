"""Native V6.4 experimental assembly. Run inside Autodesk Fusion only."""
from datetime import datetime
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import traceback

import adsk.core as core
import adsk.fusion as fusion


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
V51 = ROOT/'FusionIPhone16Case'


def load_script(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load_script('iphone16_case_original', V51/'FusionIPhone16Case.py')
s = load_script('iphone16_frame_specs_v64', HERE/'specs.py')
PATCH_SPANS = 9
VOLUME_TOL = original.CHECK_VOLUME_TOLERANCE_MM3
NATIVE_INSET = .012
FLASH_MARGIN = .05
FLASH_LIMIT_FROM_BASE = 4.00
STATUS = 'EXPERIMENTAL — Apple Keepout 2 violated; conformity and physical fit not verified'


def require(item, reason):
    if item is None or item is False:
        raise RuntimeError(reason)
    return item


def json_file(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf-8')


def pt(x, y, d):
    return core.Point3D.create(x/10, y/10, -d/10)


def spline(poles, knots):
    return require(core.NurbsCurve3D.createNonRational(poles, 3, knots, False),
                   'Cannot construct the audited cubic spline')


def native_boolean(target, tool, operation, label):
    mgr = fusion.TemporaryBRepManager.get()
    result = require(mgr.copy(target), 'Cannot copy BRep for '+label)
    require(mgr.booleanOperation(result, tool, operation), 'BRep Boolean failed for '+label)
    volume = abs(result.volume)*1000 if result.faces.count else 0.
    if not math.isfinite(volume) or volume>VOLUME_TOL:
        raise RuntimeError(f'{label}: unexpected material of {volume:.7f} mm³')
    return volume


def require_solid(body, label):
    if not body or not body.isSolid or body.lumps.count!=1 or not math.isfinite(body.volume) or body.volume<=0:
        raise RuntimeError(label+' must be one closed connected solid with positive volume')
    return body


def swept_brep(rings, label, planar_caps=False):
    """BRep of the audited ruled NURBS patches with shared edges.

    Each control row follows one perimeter spline. The second row follows
    the next profile vertex. Reuse the same spline edge on adjacent faces.
    """
    definition = require(fusion.BRepBodyDefinition.create(), 'Cannot allocate '+label)
    lump = require(definition.lumpDefinitions.add(), 'Cannot allocate lump for '+label)
    shell = require(lump.shellDefinitions.add(), 'Cannot allocate shell for '+label)
    patches = [[([pt(*p) for p in poles], knots) for poles,knots in s.spline_patches(ring,PATCH_SPANS)]
               for ring in rings]
    count = len(patches[0])
    vertices = [[require(definition.createVertexDefinition(poles[0]), 'Cannot make spline vertex')
                for poles,_ in row] for row in patches]
    circumference = [[require(definition.createEdgeDefinitionByCurve(
        vertices[j][i], vertices[j][(i+1)%count], spline(poles,knots)), 'Cannot make circumferential edge')
        for i,(poles,knots) in enumerate(row)] for j,row in enumerate(patches)]

    def add_face(surface, edges, reverse=False):
        face = require(shell.faceDefinitions.add(surface,reverse), 'Cannot add BRep face to '+label)
        loop = require(face.loopDefinitions.add(), 'Cannot add BRep loop to '+label)
        for edge,opposed in edges:
            require(loop.bRepCoEdgeDefinitions.add(edge,opposed), 'Cannot add co-edge to '+label)

    starts = range(len(patches)-1 if planar_caps else len(patches))
    for j in starts:
        k = (j+1)%len(patches)
        longitudinal = []
        for i in range(count):
            curve = require(core.Line3D.create(patches[j][i][0][0],patches[k][i][0][0]),
                            'Cannot make ruled boundary line')
            longitudinal.append(require(definition.createEdgeDefinitionByCurve(vertices[j][i],vertices[k][i],curve),
                                        'Cannot make ruled boundary edge'))
        for i,((first,knots),(second,_)) in enumerate(zip(patches[j],patches[k])):
            nxt = (i+1)%count
            # V follows the perimeter and varies fastest in the control array.
            # Reversal uses the outward normal V x U with this section winding.
            opened = core.NurbsSurfaceProperties.OpenNurbsSurface
            surface = require(core.NurbsSurface.create(1,3,2,len(first),first+second,
                [0.,0.,1.,1.],knots,[],opened,opened), 'Cannot make audited ruled surface')
            add_face(surface,[(circumference[j][i],False),(longitudinal[nxt],False),
                              (circumference[k][i],True),(longitudinal[i],True)],True)

    if planar_caps:
        # Prism rings arrive deep first, then shallow. The deeper cap faces -Z.
        for j,sign in ((0,-1),(1,1)):
            plane = require(core.Plane.create(patches[j][0][0][0],core.Vector3D.create(0,0,sign)),
                            'Cannot create planar cap')
            edges = circumference[j] if sign>0 else reversed(circumference[j])
            add_face(plane,[(edge,sign<0) for edge in edges])
    body = definition.createBody()
    return require_solid(body, f'{label} ({definition.outcomeInfo})')


def profile_inputs(drawing):
    path = ROOT/'analysis'/'V6_4_experimental_geometry.json'
    raw = path.read_bytes()
    report = json.loads(raw)
    profile = json.loads((HERE/'frame_profile_v64.json').read_text())
    if (hashlib.sha256(raw).hexdigest()!=profile['report_sha256']
            or report['model']!=s.MODEL_NAME or profile['model']!=s.MODEL_NAME
            or not drawing['source_sha256']==report['source_sha256']==profile['source_sha256']
            or report['status']!='offline_mandatory_pass_native_pending'
            or profile['gates']!=report['mandatory_geometry'] or not all(profile['gates'].values())
            or report['keepout_2']['status']!='violated_advisory_only'):
        raise RuntimeError('V6.4 drawing, spline profile and mandatory offline audit must agree')
    # Fail closed if a manual edit altered a spline, finish dimension or gauge
    # while keeping the offline report. Numbers are serialized reproducibly.
    geometry = {key:profile[key] for key in ('base','normals','crest','plateau_radius')}
    digest = hashlib.sha256(json.dumps(geometry,separators=(',',':')).encode()).hexdigest()
    if digest!=report['geometry_sha256'] or report['frame_dimensions_mm']!=s.certified_dimensions():
        raise RuntimeError('V6.4 geometry or dimensions changed. Regenerate the offline audit.')
    return profile,report


class ExperimentalBuilder(original.Builder):
    def __init__(self, design, case, frame, drawing, diagnostic_log, profile, report):
        super().__init__(design,case,drawing,diagnostic_log)
        self.frame_component = frame
        self.profile, self.offline_report = profile, report
        self.base, self.normals, self.heights = (profile[k] for k in ('base','normals','crest'))
        self.frame_feature = None
        self.frame_dimensions = None

    def ring(self, offset, depth):
        return s.section_ring(self.base,self.normals,offset,depth)

    def prism(self, offset, lo, hi, label):
        return swept_brep([self.ring(offset,hi),self.ring(offset,lo)],label,planar_caps=True)

    def band(self, inside, outside, lo, hi, label):
        rings = [self.ring(inside,lo),self.ring(inside,hi),self.ring(outside,hi),self.ring(outside,lo)]
        return swept_brep(rings,label)

    def fixed_outline(self, name, offset, plane):
        state = self.sketch(name,plane)
        sketch = state.sketch
        sketch.isComputeDeferred = True
        try:
            # Transform absolute rear-view XY to sketch coordinates. The
            # physical Z of the planar skin/liner template comes from its plane.
            center = sketch.origin
            for poles,knots in s.spline_patches(self.ring(offset,0.),PATCH_SPANS):
                xy = [sketch.modelToSketchSpace(core.Point3D.create(x/10,y/10,center.z))
                      for x,y,_ in poles]
                require(sketch.sketchCurves.sketchFixedSplines.addByNurbsCurve(spline(xy,knots)),
                        'Cannot create fixed V6.4 span in '+name)
        finally:
            sketch.isComputeDeferred = False
        return self.finish(state,1)

    def check_camera_layout(self, context):
        # These immutable landmarks identify the physical iPhone model.
        for name,value in (('cameraX',13.62),('camera1Y',13.62),('camera2Y',31.34),
                           ('cameraDiameter',16.),('cameraGlassProtrusion',3.48),('plateauProtrusion',1.85),
                           ('flashX',30.01),('flashY',22.48),('flashR',3.14),('rearMicX',20.54),
                           ('rearMicY',22.48),('rearMicDiameter',1.),('flashBaseToFront',7.71)):
            if abs(self.mm(name)-value)>1e-6:
                raise RuntimeError('V6.4 spline envelope requires the audited iPhone landmark '+name)
        air,back = map(self.mm,('rearAirGap','backThickness'))
        skin,lower,upper = s.low_boundaries(air,back)
        heights = [max(h,upper+s.MIN_UPPER_FLANGE+.01) for h in self.heights]
        flash_extent = max(heights)+s.VALIDATED_SHIFT+self.mm('phoneThickness-flashBaseToFront')
        if (air<.40-1e-6 or back<=2*NATIVE_INSET or skin>2.10+1e-6
                or air-s.ADHESIVE-s.LINING-.05<=0 or flash_extent>FLASH_LIMIT_FROM_BASE):
            raise RuntimeError('V6.4 stack is outside the audited rear glass/finish/optical depths')
        if min(heights)-upper<s.MIN_UPPER_FLANGE or lower-s.LOWER_FLANGE-s.VALIDATED_SHIFT<.10:
            raise RuntimeError('V6.4 groove or inner-glass spacing is insufficient')
        geometry = dict(air=air,back=back,skin=skin,lower=lower,upper=upper,heights=heights)
        self.log('v64_assembly_layout',context=context,air_mm=air,back_mm=back,skin_depth_mm=skin,
                 crown_depth_mm=[min(heights),max(heights)],keepout_2='violated_advisory_only')
        return geometry

    def add_camera_openings(self):
        sketch = self.fixed_outline('12 — Unified V6.4 camera/flash seat',s.SEAT,self.c.xYConstructionPlane)
        label = '14 — Unified camera, flash and microphone through-cut'
        self.extrude(sketch,'-rearStandOff-0.025 mm','backThickness+0.050 mm',
                     label,True,world_direction=('z',1))
        self.require_one_optical_body(label)
        leather = self.axis_plane(self.c.xYConstructionPlane,'-rearStandOff-0.55 mm','z',
                                  'Leather 0.50 mm plus 0.05 mm adhesive')
        lining = self.axis_plane(self.c.xYConstructionPlane,'-rearAirGap+0.30 mm','z',
                                 'Lining 0.25 mm plus 0.05 mm adhesive')
        self.fixed_outline('REFERENCE — Leather cutout template',s.SEAT,leather)
        self.fixed_outline('REFERENCE — Local lining relief template',s.LINER_CUT,lining)

    def verify_camera_opening(self, context):
        g = self.check_camera_layout(context)
        actual_outer,actual_inner = self.mag_safe_panel_planes(context)
        if max(abs(actual_inner+g['air']),abs(actual_outer+g['air']+g['back']))>.002:
            raise RuntimeError('V6.4 seat depth differs from the measured panel')
        lo,hi = -actual_inner+NATIVE_INSET,-actual_outer-NATIVE_INSET
        f = fusion.BooleanTypes
        # A source-controlled aperture with full solid strip outside the
        # opening replaces the V5.1 ligament between two separate holes.
        void = self.prism(s.SEAT-NATIVE_INSET,lo,hi,'unified seat void')
        native_boolean(void,self.body,f.IntersectionBooleanType,'TPU material in unified seat void')
        minimum = max(.60,self.mm('minCutoutWeb'))
        required = self.band(s.SEAT+NATIVE_INSET,s.SEAT+NATIVE_INSET+minimum/.975,lo,hi,
                             'continuous TPU material around unified seat')
        native_boolean(required,self.body,f.DifferenceBooleanType,'unified seat residual TPU thickness')
        return dict(status='unified_seat_verified',minimum_tpu_strip_mm=minimum,panel_thickness_mm=hi-lo+2*NATIVE_INSET)

    def sync_frame(self, g):
        key = g['air'],g['back']
        if key!=self.frame_dimensions:
            transient = swept_brep(s.frame_rings(self.base,self.normals,g['heights'],*key),s.FRAME_NAME)
            features = self.frame_component.features.baseFeatures
            if self.frame_feature is None:
                self.frame_feature = require(features.add(),'Cannot add frame base feature')
                self.frame_feature.name = 'V6.4 — G2 splined frame and continuous retaining groove'
            feature = self.frame_feature
            require(feature.startEdit(),'Cannot open frame source for update')
            try:
                if feature.bodies.count:
                    require(feature.updateBody(feature.bodies.item(0),transient),'Cannot update frame for parameter change')
                else:
                    source = require(self.frame_component.bRepBodies.add(transient,feature),'Cannot persist frame solid')
                    source.name = s.FRAME_NAME
            finally:
                require(feature.finishEdit(),'Cannot close frame source update')
            self.frame_dimensions = key
        if (self.frame_feature.healthState!=fusion.FeatureHealthStates.HealthyFeatureHealthState
                or self.frame_component.bRepBodies.count!=1):
            raise RuntimeError('V6.4 frame must have one healthy native result body')
        return require_solid(self.frame_component.bRepBodies.item(0),s.FRAME_NAME)

    def flash_masks(self, low, high, axial_shift):
        distance = self.mm('phoneThickness-flashBaseToFront')+axial_shift
        margin = self.mm('cameraClearance')
        th,tv = map(self.mm,('flashTransitionH','flashTransitionV'))
        ah,av,ao = (self.evaluate_live(name,'rad') for name in ('flashInnerH','flashInnerV','flashConeAngle'))
        if margin<FLASH_MARGIN-1e-8 or not 0<min(th,tv)<=max(th,tv) or not 0<min(ah,av)<=max(ah,av)<ao<math.pi:
            raise RuntimeError('Invalid V6.4 optical cone or clearance')
        def radius(d):
            return original.specs.flash_optical_radius(d+distance,th,tv,ah,av,ao,3.14)+margin
        # On either side of the two meridional slope breaks the radii
        # are affine. A chord of their convex maximum bounds all azimuths.
        breaks = (th-distance,tv-distance)
        depths = sorted(set([low,high]+[d for d in breaks if low<d<high]))
        for a,b in zip(depths,depths[1:]):
            if b-a>1e-7:
                yield self.temporary_aperture_frustum(30.01,22.48,-b,-a,radius(b),radius(a))

    def verify_retention(self, frame, g):
        f = fusion.BooleanTypes
        e = NATIVE_INSET
        # Use full ruled ribbons, including the four smoothed transitions.
        for label,a,b,lo,hi in (
            ('frame core',.035,s.WALL-e,g['lower']+e,g['upper']-e),
            ('inner retaining lip',s.SEAT+e,s.FLANGE-e,g['lower']-s.LOWER_FLANGE+e,g['lower']-e),
            ('outer retaining lip',s.SEAT+e,s.BEVEL+s.WALL+.045-e,g['upper']+e,g['upper']+.19),
        ):
            required = self.band(a,b,lo,hi,label)
            native_boolean(required,frame,f.DifferenceBooleanType,label+' material')
        # Gauge a closed ribbon under the variable crest, following its exact
        # spline heights. This detects damage to the narrow beveled rim.
        rim_rings = [[(x,y,h-delta) for (x,y,_),h in zip(self.ring(offset,0.),g['heights'])]
                     for offset,delta in ((s.BEVEL+e,2*e),(s.BEVEL+e,e),
                                          (s.BEVEL+s.WALL+.045-e,e),(s.BEVEL+s.WALL+.045-e,2*e))]
        required_rim = swept_brep(rim_rings,'continuous beveled rim thickness')
        native_boolean(required_rim,frame,f.DifferenceBooleanType,'material beneath the full beveled crest')
        groove = self.band(s.WALL+e,s.FLANGE+e,g['lower']+e,g['upper']-e,'groove gap')
        native_boolean(groove,frame,f.IntersectionBooleanType,'material blocking continuous groove')
        return dict(radial_mm=s.FIT+s.CAPTURE,retention_each_side_mm=s.CAPTURE,
                    axial_mm=g['upper']-g['lower'],validated_axial_float_mm=s.VALIDATED_SHIFT)

    def verify_assembly(self, context):
        g = self.check_camera_layout(context)
        frame = self.sync_frame(g)
        self.body = require_solid(self.c.bRepBodies.item(0),s.CASE_NAME)
        f = fusion.BooleanTypes
        mgr = fusion.TemporaryBRepManager.get()
        shallow,deep = g['lower']-s.LOWER_FLANGE,max(g['heights'])
        bounds = frame.preciseBoundingBox
        if max(abs(10*bounds.minPoint.z+deep),abs(10*bounds.maxPoint.z+shallow))>.01:
            raise RuntimeError('Actual frame Z extent differs from the audited crest and lower flange')
        for shift in (-s.VALIDATED_SHIFT,0.,s.VALIDATED_SHIFT):
            shifted = require(mgr.copy(frame),'Cannot copy frame for assembly fit check')
            move = core.Matrix3D.create()
            move.translation = core.Vector3D.create(0,0,-shift/10)
            require(mgr.transform(shifted,move),'Cannot gauge frame axial float')
            native_boolean(shifted,self.body,f.IntersectionBooleanType,f'Frame/TPU interference at axial shift {shift}')
            if shallow+shift<.10:
                raise RuntimeError('Frame reaches the rear glass reserve')
        for solid,lo,hi,shift,label in ((self.body,g['air'],g['air']+g['back'],0.,'TPU'),
                                       (frame,shallow,deep,s.VALIDATED_SHIFT,'frame')):
            for mask in self.flash_masks(lo,hi,shift):
                native_boolean(mask,solid,f.IntersectionBooleanType,label+' full flash cone')
            plateau = self.camera_temporary_capsule((13.62,13.62,31.34,self.profile['plateau_radius']),
                                                     -1.85,-min(lo,.16))
            native_boolean(plateau,solid,f.IntersectionBooleanType,label+' camera plateau')
            mic = self.temporary_aperture_frustum(20.54,22.48,-hi,-lo,.60,.60)
            native_boolean(mic,solid,f.IntersectionBooleanType,label+' microphone')
            depths = ((13.62,8.33,123.),(31.34,6.90,84.))
            phone = self.mm('phoneThickness')
            for y,origin,angle in depths:
                # Cylinder for the physical lens, then full rotational
                # conservative FOV cone beyond its documented virtual origin.
                lens = self.temporary_aperture_frustum(13.62,y,-3.48-s.VALIDATED_SHIFT,-min(lo,.16),8.05,8.05)
                native_boolean(lens,solid,f.IntersectionBooleanType,label+' lens collision')
                scale = math.tan(math.radians(angle/2))
                start = max(lo,origin-phone-shift)
                if start<hi:
                    radius = lambda d:max(.001,(d+shift+phone-origin)*scale)+.05
                    optical = self.temporary_aperture_frustum(13.62,y,-hi,-start,radius(hi),radius(start))
                    native_boolean(optical,solid,f.IntersectionBooleanType,label+' full camera field')
        for guard,offset,lo,hi in (
            ('leather',s.SEAT,g['air']+g['back'],g['skin']),
            ('lining',s.LINER_CUT,g['air']-s.ADHESIVE-s.LINING,g['air']),
        ):
            # The dress templates have a constant XY outline. A prism of this
            # void must contain the complete conical keep-out at each depth.
            void = self.prism(offset,lo-NATIVE_INSET,hi+NATIVE_INSET,guard+' cutout')
            for mask in self.flash_masks(lo,hi,0.):
                native_boolean(mask,void,f.DifferenceBooleanType,guard+' flash obstruction')
        groove = self.verify_retention(frame,g)
        # At the high crest each point of the support polygon must still have
        # native frame material just under the flat contact plane.
        inside = fusion.PointContainment.PointInsidePointContainment
        for x,y in self.offline_report['measured']['crown_contact_hull_xy_mm']:
            if frame.pointContainment(pt(x,y,3.68-.015))!=inside:
                raise RuntimeError('Native frame lost a required lens-support contact')
        result = dict(status='native_mandatory_checks_passed_experimental_only',
                      frame_volume_mm3=frame.volume*1000,frame_connected_lumps=frame.lumps.count,
                      checked_axial_float_limits_mm=[-s.VALIDATED_SHIFT,s.VALIDATED_SHIFT], groove=groove,
                      full_flash_and_camera_optics=True, keepout_2_status='violated_advisory_only')
        self.log('v64_native_assembly_verified',context=context,**result)
        return result

    def verify(self, context='validation', sweep_step=None):
        result = super().verify(context,sweep_step)
        result['status'] = 'native_mandatory_checks_passed_experimental_only'
        result['assembly'] = self.verify_assembly(context)
        result['limitations'] = [
            'Phone collision and imaging masks bound the available Apple drawing sections.',
            'Wall thickness outside the verified zones has no global certificate.',
            'Physical fitting, flash image quality, RF performance and drop protection require separate tests.',
        ]
        return result

    def check_restored(self, baseline, restored):
        super().check_restored(baseline,restored)
        if abs(baseline['assembly']['frame_volume_mm3']-restored['assembly']['frame_volume_mm3'])>VOLUME_TOL:
            raise RuntimeError('Restored frame volume differs from the baseline')


def export_parts(design,root,builder,output):
    manager = design.exportManager
    label = s.MODEL_NAME
    files = [(f'{label}.f3d',manager.createFusionArchiveExportOptions,root),
             (f'{label}.step',manager.createSTEPExportOptions,root)]
    frame = builder.frame_component.bRepBodies.item(0)
    for name,solid in ((s.CASE_NAME,builder.body),(s.FRAME_NAME,frame)):
        files.extend(((f'{label}_{name}.3mf',manager.createC3MFExportOptions,solid),
                      (f'{label}_{name}.stl',manager.createSTLExportOptions,solid)))
    for filename,create,geometry in files:
        path = str(output/filename)
        options = create(geometry,path) if filename.endswith(('.3mf','.stl')) else create(path,geometry)
        require(options,'Cannot set export options for '+filename)
        if hasattr(options,'meshRefinement'):
            options.meshRefinement = fusion.MeshRefinementSettings.MeshRefinementHigh
            options.sendToPrintUtility = False
        if hasattr(options,'unitType'):
            options.unitType = fusion.DistanceUnits.MillimeterDistanceUnits
        require(manager.execute(options),'V6.4 export failed for '+filename)
    return [name for name,_,_ in files]


def run(context):
    ui = output = log = None
    try:
        output = ROOT/'exports'/datetime.now().strftime('%Y%m%d-%H%M%S-%f')
        output.mkdir(parents=True,exist_ok=False)
        log = original.DiagnosticLog(output/'diagnostics.jsonl')
        log.emit('run_started',model=s.MODEL_NAME,status=STATUS)
        app = core.Application.get()
        ui = app.userInterface
        drawing = json.loads((V51/'drawing_data.json').read_text())
        profile,offline = profile_inputs(drawing)
        if max(drawing['max_sampled_spline_to_pdf_mm'],drawing['max_sampled_pdf_to_spline_mm'])>.02:
            raise RuntimeError('Source outline exceeds the 0.02 mm drawing deviation')
        json_file(output/'keepout_2_advisory.json',offline['keepout_2'])
        doc = app.documents.add(core.DocumentTypes.FusionDesignDocumentType)
        doc.name = s.MODEL_NAME
        design = require(fusion.Design.cast(app.activeProduct),'No Fusion Design product')
        design.designType = fusion.DesignTypes.ParametricDesignType
        design.fusionUnitsManager.distanceDisplayUnits = fusion.DistanceUnits.MillimeterDistanceUnits
        root = design.rootComponent
        root.attributes.add('iphone16_case','status',STATUS)
        root.attributes.add('iphone16_case','keepout_2','violated_advisory_only')
        root.attributes.add('iphone16_case','drawing_sha256',drawing['source_sha256'])
        for name,expr,units,comment in original.specs.PARAMETERS:
            if not design.unitsManager.isValidExpression(expr,units):
                raise RuntimeError('Invalid Fusion expression for '+name)
            require(design.userParameters.add(name,original.vi(expr),units,comment),'Cannot add '+name)
        parts = [require(root.occurrences.addNewComponent(core.Matrix3D.create()),'Cannot add component').component
                 for _ in (s.CASE_NAME,s.FRAME_NAME)]
        for component,name in zip(parts,(s.CASE_NAME,s.FRAME_NAME)):
            component.name = name
        builder = ExperimentalBuilder(design,*parts,drawing,log,profile,offline)
        builder.build()
        builder.body.name = s.CASE_NAME
        baseline = builder.verify('baseline_after_build')
        json_file(output/'baseline_validation.json',baseline)
        sweep_failure = None
        try:
            sweep = builder.sweep(baseline) if original.RUN_PARAMETER_SWEEP else 'not run'
        except Exception:
            # Exact existing sweep and restoration logic remain authoritative.
            # A failed trial has its own report and is never exported.
            entries = builder.sweep_results
            if (not entries or entries[-1].get('status')!='trial_failed'
                    or not entries[-1].get('restoration_ok') or entries[-1].get('report_write_error')):
                raise
            sweep_failure = traceback.format_exc()
            sweep = dict(status='trial_failed_baseline_restored',stop_parameter=entries[-1]['parameter'],
                         report='sweep_results.json',traceback=sweep_failure)
        restored = builder.verify('final_restored_model')
        builder.check_restored(baseline,restored)
        report = dict(model=s.MODEL_NAME,status=STATUS,app_version=app.version,baseline=baseline,restored=restored,
                      parameter_sweep=sweep,keepout_2_status='violated_advisory_only',
                      keepout_2_report='keepout_2_advisory.json')
        if original.EXPORT_ON_SUCCESS:
            report['exports'] = export_parts(design,root,builder,output)
        json_file(output/'validation.json',report)
        log.emit('run_completed',status=STATUS,output=str(output),sweep_failure=sweep_failure is not None)
        app.activeViewport.fit()
        message = s.MODEL_NAME+'\n'+STATUS
        if sweep_failure:
            message += '\nAn exploratory sweep trial failed. The unchanged nominal settings were restored and verified. See sweep_results.json.'
        ui.messageBox(message+'\n\n'+str(output),'iPhone 16 Case — experimental V6.4')
    except Exception:
        error = traceback.format_exc()
        if log:
            log.emit('run_failed',traceback=error)
        if output:
            (output/'FAILED.txt').write_text(error,encoding='utf-8')
        if ui:
            ui.messageBox('Experimental build stopped. The new document is retained for inspection.\n\n'+error,
                          'iPhone 16 Case V6.4 — error')
        else:
            raise
