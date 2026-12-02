"""Autodesk adapter. API modules are injected by the manual Fusion entry point."""

from math import dist, isfinite
import platform

from .coordinates import FusionCoordinates
from .native_entities import NativeEntities, NativeError, require
from .native_executor import safe_detail
from .native_plan import COMPONENT, ROOT, SKETCH_TRANSFER_MM, SLICE_KEYS
from .native_validation import box_measurements, check_row, measurement_rows, probe_measurements

BEZIER_KNOTS = (0., 0., 0., 0., 1., 1., 1., 1.)
TRANSFER_CM = FusionCoordinates.length_mm(SKETCH_TRANSFER_MM)
VOLUME_RESOLUTION_MM3 = 1e-5


def collection_rows(collection):
    return [collection.item(i) for i in range(collection.count)]


def xyz(point):
    return point.x, point.y, point.z


def resolve_profile(sketch, area_mm2, segment_count, accuracy):
    profiles = collection_rows(sketch.profiles)
    require(len(profiles) == 1, f"Expected exactly one closed sketch profile, got {len(profiles)}.")
    profile = next(iter(profiles))
    loops = collection_rows(profile.profileLoops)
    require(profile.isValid and len(loops) == 1 and loops[0].isOuter
            and loops[0].profileCurves.count == segment_count,
            "The sketch profile is not the intended single boundary.")
    area = profile.areaProperties(accuracy).area * 100
    require(isfinite(area) and abs(area - area_mm2) <= area_mm2 * 0.0001,
            "Sketch profile area deviates from the translated boundary.")
    return profile


