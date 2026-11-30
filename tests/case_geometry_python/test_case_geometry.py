from copy import deepcopy
import math
import os
from pathlib import Path
import subprocess
import sys
import unittest

from witnesses import library_inputs
from parity_cases import collect

from case_geometry import (
    OpeningWindow, PARAMETER_DEPENDENCIES, calculate_case, nominal_parameters, with_trial,
)
from case_geometry.parallel import ConvexProfile
from geometry_core import Contour, GeometryError, LineSegment, Point2D, continuity_at_join


def _synthetic(source, width=82., height=133., radius=6., thickness=8.4):
    """A deliberately fictional test geometry, never a library phone."""
    phone, template, config, parameters, limits, _ = source
    datum = deepcopy(phone["coordinateFrame"])
    datum.pop("sourceTransforms",None)
    evidence_id = "test.synthetic"
    centers = ((width-radius,radius),(width-radius,height-radius),(radius,height-radius),(radius,radius))

    def xy(pair):
        return {"x":pair[0],"y":pair[1]}

    arcs = []
    for i,(x,y) in enumerate(centers):
        angle = (i-1)*math.pi/2
        points = [xy((x+radius*math.cos(angle+t*math.pi/2),
                      y+radius*math.sin(angle+t*math.pi/2))) for t in (0,.5,1)]
        arcs.append(dict(kind="arc",start=points[0],mid=points[1],end=points[2]))
    contour = []
    for a,b in zip(arcs,arcs[1:]+arcs[:1]):
        contour.extend((a,{"kind":"line","start":a["end"],"end":b["start"]}))

    def button(id_,side,station):
        return dict(id=id_,role=id_,side=side,center={"x":0. if side=="left" else width,
                    "y":station,"z":4.2},length=8.,width=2.4,protrusion=.35,evidenceRef=evidence_id)
    center = {"x":.49*width,"y":height,"z":4.2}
    phone = {
        "type":"PhoneProfile","schemaVersion":"1.0.0","identity":{"id":"test.synthetic-phone",
        "manufacturer":"Synthetic","modelName":"Test fixture only"},
        "profileRevision":"1.0.0","coordinateFrame":datum,
        "body":{"dimensions":{"width":width,"height":height,"thickness":thickness,
                              "evidenceRef":evidence_id},
                "outline":{"closed":True,"winding":"clockwise","segments":contour,
                           "evidenceRef":evidence_id}},
        "sources":[{"id":evidence_id,"kind":"engineeringReport","revision":"1.0.0","sha256":"0"*64}],
        "evidence":[{"id":evidence_id,"sourceId":evidence_id,"confidence":"unknown"}],
        "capabilities":{"cameraPlatform":"unknown"},
        "buttons":[button("volume-up","right",42.),button("side","left",70.)],
        "ports":[{"id":"port","connector":"usb-c","face":"bottom","center":center,
                  "evidenceRef":evidence_id,"keepoutIds":["port.fit"]}],
        "keepouts":[{"id":"port.fit","kind":"mechanical","evidenceRef":evidence_id,"footprintPlane":"xz",
                    "footprint":{"center":{"x":center["x"],"y":4.2},"width":10.5,"height":6.4}}],
        "acousticGroups":[{"id":"bottom-group","face":"bottom","diameter":1.2,"evidenceRef":evidence_id,
                           "projectedXInterval":{"start":18.,"end":22.}}],
        "magSafe":{"availability":"absent","evidenceRef":evidence_id},
    }
    config = {key:value for key,value in config.items() if key!="reference"}
    config["profileRef"] = {"id":phone["identity"]["id"],"revision":"1.0.0","sha256":"1"*64}
    parameters = with_trial(parameters,{"preview.magSafeEnabled":False,"v64.LEATHER":0.,
                                        "preview.outerAdhesive":0.,"v64.LINING":0.,"preview.innerAdhesive":0.})
    return phone,template,config,parameters,limits,None


class CaseGeometry(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.inputs = library_inputs()
        cls.baseline = cls.calculate()

    @classmethod
    def calculate(cls,changes=None,*,data=None):
        phone,template,config,p,limits,guard = data or cls.inputs
        return calculate_case(phone,template,config,p,limits,trial_changes=changes,rear_protection=guard)

    def plan(self,changes=None,*,data=None):
        result = self.calculate(changes,data=data)
        self.assertTrue(result.ok,result.errors)
        return result.plan

    def fails(self,code,changes=None,*,data=None):
        result = self.calculate(changes,data=data)
        self.assertIsNone(result.plan)
        self.assertEqual([e.code for e in result.errors],[code])

    def test_plan_is_reproducible_and_keeps_archived_failure(self):
        self.assertTrue(self.baseline.ok)
        self.assertEqual(self.baseline,self.calculate())
        p = self.baseline.plan
        self.assertEqual(p.archived_keepout2,"fail")
        self.assertEqual(p.native_verification,"notRun")
        self.assertEqual(p.physical_verification,"notRun")
        self.assertIn("case.keepout2",{w.code for w in self.baseline.warnings})
        self.assertIn("rear-microphone",p.deferred_features)
        self.assertIn("receiver",p.deferred_features)
        self.assertTrue(any(record[1]=="tracedApproximation" for record in p.factory_authority))

    def test_certified_normal_offsets_evaluate_exact_station_gaps(self):
        b = self.plan().body
        self.assertEqual(len(b.factory.outline.source.segments),32)
        self.assertEqual(len(b.factory.corner_profiles[0]),7)
        self.assertEqual(len(b.factory.sections[0].segments),11)
        self.assertAlmostEqual(b.factory.outline.maximum_curvature,.10255710370192318)
        for i in range(32):
            a,c = b.cavity.point(i,.37),b.outer.point(i,.37)
            self.assertAlmostEqual(a.distance_to(c),b.wall_thickness)
            self.assertAlmostEqual(b.factory.outline.source.segments[i].point(.37).distance_to(a),b.fit_x)
        self.assertAlmostEqual(b.screen_opening.distance,-.4)
        self.assertGreater(b.screen_opening.minimum_speed_factor,.95)

    def test_offset_sampling_error_and_simple_generated_polyline(self):
        contour = self.plan().body.screen_opening
        error = .005
        pts = contour.discretize(error)
        poly = Contour(tuple(LineSegment(a,b) for a,b in zip(pts,pts[1:])))
        self.assertFalse(poly.self_intersections().hits)
        for i in range(7):
            for j in range(1,7):
                p = contour.point(i,j/7)
                self.assertLessEqual(min(p.distance_to(line.nearest_point(p)) for line in poly.segments),error)

    def test_planar_source_rejects_crossings_and_unsupported_inward_offset(self):
        points = tuple(Point2D(*xy) for xy in ((0,0),(4,3),(0,4),(3,0)))
        bow = Contour(tuple(LineSegment(a,b) for a,b in zip(points,points[1:]+points[:1])))
        with self.assertRaisesRegex(GeometryError,"body.selfIntersection"):
            ConvexProfile.certify(bow)
        self.fails("offset.curvature",{"fusion.retentionInset":11.})

    def test_thick_wall_recomputes_control_flare_and_ellipse(self):
        b, changed = self.plan(),self.plan({"fusion.wallThickness":1.8})
        self.assertAlmostEqual(changed.body.bbox.size.x-b.body.bbox.size.x,1.6)
        self.assertEqual(changed.body.rear_z,b.body.rear_z)
        left = changed.openings[1]
        self.assertGreater(left.high,b.openings[1].high)
        self.assertAlmostEqual(left.transitions.exterior_sections[1].radial_radius,2.0)
        self.assertAlmostEqual(left.transitions.exterior_sections[1].vertical_radius,1.2)

    def test_panel_thickness_does_not_move_cavity(self):
        old, new = self.plan(), self.plan({"fusion.backThickness":1.1})
        self.assertEqual(old.body.cavity,new.body.cavity)
        self.assertEqual(old.body.floor_z,new.body.floor_z)
        self.assertAlmostEqual(new.body.rear_z,-1.5)
        self.assertAlmostEqual(new.magnets.rear_skin,.45)
        self.assertAlmostEqual(new.openings[0].transitions.exterior_sections[1].vertical_radius,1.3)
        self.assertAlmostEqual(new.openings[0].transitions.exterior_sections[1].radial_radius,1.2)

    def test_rear_gap_fit_and_wall_height_recalculate_intended_datums(self):
        edited = self.plan({"fusion.fitClearance":.4,"fusion.rearAirGap":.45,"preview.wallHeight":8.65})
        self.assertAlmostEqual(edited.body.floor_z,-.45)
        self.assertAlmostEqual(edited.body.wall_top_z,8.2)
        self.assertAlmostEqual(edited.body.cavity.bounds().size.x,72.43)
        self.assertAlmostEqual(edited.magnets.glass_gap_with_finish,.10)
        self.assertEqual(edited.body.factory.width,71.63)

    def test_merged_control_opening_is_uninterrupted_and_g2(self):
        p = self.plan()
        self.assertEqual(len(p.openings),3)
        left = p.openings[1]
        self.assertEqual(left.features,("side","camera-control"))
        self.assertEqual(len(left.transitions.approach),3)
        self.assertEqual(len(left.transitions.departure),3)
        self.assertAlmostEqual(left.transitions.plateau.start.x,45.68)
        self.assertAlmostEqual(left.transitions.plateau.end.x,110.7903735687775)
        self.assertEqual(left.transitions.plateau.start.y,left.transitions.plateau.end.y)
        chain = (*left.transitions.approach,left.transitions.plateau,*left.transitions.departure)
        self.assertTrue(all(continuity_at_join(a,b).g2 for a,b in zip(chain,chain[1:])))
        self.assertGreater(left.transitions.transverse_material_lower,.99)
        self.assertTrue(left.transitions.support_tool)
        self.assertIsNone(p.openings[-1].transitions.support_tool)

    def test_access_variants_drive_clearance_and_low_lips(self):
        changed = self.plan({
            "fusion.buttonCutoutExtraClearance":.6,"fusion.bottomCutoutExtraClearance":.51,
            "fusion.openCutoutTransitionLength":7.,"fusion.openCutoutButtonLipHeight":.75,
            "fusion.openCutoutControlLipHeight":.30,"fusion.openCutoutBottomLipHeight":.16,
        })
        for o,z in zip(changed.openings,(.35,-.1,-.24),strict=True):
            self.assertAlmostEqual(o.low-o.start,7.)
            self.assertAlmostEqual(o.lip_z,z)
            self.assertGreater(o.minimum_clearance,0.)
        widened = self.plan({"preview.openingWindows":(OpeningWindow("right",29.7,69.),)})
        self.assertEqual((widened.openings[0].low,widened.openings[0].high),(29.7,69.))

    def test_rejects_invalid_wall_front_fit_and_support(self):
        for changes,code in (
            ({"fusion.wallThickness":.5},"body.thickness"),({"preview.fitX":.4},"offset.anisotropic"),
            ({"preview.wallHeight":8.},"body.phone"),({"fusion.supportTop":1.},"body.supportPhone"),
            ({"fusion.fitClearance":.4,"preview.fitX":.4},"configuration.duplicate"),
        ):
            with self.subTest(changes=changes): self.fails(code,changes)

    def test_rejects_obstructed_unsupported_and_overlapping_access(self):
        for changes,code in (
            ({"fusion.openCutoutTransitionLength":18.},"access.corner"),
            ({"fusion.openCutoutControlLipHeight":.51},"access.obstruction"),
            ({"preview.openingWindows":(OpeningWindow("right",30.,66.),)},"access.window"),
            ({"preview.openingStrategy":"closedButtons"},"access.strategy"),
            ({"preview.openingStrategy":"separateOpen"},"access.neighbor"),
        ):
            with self.subTest(changes=changes): self.fails(code,changes)

    def test_incomplete_factory_access_data_has_explicit_diagnostics(self):
        phone,t,c,p,k,guard = deepcopy(self.inputs)
        standard = next(record for record in phone["keepouts"] if record.get("applicability")=="standard")
        standard.pop("flareAngleFromSurface")
        self.fails("access.keepout",data=(phone,t,c,p,k,guard))
        phone,t,c,p,k,guard = _synthetic(self.inputs)
        phone["microphones"] = [{"id":"bottom-mic","role":"microphone","face":"bottom","diameter":1.,
                                  "evidenceRef":"test.synthetic"}]
        self.fails("access.acousticDatum",data=(phone,t,c,p,k,guard))

    def test_nominal_annulus_capsule_and_stack(self):
        p = self.plan()
        m,s = p.magnets,p.materials
        self.assertEqual(m.center,Point2D(35.815,73.82))
        self.assertAlmostEqual(m.ring.radius,27.5)
        self.assertAlmostEqual(m.ring.inner.segments[0].radius,22.5)
        self.assertAlmostEqual(m.alignment.radius,3.535)
        self.assertAlmostEqual(m.edge_gap,6.8)
        self.assertAlmostEqual(m.pocket_floor_z,-1.05)
        self.assertAlmostEqual(m.rear_skin,.35)
        self.assertAlmostEqual(m.maximum_glue_before_contact,.05)
        self.assertGreater(m.camera_clearance_lower,.6)
        self.assertGreater(m.functional_clearance_lower,.6)
        self.assertAlmostEqual(s.nominal.finish_stack_total,1.85)
        self.assertAlmostEqual(s.camera_retained_stack,1.55)
        self.assertAlmostEqual(s.rear_envelope,1.95)
        self.assertAlmostEqual(s.bare_glass_gap,.10)
        self.assertAlmostEqual(m.glass_gap_with_finish,.05)
        self.assertEqual(s.liner_relief.inner_finish,0)
        self.assertAlmostEqual(s.local_relief_glass_gap,.40)

    def test_magnet_size_position_adhesive_and_disable(self):
        p = self.plan({"fusion.magSafePocketDepth":.63,"fusion.magSafeInsertThickness":.68,
                       "fusion.magSafeOuterDiameter":54.,"fusion.magSafeAlignmentWidth":7.,
                       "preview.alignmentCornerRadius":3.2,"preview.magnetAdhesive":.015})
        self.assertAlmostEqual(p.magnets.rear_skin,.37)
        self.assertAlmostEqual(p.magnets.glass_gap_with_finish,.035)
        self.assertAlmostEqual(p.magnets.alignment.outline.bounds().size.x,7.)
        positioned = self.plan({"preview.ringCenter":Point2D(36,74),
                                "preview.alignmentCenter":Point2D(37,118)})
        self.assertEqual(positioned.magnets.alignment_center,Point2D(37,118))
        self.assertEqual(positioned.magnets.center_status,"explicitExperimental")
        off = self.plan({"preview.magSafeEnabled":False,"fusion.magSafePocketDepth":-10.})
        self.assertIsNone(off.magnets)
        self.assertEqual(off.materials.nominal.magnet_adhesive,0.)

    def test_magnet_skin_glass_and_collisions_block(self):
        for changes,code in (
            ({"fusion.magSafePocketDepth":.66},"magsafe.skin"),
            ({"preview.magnetAdhesive":.06},"magsafe.glass"),
            ({"preview.ringCenter":Point2D(36,60)},"magsafe.camera"),
            ({"preview.ringCenter":Point2D(44,74)},"magsafe.access"),
            ({"preview.ringCenter":Point2D(1,74)},"magsafe.housing"),
            ({"preview.alignmentCenter":Point2D(37,99)},"magsafe.alignmentGap"),
        ):
            with self.subTest(changes=changes): self.fails(code,changes)

    def test_material_edits_update_glass_and_rear_envelope(self):
        p = self.plan({"v64.LEATHER":.55,"preview.innerAdhesive":.04,"v64.LINING":.22})
        self.assertAlmostEqual(p.materials.nominal.finish_stack_total,1.86)
        self.assertAlmostEqual(p.materials.rear_envelope,2.)
        self.assertAlmostEqual(p.magnets.glass_gap_with_finish,.09)
        self.fails("stack.envelope",{"v64.LEATHER":.70})
        self.fails("stack.glass",{"v64.LINING":.4})

    def test_public_configuration_remains_read_only(self):
        phone,t,c,p,k,guard = self.inputs
        config = {**c,"overrides":{"caseBody":{"fusion.wallThickness":1.8}}}
        self.fails("configuration.readOnly",data=(phone,t,config,p,k,guard))
        self.fails("configuration.unsupportedParameter",{"fusion.phoneWidth":80.})
        self.fails("case.cameraGuard",data=(phone,t,c,p,k,None))
        self.assertEqual(len(PARAMETER_DEPENDENCIES),45)

    def test_synthetic_shapes_without_action_control_or_magsafe(self):
        for width,height,r in ((82.,133.,6.),(95.,155.,12.)):
            with self.subTest(width=width):
                data = _synthetic(self.inputs,width,height,r)
                p = self.plan(data=data)
                self.assertTrue(p.factory_sources[0].startswith("test.synthetic"))
                self.assertAlmostEqual(p.body.bbox.size.x,width+2.6)
                self.assertAlmostEqual(p.body.bbox.size.y,height+2.6)
                self.assertAlmostEqual(p.body.factory.outline.maximum_curvature,1/r)
                self.assertEqual(p.openings[0].features,("volume-up",))
                self.assertEqual(p.openings[1].features,("side",))
                self.assertIn("bottom-group",p.openings[2].features)
                self.assertIsNone(p.magnets)
                self.assertNotEqual(p.openings[2].low,self.baseline.plan.openings[2].low)

    def test_separate_openings_work_when_shoulders_do_not_overlap(self):
        phone,t,c,p,k,guard = _synthetic(self.inputs)
        phone.pop("acousticGroups")
        second = deepcopy(phone["buttons"][0])
        second.update(id="volume-down",role="volume-down")
        second["center"]["y"] = 86.
        phone["buttons"].append(second)
        models = self.plan({"preview.openingStrategy":"separateOpen"},data=(phone,t,c,p,k,guard))
        self.assertEqual([o.features for o in models.openings[:2]],[("volume-up",),("volume-down",)])
        self.assertLess(models.openings[0].end,models.openings[1].start)

    def test_geometry_execution_uses_no_optional_packages(self):
        command = (
            "import sys; from witnesses import nominal_plan; "
            "assert len(nominal_plan().openings) == 3; "
            "assert not {'adsk', 'numpy', 'jsonschema'}.intersection(sys.modules)"
        )
        result = subprocess.run([sys.executable,"-S","-c",command],
                                env={**os.environ,"PYTHONPATH":str(Path(__file__).resolve().parent)},
                                capture_output=True,text=True)
        self.assertEqual(result.returncode,0,result.stderr)

    def test_independent_mathematics_matches_archived_witnesses(self):
        groups = collect()
        self.assertEqual(len(groups),11)
        for trial in groups:
            with self.subTest(group=trial.name):
                self.assertGreater(trial.count,0)
                self.assertTrue(trial.passed,trial)