class FusionRuntime:
    def __init__(self, app, core, fusion):
        self.app, self.core, self.fusion = app, core, fusion
        self.coordinates = FusionCoordinates()
        self.component = None
        self.design = None
        self.overlap_mm3 = None

    def runtime_info(self):
        return {"fusionVersion": self.app.version, "pythonVersion": platform.python_version()}

    def new_document(self, request_id):
        document = self.app.documents.add(self.core.DocumentTypes.FusionDesignDocumentType)
        require(document is not None and document.isValid, "Fusion did not create a fresh design document.")
        document.name = f"Case Studio TPU Body Prototype Experimental [{request_id}]"
        self.design = self.fusion.Design.cast(document.products.itemByProductType("DesignProductType"))
        require(self.design is not None and self.design.isValid, "The new document has no Fusion Design product.")
        root = self.design.rootComponent
        require(root.occurrences.count == 0 and root.bRepBodies.count == 0,
                "Expected an empty root in the newly created design.")
        self.design.designType = self.fusion.DesignTypes.ParametricDesignType
        return document

    def point(self, coords):
        return self.core.Point3D.create(*(self.coordinates.length_mm(value) for value in coords))

    def to_mm(self, coordinates):
        return tuple(self.coordinates.length_cm(value) for value in coordinates)

    def tag(self, entity, request_id, op_id, role):
        entity.attributes.add("CaseStudio", "BuildRequest", request_id)
        entity.attributes.add("CaseStudio", "GeometryPlanOperation", op_id)
        entity.attributes.add("CaseStudio", "RunRole", role)

    def execute(self, operation, deps, spec, request_id):
        id_, kind = (operation[field] for field in ("id", "kind"))
        refs = operation["geometryRefs"]
        if kind == "createComponent":
            occurrence = self.design.rootComponent.occurrences.addNewComponent(self.core.Matrix3D.create())
            require(occurrence is not None and occurrence.isValid, "Fusion did not create TPU_Case.")
            expected = self.core.Matrix3D.create().asArray()
            require(dist(occurrence.transform2.asArray(), expected) <= 1e-10,
                    "TPU_Case was not created with the canonical identity transform.")
            self.component = occurrence.component
            self.component.name = COMPONENT
            binding = NativeEntities(self.component, {"occurrence": occurrence})
        elif kind == "createPlane":
            row = next(row for row in spec["slices"].values() if row["planeRef"] == refs[0])
            binding = NativeEntities(self.create_plane(deps[0].primary, row["plane"]))
            binding.primary.name = refs[0]
        elif kind == "sketchContour":
            row = next(row for row in spec["slices"].values() if row["reference"] == refs[0])
            binding = self.create_sketch(deps[0].primary, row)
            binding.primary.name = refs[0]
        elif kind == "loft":
            binding = self.build_loft(id_, deps, spec, request_id)
        elif kind == "cut" and id_ == ROOT:
            binding = self.cut(deps[0].primary, deps[1].primary, request_id)
        else:
            raise NativeError(f"No TPU base-body handler for {id_}.")
        self.tag(binding.primary, request_id, id_, operation["resultKind"])
        binding.request_id = request_id
        return binding

    def create_plane(self, component, definition):
        origin, normal = self.coordinates.plane(definition)
        planes = component.constructionPlanes
        recipe = planes.createInput()
        offset = self.core.ValueInput.createByReal(origin[2])
        require(recipe.setByOffset(component.xYConstructionPlane, offset), "Cannot set the section plane offset.")
        plane = planes.add(recipe)
        require(plane is not None and plane.isValid and plane.component.id == component.id,
                "Construction plane was not created in TPU_Case.")
        require(abs(plane.geometry.origin.z - origin[2]) <= TRANSFER_CM
                and dist(xyz(plane.geometry.normal), normal) <= 1e-7,
                "Construction plane has the wrong Z or normal.")
        plane.isLightBulbOn = False
        return plane

    def create_sketch(self, plane, row):
        sketch = self.component.sketches.addWithoutEdges(plane)
        require(sketch is not None and sketch.isValid and sketch.parentComponent.id == self.component.id,
                "Cannot create an empty section sketch in TPU_Case.")
        curves = sketch.sketchCurves
        created = []
        sketch.isComputeDeferred = True
        try:
            for item in row["curves"]:
                model = [self.point((x, y, row["z"])) for x, y in item["points"]]
                local = [sketch.modelToSketchSpace(p) for p in model]
                require(all(abs(p.z) <= TRANSFER_CM for p in local), "Section point lies off its sketch plane.")
                if item["kind"] == "line":
                    entity = curves.sketchLines.addByTwoPoints(*local)
                elif item["kind"] == "arc":
                    entity = curves.sketchArcs.addByThreePoints(*local)
                else:
                    nurbs = self.core.NurbsCurve3D.createNonRational(local, 3, list(BEZIER_KNOTS), False)
                    require(nurbs is not None, "Fusion rejected the clamped cubic NURBS.")
                    entity = curves.sketchFixedSplines.addByNurbsCurve(nurbs)
                require(entity is not None and entity.isValid, "Fusion did not create a section curve.")
                if item["kind"] != "cubicBezier":
                    entity.isFixed = True
                created.append((entity, item["kind"], model))
        finally:
            sketch.isComputeDeferred = False
        for entity, kind, model in created:
            self.verify_curve(entity, kind, model)
        accuracy = self.fusion.CalculationAccuracy.HighCalculationAccuracy
        profile = resolve_profile(sketch, row["area"], len(created), accuracy)
        sketch.isVisible = False
        return NativeEntities(sketch, {"profile": profile, "section": row})

    def verify_curve(self, entity, kind, model):
        accuracy = TRANSFER_CM
        geometry = entity.worldGeometry
        if kind == "cubicBezier":
            ok, poles, degree, knots, rational, weights, periodic = geometry.getData()
            require(ok and degree == 3 and len(poles) == 4 and len(knots) == 8 and not periodic
                    and (not rational or (len(weights) == 4 and max(weights) == min(weights)))
                    and list(knots[:4]) == [knots[0]] * 4
                    and list(knots[-4:]) == [knots[-1]] * 4 and knots[0] < knots[-1],
                    "Fusion changed the cubic NURBS representation.")
            actual = [xyz(p) for p in poles]
        else:
            evaluator = geometry.evaluator
            ok, lo, hi = evaluator.getParameterExtents()
            require(ok, "Curve parameter extents unavailable.")
            parameters = [lo, hi] if kind == "line" else [lo, (lo + hi) / 2, hi]
            ok, points = evaluator.getPointsAtParameters(parameters)
            require(ok and len(points) == len(model), "Cannot verify the native line or arc.")
            actual = [xyz(p) for p in points]
        expected = [xyz(p) for p in model]
        require(any(all(dist(a, b) <= accuracy for a, b in zip(order, expected))
                    for order in (actual, actual[::-1])),
                "Native sketch curve differs from the prepared geometry by more than 0.0001 mm.")

    def feature_result(self, feature, name, request, id_):
        require(feature is not None and feature.isValid, f"{name} did not return a valid feature.")
        health = self.fusion.FeatureHealthStates.HealthyFeatureHealthState
        require(feature.healthState == health, f"{name}: {feature.errorOrWarningMessage or 'Feature is unhealthy.'}")
        require(feature.bodies.count == 1, f"{name} must return exactly one body.")
        body = feature.bodies.item(0)
        self.require_owned_solid(body, name)
        feature.name = name
        self.tag(feature, request, id_, name)
        return body

    def require_owned_solid(self, body, label):
        require(body is not None and body.isValid and body.parentComponent.id == self.component.id
                and body.isSolid and body.lumps.count == 1 and isfinite(body.volume) and body.volume > 0,
                f"{label} must be one valid positive-volume solid owned by TPU_Case.")

    def loft_segment(self, left, right, label, request_id, op_id):
        require(left["section"]["z"] < right["section"]["z"], "Loft stations are out of order.")
        require(left["profile"].isValid and right["profile"].isValid, "Loft profile is no longer valid.")
        lofts = self.component.features.loftFeatures
        recipe = lofts.createInput(self.fusion.FeatureOperations.NewBodyFeatureOperation)
        recipe.isSolid = True
        recipe.isClosed = False
        recipe.isTangentEdgesMerged = False
        for data in (left, right):
            require(recipe.loftSections.add(data["profile"]) is not None, "Cannot add a Loft profile.")
        feature = lofts.add(recipe)
        return feature, self.feature_result(feature, label, request_id, op_id)

    def extend_to_rim(self, outer_top, rim, label, request_id, op_id):
        distance = rim["z"] - outer_top["section"]["z"]
        require(distance > 0 and outer_top["profile"].isValid, "Invalid exterior rim extension.")
        extrudes = self.component.features.extrudeFeatures
        recipe = extrudes.createInput(outer_top["profile"], self.fusion.FeatureOperations.NewBodyFeatureOperation)
        offset = self.core.ValueInput.createByReal(self.coordinates.length_mm(distance))
        extent = self.fusion.DistanceExtentDefinition.create(offset)
        require(recipe.setOneSideExtent(extent, self.fusion.ExtentDirections.PositiveExtentDirection),
                "Cannot set the exterior extension to the screen-opening plane.")
        feature = extrudes.add(recipe)
        return feature, self.feature_result(feature, label, request_id, op_id)

    def combine(self, target, tools, operation, label, request_id, op_id):
        self.require_owned_solid(target, label)
        collection = self.core.ObjectCollection.create()
        for tool in tools:
            self.require_owned_solid(tool, label)
            collection.add(tool)
        combines = self.component.features.combineFeatures
        recipe = combines.createInput(target, collection)
        require(recipe is not None, f"Cannot create {label} input.")
        recipe.operation = operation
        recipe.isKeepToolBodies = False
        recipe.isNewComponent = False
        feature = combines.add(recipe)
        return feature, self.feature_result(feature, label, request_id, op_id)

    def build_loft(self, operation, deps, spec, request_id):
        profiles = [binding.attachments for binding in deps]
        exterior = operation == spec["exterior"]
        section_keys = SLICE_KEYS[:3] if exterior else SLICE_KEYS[3:]
        expected = [spec["slices"][key]["reference"] for key in section_keys]
        require([row["section"]["reference"] for row in profiles] == expected,
                "Loft profile identity changed after preparation.")
        label = "Exterior" if exterior else "Cavity tool"
        segments = [self.loft_segment(a, b, f"{label} span {i}", request_id, operation)
                    for i, (a, b) in enumerate(zip(profiles, profiles[1:]), 1)]
        if exterior:
            segments.append(self.extend_to_rim(profiles[-1], spec["slices"]["screen"],
                                               "Exterior rim extension", request_id, operation))
        operations = self.fusion.FeatureOperations
        feature, body = self.combine(segments[0][1], [row[1] for row in segments[1:]],
                                     operations.JoinFeatureOperation, label, request_id, operation)
        expected_count = 1 if exterior else 2
        require(self.component.bRepBodies.count == expected_count, f"{label} left unexpected bodies.")
        body.name = label
        return NativeEntities(body, {"features": [row[0] for row in segments] + [feature]})

    def cut(self, exterior, tool, request_id):
        self.require_owned_solid(exterior, "Exterior")
        self.require_owned_solid(tool, "Cavity tool")
        manager = self.fusion.TemporaryBRepManager.get()
        overlap = manager.copy(exterior)
        require(overlap is not None and manager.booleanOperation(
            overlap, tool, self.fusion.BooleanTypes.IntersectionBooleanType
        ), "Cannot evaluate the exterior/cavity intersection.")
        overlap_mm3 = self.coordinates.volume_cm(overlap.volume)
        require(overlap.isSolid and overlap_mm3 > VOLUME_RESOLUTION_MM3,
                "Cavity tool has no measurable positive-volume overlap with the exterior.")
        before = self.coordinates.volume_cm(exterior.volume)
        feature, body = self.combine(exterior, [tool], self.fusion.FeatureOperations.CutFeatureOperation,
                                     "TPU seating cavity cut", request_id, ROOT)
        after = self.coordinates.volume_cm(body.volume)
        require(self.component.bRepBodies.count == 1 and before > after > 0,
                "Cut left extra bodies or failed to remove material.")
        self.overlap_mm3 = overlap_mm3
        body.name = "TPU Body Prototype"
        return NativeEntities(body, {"feature": feature})

    def ray(self, origin, axis):
        points = self.core.ObjectCollection.create()
        direction = self.core.Vector3D.create(*(float(i == axis) for i in range(3)))
        entities = self.component.findBRepUsingRay(self.point(origin), direction,
            self.fusion.BRepEntityTypes.BRepFaceEntityType, TRANSFER_CM, False, points)
        if entities is None or entities.count != points.count:
            return []
        values = sorted(self.coordinates.length_cm(xyz(p)[axis]) for p in collection_rows(points))
        result = []
        for value in values:
            if not result or value - result[-1] > self.coordinates.length_cm(TRANSFER_CM):
                result.append(value)
        return result

    def measure(self, document, body, spec, checks):
        root = self.design.rootComponent
        count = self.component.bRepBodies.count
        self.require_owned_solid(body, "TPU prototype")
        shell = body.shells.item(0) if body.shells.count == 1 else None
        topology = (count == 1 and root.bRepBodies.count == 0 and root.allOccurrences.count == 1
                    and shell is not None and shell.isValid and shell.isClosed and not shell.isVoid)
        checks["native.topology"] = check_row("native.topology", "pass" if topology else "fail",
            f"{count} bodies in TPU_Case, {body.lumps.count} lump, {body.shells.count} shells.")
        checks["native.overlap"] = check_row("native.overlap", "pass",
            f"Cavity tool intersection measured {self.overlap_mm3:.6g} mm³ before Cut.")
        checks["native.transitions"] = check_row("native.transitions", "inconclusive",
            "Loft continuity, local thickness minima and complete phone-fit envelope require further verification.")

        box = body.preciseBoundingBox
        lo, hi = (self.to_mm(xyz(point)) for point in (box.minPoint, box.maxPoint))
        actuals = box_measurements(lo, hi)
        actuals["body.volume"] = self.coordinates.volume_cm(body.volume)
        x, y = ((a + b) / 2 for a, b in zip(lo[:2], hi[:2]))
        probe_z = spec["probeZ"]
        try:
            vertical = self.ray((x, y, lo[2] - 1), 2)
            along_x = self.ray((lo[0] - 1, y, probe_z), 0)
            along_y = self.ray((x, lo[1] - 1, probe_z), 1)
            actuals.update(probe_measurements(spec, vertical, along_x, along_y))
            number = self.fusion.PointContainment
            slab = body.pointContainment(self.point((x, y, (lo[2] + spec["slices"]["floor"]["z"]) / 2)))
            void = body.pointContainment(self.point((x, y, (spec["slices"]["floor"]["z"] + hi[2]) / 2)))
            above = body.pointContainment(self.point((x, y, hi[2] + 1)))
            if number.UnknownPointContainment in (slab, void, above):
                status = "inconclusive"
            elif slab != number.PointInsidePointContainment or void != number.PointOutsidePointContainment or (
                above != number.PointOutsidePointContainment
            ):
                status = "fail"
            else:
                status = "pass" if "body.floorZ" in actuals else "inconclusive"
            checks["native.cavity"] = check_row("native.cavity", status,
                "Point containment checks the rear panel and void. A central +Z ray checks the open passage.")
        except (RuntimeError, AttributeError, TypeError, ValueError) as error:
            checks["native.cavity"] = check_row("native.cavity", "inconclusive",
                                               "Ray or point containment unavailable. " + safe_detail(error))
        rows = measurement_rows(spec["measurements"], actuals)
        comparable = [row["status"] for row in rows if row["expected"] is not None]
        status = "fail" if "fail" in comparable else "pass" if all(x == "pass" for x in comparable) else "inconclusive"
        checks["native.dimensions"] = check_row("native.dimensions", status,
            "Compared measured BRep bounds and centreline cross-sections using a 0.03 mm prototype tolerance.")
        return count, actuals, checks
