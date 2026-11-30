# Индекс функций CAD и офлайн-проверок

Статический снимок Python-кода на `7d390f7`. Ссылки ведут к определению, а третий столбец показывает прямые вызовы в теле. Отдельно включены вложенные функции. Выражения Fusion, доступ к полям и dispatch через переменные не образуют полный статический граф. `self`, `original`, `s`, `v51` и другие обозначения соответствуют именам в исходнике. Математические операции и стандартные функции Python вынесены из краткого графа, когда их можно определить статически.

| Область | Функций и методов |
| --- | ---: |
| `FusionIPhone16Case/` | 116 |
| `FusionIPhone16CaseV64/` | 33 |
| `FusionSplineExperiment/` | 35 |
| `tests/` | 261 |
| `tools/` | 89 |
| Всего | **534** |

См. [семантический аудит CAD](cad-engine-audit.md) для конкретных классов Fusion API, порядка построения и границ переиспользования.

## `FusionIPhone16Case/FusionIPhone16Case.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `vi` | [L45](../../FusionIPhone16Case/FusionIPhone16Case.py#L45) | `adsk.core.ValueInput.createByString` |
| `point` | [L49](../../FusionIPhone16Case/FusionIPhone16Case.py#L49) | `adsk.core.Point3D.create` |
| `objects` | [L53](../../FusionIPhone16Case/FusionIPhone16Case.py#L53) | `adsk.core.ObjectCollection.create`, `result.add` |
| `DiagnosticLog.__init__` | [L61](../../FusionIPhone16Case/FusionIPhone16Case.py#L61) | `Path` |
| `DiagnosticLog.emit` | [L64](../../FusionIPhone16Case/FusionIPhone16Case.py#L64) | `datetime.now`, `datetime.now().isoformat`, `json.dumps`, `self.path.open`, `stream.flush`, `stream.write` |
| `SketchState.__init__` | [L74](../../FusionIPhone16Case/FusionIPhone16Case.py#L74) | — |
| `SketchState.__getitem__` | [L82](../../FusionIPhone16Case/FusionIPhone16Case.py#L82) | — |
| `Builder.__init__` | [L90](../../FusionIPhone16Case/FusionIPhone16Case.py#L90) | — |
| `Builder.remember` | [L100](../../FusionIPhone16Case/FusionIPhone16Case.py#L100) | — |
| `Builder.fresh` | [L106](../../FusionIPhone16Case/FusionIPhone16Case.py#L106) | `cast`, `self.d.findEntityByToken`, `self.remember` |
| `Builder.refresh_state` | [L130](../../FusionIPhone16Case/FusionIPhone16Case.py#L130) | `math.dist`, `self.fresh`, `self.log`, `self.snapshot` |
| `Builder.recompute_for_validation` | [L153](../../FusionIPhone16Case/FusionIPhone16Case.py#L153) | `self.d.computeAll`, `self.fresh`, `self.log`, `self.refresh_state`, `sk.compute`, `timeline.moveToEnd` |
| `Builder.log` | [L186](../../FusionIPhone16Case/FusionIPhone16Case.py#L186) | `self.diagnostic_log.emit` |
| `Builder.snapshot` | [L191](../../FusionIPhone16Case/FusionIPhone16Case.py#L191) | — |
| `Builder.operation` | [L205](../../FusionIPhone16Case/FusionIPhone16Case.py#L205) | `action`, `self.log`, `self.snapshot` |
| `Builder.internal_unit` | [L231](../../FusionIPhone16Case/FusionIPhone16Case.py#L231) | — |
| `Builder.evaluate_live` | [L242](../../FusionIPhone16Case/FusionIPhone16Case.py#L242) | `math.isfinite`, `re.sub`, `self.d.unitsManager.evaluateExpression`, `self.d.unitsManager.isValidExpression` |
| `Builder.evaluate_live.replace` | [L251](../../FusionIPhone16Case/FusionIPhone16Case.py#L251) | `self.d.userParameters.itemByName`, `self.evaluate_live`, `self.internal_unit` |
| `Builder.value` | [L276](../../FusionIPhone16Case/FusionIPhone16Case.py#L276) | `self.evaluate_live` |
| `Builder.mm` | [L279](../../FusionIPhone16Case/FusionIPhone16Case.py#L279) | `self.value` |
| `Builder.parameter_snapshot` | [L282](../../FusionIPhone16Case/FusionIPhone16Case.py#L282) | `self.evaluate_live`, `self.internal_unit` |
| `Builder.expected_dimensions` | [L294](../../FusionIPhone16Case/FusionIPhone16Case.py#L294) | `specs.expected` |
| `Builder.sketch` | [L305](../../FusionIPhone16Case/FusionIPhone16Case.py#L305) | `SketchState`, `point`, `self.c.sketches.add`, `self.log`, `self.remember`, `self.snapshot`, `sk.sketchPoints.add` |
| `Builder.seed_point` | [L331](../../FusionIPhone16Case/FusionIPhone16Case.py#L331) | `point`, `seed.distanceTo`, `self.operation`, `self.remember`, `self.snapshot`, `state.sketch.sketchPoints.add` |
| `Builder.coordinate_datum` | [L348](../../FusionIPhone16Case/FusionIPhone16Case.py#L348) | `coordinates.coordinate_key`, `gc.addHorizontal`, `gc.addVertical`, `point`, `self.operation`, `self.remember`, `self.seed_point`, `self.value`, `state.sketch.sketchCurves.sketchLines.addByTwoPoints`, `state.sketch.sketchDimensions.addDistanceDimension` |
| `Builder.coordinate_datum.assign` | [L377](../../FusionIPhone16Case/FusionIPhone16Case.py#L377) | — |
| `Builder.xy` | [L388](../../FusionIPhone16Case/FusionIPhone16Case.py#L388) | `coordinates.coordinate_key`, `mapped`, `self.coordinate_datum`, `self.log`, `self.operation`, `self.seed_point`, `sk.geometricConstraints.addHorizontalPoints`, `sk.geometricConstraints.addVerticalPoints` |
| `Builder.xy.mapped` | [L391](../../FusionIPhone16Case/FusionIPhone16Case.py#L391) | — |
| `Builder.rect` | [L418](../../FusionIPhone16Case/FusionIPhone16Case.py#L418) | `self.operation`, `self.xy`, `state[0].sketchCurves.sketchLines.addByTwoPoints` |
| `Builder.circle` | [L425](../../FusionIPhone16Case/FusionIPhone16Case.py#L425) | `point`, `self.operation`, `self.remember`, `self.value`, `self.xy`, `state[0].sketchCurves.sketchCircles.addByCenterRadius`, `state[0].sketchDimensions.addRadialDimension` |
| `Builder.circle.assign` | [L435](../../FusionIPhone16Case/FusionIPhone16Case.py#L435) | — |
| `Builder.datum_diagnostic` | [L442](../../FusionIPhone16Case/FusionIPhone16Case.py#L442) | `coordinates.coordinate_key`, `result.update`, `self.mm`, `self.snapshot` |
| `Builder.coordinate_failure` | [L459](../../FusionIPhone16Case/FusionIPhone16Case.py#L459) | `g.distanceTo`, `json.dumps`, `math.sqrt`, `self.datum_diagnostic`, `self.log`, `self.parameter_snapshot` |
| `Builder.verify_coordinates` | [L495](../../FusionIPhone16Case/FusionIPhone16Case.py#L495) | `actual.distanceTo`, `actual.geometry.distanceTo`, `circle.centerSketchPoint.geometry.distanceTo`, `point`, `self.coordinate_failure`, `self.value` |
| `Builder.capsule` | [L514](../../FusionIPhone16Case/FusionIPhone16Case.py#L514) | `self.circle`, `self.rect` |
| `Builder.opening_spline` | [L524](../../FusionIPhone16Case/FusionIPhone16Case.py#L524) | `self.operation`, `self.remember`, `state.sketch.sketchCurves.sketchControlPointSplines.add` |
| `Builder.opening_line` | [L532](../../FusionIPhone16Case/FusionIPhone16Case.py#L532) | `self.operation`, `state.sketch.sketchCurves.sketchLines.addByTwoPoints` |
| `Builder.wall_opening_profile` | [L536](../../FusionIPhone16Case/FusionIPhone16Case.py#L536) | `self.finish`, `self.notch_lip_top`, `self.opening_line`, `self.opening_spline`, `self.xy` |
| `Builder.notch_definitions` | [L568](../../FusionIPhone16Case/FusionIPhone16Case.py#L568) | — |
| `Builder.notch_outside` | [L584](../../FusionIPhone16Case/FusionIPhone16Case.py#L584) | — |
| `Builder.notch_lip_top` | [L588](../../FusionIPhone16Case/FusionIPhone16Case.py#L588) | — |
| `Builder.check_cutout_layout` | [L591](../../FusionIPhone16Case/FusionIPhone16Case.py#L591) | `math.sqrt`, `self.bottom_outline_station`, `self.check_cutout_protected_features`, `self.check_original_access_envelopes`, `self.log`, `self.mm`, `self.notch_definitions`, `self.notch_lip_top`, `self.notch_outside` |
| `Builder.check_original_access_envelopes` | [L651](../../FusionIPhone16Case/FusionIPhone16Case.py#L651) | `math.sqrt` |
| `Builder.check_cutout_protected_features` | [L694](../../FusionIPhone16Case/FusionIPhone16Case.py#L694) | `gap`, `self.camera_opening_geometry`, `self.mag_safe_layout`, `self.mm`, `self.notch_box` |
| `Builder.check_cutout_protected_features.gap` | [L702](../../FusionIPhone16Case/FusionIPhone16Case.py#L702) | `math.hypot` |
| `Builder.check_solid_box` | [L724](../../FusionIPhone16Case/FusionIPhone16Case.py#L724) | `adsk.core.OrientedBoundingBox3D.create`, `adsk.core.Vector3D.create`, `manager.booleanOperation`, `manager.createBox`, `math.isfinite`, `math.prod`, `point`, `self.log` |
| `Builder.notch_box` | [L760](../../FusionIPhone16Case/FusionIPhone16Case.py#L760) | — |
| `Builder.bottom_outline_station` | [L768](../../FusionIPhone16Case/FusionIPhone16Case.py#L768) | `at`, `self.mm` |
| `Builder.bottom_outline_station.at` | [L776](../../FusionIPhone16Case/FusionIPhone16Case.py#L776) | `math.hypot` |
| `Builder.verify_cutout_material` | [L797](../../FusionIPhone16Case/FusionIPhone16Case.py#L797) | `math.acos`, `math.cos`, `math.hypot`, `math.sin`, `probe`, `self.bottom_outline_station`, `self.log`, `self.mm` |
| `Builder.verify_cutout_material.probe` | [L811](../../FusionIPhone16Case/FusionIPhone16Case.py#L811) | `self.check_solid_box`, `self.notch_box` |
| `Builder.verify_open_cutouts` | [L875](../../FusionIPhone16Case/FusionIPhone16Case.py#L875) | `self.check_cutout_layout`, `self.verify_camera_opening`, `self.verify_cutout_material` |
| `Builder.check_camera_empty` | [L881](../../FusionIPhone16Case/FusionIPhone16Case.py#L881) | `manager.booleanOperation`, `math.isfinite`, `self.log` |
| `Builder.capsule_gap` | [L895](../../FusionIPhone16Case/FusionIPhone16Case.py#L895) | `math.hypot` |
| `Builder.camera_radius` | [L902](../../FusionIPhone16Case/FusionIPhone16Case.py#L902) | — |
| `Builder.camera_opening_geometry` | [L914](../../FusionIPhone16Case/FusionIPhone16Case.py#L914) | `math.hypot`, `self.camera_radius`, `self.evaluate_live`, `self.mm`, `specs.flash_optical_radius` |
| `Builder.aperture_segment_gap` | [L980](../../FusionIPhone16Case/FusionIPhone16Case.py#L980) | `distance` |
| `Builder.aperture_segment_gap.distance` | [L986](../../FusionIPhone16Case/FusionIPhone16Case.py#L986) | `math.dist`, `math.hypot` |
| `Builder.camera_native_bands` | [L1001](../../FusionIPhone16Case/FusionIPhone16Case.py#L1001) | `math.ceil`, `self.camera_radius` |
| `Builder.camera_housing_margins` | [L1010](../../FusionIPhone16Case/FusionIPhone16Case.py#L1010) | `math.hypot`, `self.mm`, `transform` |
| `Builder.check_camera_layout` | [L1035](../../FusionIPhone16Case/FusionIPhone16Case.py#L1035) | `g.pop`, `g.update`, `self.aperture_segment_gap`, `self.camera_housing_margins`, `self.camera_native_bands`, `self.camera_opening_geometry`, `self.camera_radius`, `self.capsule_gap`, `self.log`, `self.mag_safe_layout`, `self.mm` |
| `Builder.optical_cut_sketch` | [L1077](../../FusionIPhone16Case/FusionIPhone16Case.py#L1077) | `self.axis_plane`, `self.finish`, `self.opening_line`, `self.opening_spline`, `self.sketch`, `self.xy` |
| `Builder.camera_meridian` | [L1109](../../FusionIPhone16Case/FusionIPhone16Case.py#L1109) | `meridian.insert` |
| `Builder.require_one_optical_body` | [L1138](../../FusionIPhone16Case/FusionIPhone16Case.py#L1138) | — |
| `Builder.revolve_aperture` | [L1145](../../FusionIPhone16Case/FusionIPhone16Case.py#L1145) | `inp.setAngleExtent`, `revolves.add`, `revolves.createInput`, `self.log`, `self.remember`, `self.require_one_optical_body`, `vi` |
| `Builder.add_camera_openings` | [L1161](../../FusionIPhone16Case/FusionIPhone16Case.py#L1161) | `self.camera_meridian`, `self.extrude`, `self.optical_cut_sketch`, `self.require_one_optical_body`, `self.revolve_aperture` |
| `Builder.temporary_aperture_frustum` | [L1178](../../FusionIPhone16Case/FusionIPhone16Case.py#L1178) | `manager.createCylinderOrCone`, `point` |
| `Builder.camera_temporary_capsule` | [L1186](../../FusionIPhone16Case/FusionIPhone16Case.py#L1186) | `adsk.core.OrientedBoundingBox3D.create`, `adsk.core.Vector3D.create`, `manager.booleanOperation`, `manager.createBox`, `point`, `self.temporary_aperture_frustum` |
| `Builder.require_optical_material` | [L1199](../../FusionIPhone16Case/FusionIPhone16Case.py#L1199) | `manager.booleanOperation` |
| `Builder.verify_optical_sections` | [L1207](../../FusionIPhone16Case/FusionIPhone16Case.py#L1207) | `math.cos`, `math.sin`, `point`, `self.body.pointContainment`, `self.camera_radius` |
| `Builder.verify_camera_opening` | [L1236](../../FusionIPhone16Case/FusionIPhone16Case.py#L1236) | `flash`, `self.camera_native_bands`, `self.check_camera_empty`, `self.check_camera_layout`, `self.log`, `self.mag_safe_panel_planes`, `self.require_optical_material`, `self.verify_optical_sections`, `slab` |
| `Builder.verify_camera_opening.slab` | [L1249](../../FusionIPhone16Case/FusionIPhone16Case.py#L1249) | `self.camera_temporary_capsule` |
| `Builder.verify_camera_opening.flash` | [L1259](../../FusionIPhone16Case/FusionIPhone16Case.py#L1259) | `self.temporary_aperture_frustum` |
| `Builder.rear_panel_plane` | [L1272](../../FusionIPhone16Case/FusionIPhone16Case.py#L1272) | `adsk.core.Plane.cast`, `self.log`, `self.value` |
| `Builder.mag_safe_layout` | [L1293](../../FusionIPhone16Case/FusionIPhone16Case.py#L1293) | `self.camera_opening_geometry`, `self.capsule_gap`, `self.mm` |
| `Builder.mag_safe_sketches` | [L1337](../../FusionIPhone16Case/FusionIPhone16Case.py#L1337) | `self.axis_plane`, `self.capsule`, `self.circle`, `self.finish`, `self.mag_safe_layout`, `self.sketch` |
| `Builder.mag_safe_ring_profile` | [L1352](../../FusionIPhone16Case/FusionIPhone16Case.py#L1352) | — |
| `Builder.mag_safe_cut` | [L1367](../../FusionIPhone16Case/FusionIPhone16Case.py#L1367) | `adsk.fusion.DistanceExtentDefinition.create`, `adsk.fusion.OffsetStartDefinition.create`, `inp.setOneSideExtent`, `objects`, `self.c.features.extrudeFeatures.add`, `self.c.features.extrudeFeatures.createInput`, `self.operation`, `self.remember`, `sk.xDirection.crossProduct`, `vi` |
| `Builder.mag_safe_temporary` | [L1388](../../FusionIPhone16Case/FusionIPhone16Case.py#L1388) | `adsk.core.OrientedBoundingBox3D.create`, `adsk.core.Vector3D.create`, `cylinder`, `manager.booleanOperation`, `manager.createBox`, `point`, `self.mag_safe_layout` |
| `Builder.mag_safe_temporary.cylinder` | [L1392](../../FusionIPhone16Case/FusionIPhone16Case.py#L1392) | `manager.createCylinderOrCone`, `point` |
| `Builder.mag_safe_material_check` | [L1413](../../FusionIPhone16Case/FusionIPhone16Case.py#L1413) | `manager.booleanOperation`, `self.log` |
| `Builder.mag_safe_panel_planes` | [L1424](../../FusionIPhone16Case/FusionIPhone16Case.py#L1424) | `adsk.core.Plane.cast`, `self.log`, `self.mm`, `self.rear_panel_plane`, `self.value` |
| `Builder.mag_safe_floor_faces` | [L1443](../../FusionIPhone16Case/FusionIPhone16Case.py#L1443) | `adsk.core.Plane.cast`, `math.hypot`, `self.log`, `self.mag_safe_layout` |
| `Builder.verify_magsafe` | [L1464](../../FusionIPhone16Case/FusionIPhone16Case.py#L1464) | `manager.booleanOperation`, `manager.createCylinderOrCone`, `point`, `self.log`, `self.mag_safe_floor_faces`, `self.mag_safe_layout`, `self.mag_safe_material_check`, `self.mag_safe_panel_planes`, `self.mag_safe_temporary` |
| `Builder.add_magsafe` | [L1494](../../FusionIPhone16Case/FusionIPhone16Case.py#L1494) | `manager.booleanOperation`, `manager.copy`, `math.isfinite`, `self.log`, `self.mag_safe_cut`, `self.mag_safe_layout`, `self.mag_safe_material_check`, `self.mag_safe_panel_planes`, `self.mag_safe_ring_profile`, `self.mag_safe_sketches`, `self.mag_safe_temporary`, `self.mm`, `self.recompute_for_validation`, `self.verify_magsafe` |
| `Builder.finish` | [L1542](../../FusionIPhone16Case/FusionIPhone16Case.py#L1542) | `self.log`, `self.verify_coordinates` |
| `Builder.plane` | [L1553](../../FusionIPhone16Case/FusionIPhone16Case.py#L1553) | `inp.setByOffset`, `self.c.constructionPlanes.add`, `self.c.constructionPlanes.createInput`, `vi` |
| `Builder.axis_plane` | [L1561](../../FusionIPhone16Case/FusionIPhone16Case.py#L1561) | `self.plane` |
| `Builder.outline` | [L1568](../../FusionIPhone16Case/FusionIPhone16Case.py#L1568) | `last.geometry.distanceTo`, `scale`, `self.finish`, `self.operation`, `self.remember`, `self.sketch`, `self.xy`, `sk.geometricConstraints.addOffset2`, `sk.geometricConstraints.createOffsetInput`, `sk.sketchCurves.sketchControlPointSplines.add`, `sk.sketchCurves.sketchLines.addByTwoPoints`, `transform`, `vi` |
| `Builder.extrude` | [L1619](../../FusionIPhone16Case/FusionIPhone16Case.py#L1619) | `adsk.fusion.DistanceExtentDefinition.create`, `adsk.fusion.OffsetStartDefinition.create`, `inp.setOneSideExtent`, `objects`, `self.c.features.extrudeFeatures.add`, `self.c.features.extrudeFeatures.createInput`, `self.remember`, `sk.xDirection.crossProduct`, `vi` |
| `Builder.fillet_at_z` | [L1649](../../FusionIPhone16Case/FusionIPhone16Case.py#L1649) | `inp.edgeSetInputs.addConstantRadiusEdgeSet`, `objects`, `self.c.features.filletFeatures.add`, `self.c.features.filletFeatures.createInput`, `self.remember`, `self.value`, `vi` |
| `Builder.yz` | [L1664](../../FusionIPhone16Case/FusionIPhone16Case.py#L1664) | `self.axis_plane`, `self.sketch` |
| `Builder.opening_section_sketch` | [L1668](../../FusionIPhone16Case/FusionIPhone16Case.py#L1668) | `self.axis_plane`, `self.sketch` |
| `Builder.opening_bend_curve` | [L1675](../../FusionIPhone16Case/FusionIPhone16Case.py#L1675) | `self.opening_spline`, `self.xy` |
| `Builder.opening_outer_profile` | [L1690](../../FusionIPhone16Case/FusionIPhone16Case.py#L1690) | `self.finish`, `self.notch_outside`, `self.opening_bend_curve`, `self.opening_line`, `self.xy` |
| `Builder.add_opening_blend` | [L1703](../../FusionIPhone16Case/FusionIPhone16Case.py#L1703) | `inp.loftSections.add`, `lofts.add`, `lofts.createInput`, `section.setDirectionEndCondition`, `self.remember`, `vi` |
| `Builder.clear_opening_support` | [L1723](../../FusionIPhone16Case/FusionIPhone16Case.py#L1723) | `self.extrude`, `self.finish`, `self.opening_bend_curve`, `self.opening_line`, `self.opening_section_sketch`, `self.xy` |
| `Builder.add_open_cutout` | [L1741](../../FusionIPhone16Case/FusionIPhone16Case.py#L1741) | `self.add_opening_blend`, `self.axis_plane`, `self.clear_opening_support`, `self.extrude`, `self.mm`, `self.notch_outside`, `self.opening_outer_profile`, `self.opening_section_sketch`, `self.sketch`, `self.wall_opening_profile`, `self.yz` |
| `Builder.verify_built_open_cutouts` | [L1772](../../FusionIPhone16Case/FusionIPhone16Case.py#L1772) | `self.verify_cutout_material` |
| `Builder.verify_housing_wall_sections` | [L1781](../../FusionIPhone16Case/FusionIPhone16Case.py#L1781) | `self.check_solid_box`, `self.log` |
| `Builder.build` | [L1803](../../FusionIPhone16Case/FusionIPhone16Case.py#L1803) | `s[0].sketchCurves.sketchLines.addByTwoPoints`, `self.add_camera_openings`, `self.add_magsafe`, `self.add_open_cutout`, `self.check_camera_layout`, `self.check_cutout_layout`, `self.extrude`, `self.fillet_at_z`, `self.finish`, `self.operation`, `self.outline`, `self.rect`, `self.sketch`, `self.verify_built_open_cutouts`, `self.verify_coordinates`, `self.verify_housing_wall_sections`, `self.xy` |
| `Builder.verify` | [L1840](../../FusionIPhone16Case/FusionIPhone16Case.py#L1840) | `point`, `self.body.pointContainment`, `self.expected_dimensions`, `self.log`, `self.mm`, `self.parameter_snapshot`, `self.recompute_for_validation`, `self.verify_coordinates`, `self.verify_magsafe`, `self.verify_open_cutouts` |
| `Builder.expressions_match` | [L1892](../../FusionIPhone16Case/FusionIPhone16Case.py#L1892) | `coordinates.coordinate_key`, `re.sub` |
| `Builder.check_restored` | [L1902](../../FusionIPhone16Case/FusionIPhone16Case.py#L1902) | `self.expressions_match`, `self.internal_unit` |
| `Builder.save_sweep_results` | [L1917](../../FusionIPhone16Case/FusionIPhone16Case.py#L1917) | `json.dumps` |
| `Builder.set_parameter_expression` | [L1922](../../FusionIPhone16Case/FusionIPhone16Case.py#L1922) | `self.d.modifyParameters`, `self.d.userParameters.itemByName`, `self.log`, `vi` |
| `Builder.sweep` | [L1931](../../FusionIPhone16Case/FusionIPhone16Case.py#L1931) | `self.check_restored`, `self.d.userParameters.itemByName`, `self.expected_dimensions`, `self.log`, `self.parameter_snapshot`, `self.save_sweep_results`, `self.set_parameter_expression`, `self.verify`, `traceback.format_exc` |
| `run` | [L2008](../../FusionIPhone16Case/FusionIPhone16Case.py#L2008) | `Builder`, `DiagnosticLog`, `Path`, `adsk.core.Matrix3D.create`, `adsk.fusion.Design.cast`, `app.activeViewport.fit`, `app.documents.add`, `b.build`, `b.sweep`, `b.verify`, `datetime.now`, `datetime.now().strftime`, `design.unitsManager.isValidExpression`, `design.userParameters.add`, `diagnostic_log.emit`, `json.dumps`, `json.loads`, `manager.createC3MFExportOptions`, `manager.createFusionArchiveExportOptions`, `manager.createSTEPExportOptions`, `manager.createSTLExportOptions`, `manager.execute`, `output.mkdir`, `root.attributes.add`, `root.occurrences.addNewComponent`, `traceback.format_exc`, `ui.messageBox`, `vi` |

## `FusionIPhone16Case/sketch_coordinates.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `coordinate_key` | [L11](../../FusionIPhone16Case/sketch_coordinates.py#L11) | `ast.parse`, `re.sub`, `visit` |
| `coordinate_key.combine` | [L17](../../FusionIPhone16Case/sketch_coordinates.py#L17) | `Fraction` |
| `coordinate_key.scale` | [L23](../../FusionIPhone16Case/sketch_coordinates.py#L23) | — |
| `coordinate_key.constant` | [L26](../../FusionIPhone16Case/sketch_coordinates.py#L26) | — |
| `coordinate_key.visit` | [L29](../../FusionIPhone16Case/sketch_coordinates.py#L29) | `Fraction`, `ast.get_source_segment`, `combine`, `constant`, `scale`, `visit` |

## `FusionIPhone16Case/specs.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `flash_keepout_expression` | [L13](../../FusionIPhone16Case/specs.py#L13) | — |
| `flash_optical_radius` | [L18](../../FusionIPhone16Case/specs.py#L18) | `math.radians`, `math.tan` |
| `expected` | [L141](../../FusionIPhone16Case/specs.py#L141) | `flash_optical_radius`, `math.radians`, `math.tan` |

## `FusionIPhone16CaseV64/FusionIPhone16CaseV64.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `load_script` | [L19](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L19) | `importlib.util.module_from_spec`, `importlib.util.spec_from_file_location`, `spec.loader.exec_module` |
| `require` | [L36](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L36) | — |
| `json_file` | [L42](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L42) | `json.dumps` |
| `pt` | [L46](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L46) | `core.Point3D.create` |
| `spline` | [L50](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L50) | `core.NurbsCurve3D.createNonRational`, `require` |
| `native_boolean` | [L55](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L55) | `math.isfinite`, `mgr.booleanOperation`, `mgr.copy`, `require` |
| `require_solid` | [L65](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L65) | `math.isfinite` |
| `swept_brep` | [L71](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L71) | `add_face`, `core.Line3D.create`, `core.NurbsSurface.create`, `core.Plane.create`, `core.Vector3D.create`, `definition.createBody`, `definition.createEdgeDefinitionByCurve`, `definition.createVertexDefinition`, `definition.lumpDefinitions.add`, `fusion.BRepBodyDefinition.create`, `lump.shellDefinitions.add`, `pt`, `require`, `require_solid`, `s.spline_patches`, `spline` |
| `swept_brep.add_face` | [L89](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L89) | `face.loopDefinitions.add`, `loop.bRepCoEdgeDefinitions.add`, `require`, `shell.faceDefinitions.add` |
| `profile_inputs` | [L125](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L125) | `hashlib.sha256`, `hashlib.sha256(json.dumps(geometry, separators=(',', ':')).encode()).hexdigest`, `hashlib.sha256(raw).hexdigest`, `json.dumps`, `json.dumps(geometry, separators=(',', ':')).encode`, `json.loads`, `s.certified_dimensions` |
| `ExperimentalBuilder.__init__` | [L147](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L147) | `super().__init__` |
| `ExperimentalBuilder.ring` | [L155](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L155) | `s.section_ring` |
| `ExperimentalBuilder.prism` | [L158](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L158) | `self.ring`, `swept_brep` |
| `ExperimentalBuilder.band` | [L161](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L161) | `self.ring`, `swept_brep` |
| `ExperimentalBuilder.fixed_outline` | [L165](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L165) | `core.Point3D.create`, `require`, `s.spline_patches`, `self.finish`, `self.ring`, `self.sketch`, `sketch.modelToSketchSpace`, `sketch.sketchCurves.sketchFixedSplines.addByNurbsCurve`, `spline` |
| `ExperimentalBuilder.check_camera_layout` | [L182](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L182) | `s.low_boundaries`, `self.log`, `self.mm` |
| `ExperimentalBuilder.add_camera_openings` | [L204](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L204) | `self.axis_plane`, `self.extrude`, `self.fixed_outline`, `self.require_one_optical_body` |
| `ExperimentalBuilder.verify_camera_opening` | [L217](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L217) | `native_boolean`, `self.band`, `self.check_camera_layout`, `self.mag_safe_panel_planes`, `self.mm`, `self.prism` |
| `ExperimentalBuilder.sync_frame` | [L234](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L234) | `feature.finishEdit`, `feature.startEdit`, `feature.updateBody`, `features.add`, `require`, `require_solid`, `s.frame_rings`, `self.frame_component.bRepBodies.add`, `swept_brep` |
| `ExperimentalBuilder.flash_masks` | [L258](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L258) | `radius`, `self.evaluate_live`, `self.mm`, `self.temporary_aperture_frustum` |
| `ExperimentalBuilder.flash_masks.radius` | [L265](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L265) | `original.specs.flash_optical_radius` |
| `ExperimentalBuilder.verify_retention` | [L275](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L275) | `native_boolean`, `self.band`, `self.ring`, `swept_brep` |
| `ExperimentalBuilder.verify_assembly` | [L298](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L298) | `core.Matrix3D.create`, `core.Vector3D.create`, `frame.pointContainment`, `math.radians`, `math.tan`, `mgr.copy`, `mgr.transform`, `native_boolean`, `pt`, `radius`, `require`, `require_solid`, `self.camera_temporary_capsule`, `self.check_camera_layout`, `self.flash_masks`, `self.log`, `self.mm`, `self.prism`, `self.sync_frame`, `self.temporary_aperture_frustum`, `self.verify_retention` |
| `ExperimentalBuilder.verify` | [L361](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L361) | `self.verify_assembly`, `super().verify` |
| `ExperimentalBuilder.check_restored` | [L372](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L372) | `super().check_restored` |
| `export_parts` | [L378](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L378) | `create`, `filename.endswith`, `manager.execute`, `require` |
| `run` | [L400](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L400) | `ExperimentalBuilder`, `app.activeViewport.fit`, `app.documents.add`, `builder.build`, `builder.check_restored`, `builder.sweep`, `builder.verify`, `core.Matrix3D.create`, `datetime.now`, `datetime.now().strftime`, `design.unitsManager.isValidExpression`, `design.userParameters.add`, `export_parts`, `fusion.Design.cast`, `json.loads`, `json_file`, `log.emit`, `original.DiagnosticLog`, `original.vi`, `output.mkdir`, `profile_inputs`, `require`, `root.attributes.add`, `root.occurrences.addNewComponent`, `traceback.format_exc`, `ui.messageBox` |

## `FusionIPhone16CaseV64/specs.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `certified_dimensions` | [L24](../../FusionIPhone16CaseV64/specs.py#L24) | — |
| `low_boundaries` | [L34](../../FusionIPhone16CaseV64/specs.py#L34) | — |
| `frame_rings` | [L41](../../FusionIPhone16CaseV64/specs.py#L41) | `low_boundaries` |
| `section_ring` | [L60](../../FusionIPhone16CaseV64/specs.py#L60) | — |
| `periodic_span` | [L65](../../FusionIPhone16CaseV64/specs.py#L65) | — |
| `spline_patches` | [L76](../../FusionIPhone16CaseV64/specs.py#L76) | `periodic_span` |

## `FusionSplineExperiment/FusionSplineExperiment.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `module` | [L27](../../FusionSplineExperiment/FusionSplineExperiment.py#L27) | `importlib.util.module_from_spec`, `importlib.util.spec_from_file_location`, `spec.loader.exec_module` |
| `sha` | [L34](../../FusionSplineExperiment/FusionSplineExperiment.py#L34) | `hashlib.sha256`, `hashlib.sha256(path.read_bytes()).hexdigest` |
| `point_mm` | [L38](../../FusionSplineExperiment/FusionSplineExperiment.py#L38) | `adsk.core.Point3D.create` |
| `vi` | [L42](../../FusionSplineExperiment/FusionSplineExperiment.py#L42) | `adsk.core.ValueInput.createByString` |
| `identity` | [L46](../../FusionSplineExperiment/FusionSplineExperiment.py#L46) | — |
| `typed` | [L58](../../FusionSplineExperiment/FusionSplineExperiment.py#L58) | `cast` |
| `dimension_info` | [L64](../../FusionSplineExperiment/FusionSplineExperiment.py#L64) | `identity`, `typed` |
| `constraint_info` | [L75](../../FusionSplineExperiment/FusionSplineExperiment.py#L75) | `identity`, `typed` |
| `point_info` | [L82](../../FusionSplineExperiment/FusionSplineExperiment.py#L82) | `identity` |
| `Log.__init__` | [L98](../../FusionSplineExperiment/FusionSplineExperiment.py#L98) | — |
| `Log.emit` | [L101](../../FusionSplineExperiment/FusionSplineExperiment.py#L101) | `datetime.now`, `datetime.now().isoformat`, `json.dumps`, `self.path.open`, `stream.flush`, `stream.write` |
| `Probe.__init__` | [L110](../../FusionSplineExperiment/FusionSplineExperiment.py#L110) | `adsk.core.Matrix3D.create`, `adsk.fusion.Design.cast`, `app.documents.add`, `point_info`, `point_mm`, `self.component.sketches.add`, `self.design.rootComponent.occurrences.addNewComponent`, `self.design.userParameters.add`, `self.log.emit`, `self.remember`, `self.sketch.sketchPoints.add`, `vi` |
| `Probe.remember` | [L138](../../FusionSplineExperiment/FusionSplineExperiment.py#L138) | — |
| `Probe.fresh` | [L142](../../FusionSplineExperiment/FusionSplineExperiment.py#L142) | `self.design.findEntityByToken`, `type(entity).cast` |
| `Probe.snapshot` | [L154](../../FusionSplineExperiment/FusionSplineExperiment.py#L154) | `attached`, `dimension_info`, `point_info` |
| `Probe.snapshot.attached` | [L157](../../FusionSplineExperiment/FusionSplineExperiment.py#L157) | `constraint_info`, `dimension_info`, `identity` |
| `Probe.dimension_action` | [L189](../../FusionSplineExperiment/FusionSplineExperiment.py#L189) | `action`, `dimension_info`, `self.log.emit`, `self.remember`, `self.sketch.compute`, `self.snapshot`, `traceback.format_exc` |
| `Probe.dimension` | [L214](../../FusionSplineExperiment/FusionSplineExperiment.py#L214) | `adsk.core.Point3D.create`, `self.dimension_action`, `self.sketch.sketchDimensions.addDistanceDimension` |
| `Probe.assign` | [L227](../../FusionSplineExperiment/FusionSplineExperiment.py#L227) | `self.dimension_action` |
| `Probe.assign.action` | [L228](../../FusionSplineExperiment/FusionSplineExperiment.py#L228) | — |
| `Probe.add_spline` | [L237](../../FusionSplineExperiment/FusionSplineExperiment.py#L237) | `p.geometry.distanceTo`, `point_mm`, `self.log.emit`, `self.remember`, `self.sketch.sketchCurves.sketchControlPointSplines.add`, `self.snapshot`, `traceback.format_exc` |
| `Probe.value` | [L265](../../FusionSplineExperiment/FusionSplineExperiment.py#L265) | `math.isfinite`, `re.sub`, `units.evaluateExpression`, `units.isValidExpression` |
| `Probe.value.replace` | [L269](../../FusionSplineExperiment/FusionSplineExperiment.py#L269) | `self.design.userParameters.itemByName` |
| `Probe.target_positions` | [L284](../../FusionSplineExperiment/FusionSplineExperiment.py#L284) | `self.value` |
| `Probe.verify_curve` | [L287](../../FusionSplineExperiment/FusionSplineExperiment.py#L287) | `g.evaluator.getParameterExtents`, `g.evaluator.getPointsAtParameters`, `g.getData`, `math.isfinite`, `p.distanceTo`, `p.geometry.distanceTo`, `point_info`, `point_mm`, `self.coordinates.coordinate_key`, `self.coordinates.cubic_point`, `self.design.computeAll`, `self.design.userParameters.itemByName`, `self.fresh`, `self.log.emit`, `self.sketch.compute`, `self.target_positions`, `timeline.moveToEnd` |
| `Probe.parameter_trials` | [L345](../../FusionSplineExperiment/FusionSplineExperiment.py#L345) | `math.dist`, `self.design.userParameters.itemByName`, `self.edit_parameter`, `self.log.emit`, `self.verify_curve`, `traceback.format_exc` |
| `Probe.edit_parameter` | [L369](../../FusionSplineExperiment/FusionSplineExperiment.py#L369) | `self.coordinates.coordinate_key`, `self.design.modifyParameters`, `self.design.unitsManager.evaluateExpression`, `self.design.userParameters.itemByName`, `self.log.emit`, `vi` |
| `run_case` | [L383](../../FusionSplineExperiment/FusionSplineExperiment.py#L383) | `cache.update`, `key`, `plan.case_dimensions`, `plan.dimensions`, `point_mm`, `probe.add_spline`, `probe.assign`, `probe.dimension`, `probe.log.emit`, `probe.parameter_trials`, `probe.remember`, `probe.sketch.sketchCurves.sketchLines.addByTwoPoints`, `probe.sketch.sketchPoints.add`, `probe.target_positions`, `probe.verify_curve` |
| `run_case.key` | [L388](../../FusionSplineExperiment/FusionSplineExperiment.py#L388) | `probe.coordinates.coordinate_key` |
| `run` | [L457](../../FusionSplineExperiment/FusionSplineExperiment.py#L457) | `Log`, `Probe`, `app.userInterface.messageBox`, `datetime.now`, `datetime.now().strftime`, `entry.update`, `json.dumps`, `json.loads`, `log.emit`, `module`, `output.mkdir`, `run_case`, `sha`, `traceback.format_exc` |

## `FusionSplineExperiment/experiment_plan.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `polygons` | [L5](../../FusionSplineExperiment/experiment_plan.py#L5) | `scale`, `transform` |
| `polygons.scale` | [L7](../../FusionSplineExperiment/experiment_plan.py#L7) | — |
| `label_indices` | [L21](../../FusionSplineExperiment/experiment_plan.py#L21) | `match.groups`, `re.fullmatch` |
| `dimensions` | [L29](../../FusionSplineExperiment/experiment_plan.py#L29) | — |
| `case_dimensions` | [L57](../../FusionSplineExperiment/experiment_plan.py#L57) | `dimensions` |

## `tests/test_camera_frame_v6.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `CameraFrameV6.setUpClass` | [L13](../../tests/test_camera_frame_v6.py#L13) | `json.loads`, `v6.assess` |
| `CameraFrameV6.test_full_nonlinear_v51_seat_has_constant_fit_and_wall` | [L19](../../tests/test_camera_frame_v6.py#L19) | `np.interp`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `v6.Frame`, `v6.sample_tpu_meridian` |
| `CameraFrameV6.test_axial_stack_a_hits_glass_and_relieved_stack_b_clears` | [L35](../../tests/test_camera_frame_v6.py#L35) | `replace`, `self.assertAlmostEqual`, `self.assertLess`, `self.assertTrue`, `v6.Frame`, `v6.assess` |
| `CameraFrameV6.test_inner_flange_needs_a_real_flare_and_clearance_to_housing_and_magnets` | [L49](../../tests/test_camera_frame_v6.py#L49) | `self.assertAlmostEqual`, `self.assertGreater` |
| `CameraFrameV6.test_nominal_outer_leather_cannot_be_captured_even_at_earliest_contact` | [L59](../../tests/test_camera_frame_v6.py#L59) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertFalse`, `self.assertLess` |
| `CameraFrameV6.test_optical_relief_threshold_and_clamping_have_expected_directions` | [L72](../../tests/test_camera_frame_v6.py#L72) | `replace`, `self.assertAlmostEqual`, `self.assertGreater`, `self.assertLess`, `v6.Frame`, `v6.assess`, `v6.flash_at`, `v6.maximum_flash_depth` |
| `CameraFrameV6.test_full_height_flash_obstruction_already_exists_in_documented_section` | [L81](../../tests/test_camera_frame_v6.py#L81) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertLess` |
| `CameraFrameV6.test_preserve_both_positive_flange_captures_and_allowances` | [L93](../../tests/test_camera_frame_v6.py#L93) | `replace`, `self.assertRaisesRegex`, `v6.Frame` |

## `tests/test_camera_frame_v61.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `UnifiedCameraV61.setUpClass` | [L13](../../tests/test_camera_frame_v61.py#L13) | `audit.assess`, `json.loads` |
| `UnifiedCameraV61.test_lower_candidate_uses_full_v51_profile_and_one_joined_path` | [L19](../../tests/test_camera_frame_v61.py#L19) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertLess`, `self.assertTrue` |
| `UnifiedCameraV61.test_g2_at_each_of_four_local_splines_matches_parent_curvature` | [L31](../../tests/test_camera_frame_v61.py#L31) | `audit.curvature`, `audit.unified_outline`, `np.diff`, `np.linalg.norm`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertTrue` |
| `UnifiedCameraV61.test_horizontal_flash_ray_enters_the_actual_rounded_rf_footprint` | [L51](../../tests/test_camera_frame_v61.py#L51) | `self.assertAlmostEqual`, `self.assertGreater`, `self.assertLess` |
| `UnifiedCameraV61.test_uniform_bevel_angles_trade_flash_margin_for_lost_concave_radius` | [L63](../../tests/test_camera_frame_v61.py#L63) | `audit.unified_outline`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreaterEqual`, `self.assertLess`, `self.assertRaisesRegex` |
| `UnifiedCameraV61.test_optical_and_finish_sections_are_checked_separately_from_sweep` | [L77](../../tests/test_camera_frame_v61.py#L77) | `self.assertAlmostEqual`, `self.assertFalse`, `self.assertGreater` |
| `UnifiedCameraV61.test_invalid_geometry_and_wrong_source_are_rejected` | [L87](../../tests/test_camera_frame_v61.py#L87) | `audit.assess`, `audit.rf_left`, `audit.simple_polygon`, `np.array`, `self.assertFalse`, `self.assertRaises`, `self.assertRaisesRegex` |

## `tests/test_camera_frame_v62.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `VariableCameraFrameV62.setUpClass` | [L13](../../tests/test_camera_frame_v62.py#L13) | `audit.assess`, `json.loads` |
| `VariableCameraFrameV62.test_verified_drawing_cross_section_reaches_all_studied_depths` | [L20](../../tests/test_camera_frame_v62.py#L20) | `audit.verify_keepout_section`, `math.sqrt`, `self.assertAlmostEqual`, `self.assertGreater`, `self.assertRaisesRegex` |
| `VariableCameraFrameV62.test_v61_lower_contour_already_reaches_into_keepout_at_tpu` | [L27](../../tests/test_camera_frame_v62.py#L27) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater` |
| `VariableCameraFrameV62.test_nominal_skin_cannot_preserve_clear_light_and_keepout_even_without_wall` | [L36](../../tests/test_camera_frame_v62.py#L36) | `audit.keepout_section`, `math.radians`, `math.tan`, `self.assertAlmostEqual`, `self.assertLess` |
| `VariableCameraFrameV62.test_both_requested_heights_fail_and_show_wall_tradeoff` | [L50](../../tests/test_camera_frame_v62.py#L50) | `self.assertAlmostEqual`, `self.assertGreater`, `self.assertLess` |
| `VariableCameraFrameV62.test_diagnostic_height_law_has_flat_g2_ends_and_clear_high_contacts` | [L61](../../tests/test_camera_frame_v62.py#L61) | `audit.smoothstep`, `audit.smoothstep(np.array([-1.0, 0.0, 1.0, 2.0])).tolist`, `np.array`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertLess`, `self.subTest` |
| `VariableCameraFrameV62.test_lower_case_skin_liner_and_magnet_metadata_remain_nominal` | [L77](../../tests/test_camera_frame_v62.py#L77) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertFalse`, `self.assertGreater`, `self.assertTrue` |

## `tests/test_camera_frame_v63.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `ExpandedFlashLobeV63.setUpClass` | [L12](../../tests/test_camera_frame_v63.py#L12) | `audit.assess`, `json.loads` |
| `ExpandedFlashLobeV63.test_c2_mapping_retains_camera_side_and_moves_farthest_point` | [L19](../../tests/test_camera_frame_v63.py#L19) | `audit.extend_lobe`, `np.array`, `np.linalg.norm`, `np.testing.assert_allclose`, `self.assertLess` |
| `ExpandedFlashLobeV63.test_expansion_beyond_v61_retains_candidate_groove_offsets` | [L31](../../tests/test_camera_frame_v63.py#L31) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertGreaterEqual`, `self.assertTrue`, `self.subTest` |
| `ExpandedFlashLobeV63.test_right_axis_threshold_cannot_clear_every_azimuth` | [L49](../../tests/test_camera_frame_v63.py#L49) | `self.assertAlmostEqual`, `self.assertGreater`, `self.assertLess` |
| `ExpandedFlashLobeV63.test_lower_leather_witness_uses_drawn_section_and_keeps_original_optics` | [L63](../../tests/test_camera_frame_v63.py#L63) | `audit.v62.keepout_section`, `self.assertAlmostEqual`, `self.assertLess` |
| `ExpandedFlashLobeV63.test_independent_horizontal_ray_and_apple_protection_limit` | [L77](../../tests/test_camera_frame_v63.py#L77) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertFalse`, `self.assertGreater` |

## `tests/test_camera_frame_v64.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `ExperimentalFrameGeometry.setUpClass` | [L28](../../tests/test_camera_frame_v64.py#L28) | `json.loads`, `native.profile_inputs` |
| `ExperimentalFrameGeometry.test_occlusion_bounds_cover_actual_generated_control_rings` | [L32](../../tests/test_camera_frame_v64.py#L32) | `(radius - audit.phone.flash_radii(depths)[2] - audit.v6.FLASH_MARGIN).min`, `audit.cubics`, `audit.flash_support_bound`, `audit.phone.flash_radii`, `audit.subdivide`, `np.asarray`, `np.column_stack`, `poles[:, :, 2].max`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertTrue` |
| `ExperimentalFrameGeometry.test_spline_has_matching_position_first_and_second_derivatives` | [L50](../../tests/test_camera_frame_v64.py#L50) | `audit.cubics`, `np.roll`, `np.testing.assert_allclose`, `s.frame_rings`, `s.spline_patches`, `self.assertEqual` |
| `ExperimentalFrameGeometry.test_retention_and_material_stack_have_positive_spacings` | [L63](../../tests/test_camera_frame_v64.py#L63) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreaterEqual`, `self.assertLessEqual` |
| `ExperimentalFrameGeometry.test_keepout_2_violation_volume_and_location_are_auditable` | [L75](../../tests/test_camera_frame_v64.py#L75) | `base64.b64decode`, `mask.any`, `mask.sum`, `math.prod`, `np.count_nonzero`, `np.frombuffer`, `np.unpackbits`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertFalse`, `self.assertGreater`, `self.assertTrue`, `self.subTest`, `voxels[:math.prod(shape)].reshape`, `zlib.decompress` |
| `ExperimentalFrameGeometry.test_changed_cad_geometry_cannot_reuse_a_valid_audit` | [L93](../../tests/test_camera_frame_v64.py#L93) | `(parent / report).write_bytes`, `Path`, `TemporaryDirectory`, `here.mkdir`, `json.dumps`, `json.loads`, `native.profile_inputs`, `parent.mkdir`, `patch.object`, `self.assertRaisesRegex` |
| `BodyDefinition.__init__` | [L112](../../tests/test_camera_frame_v64.py#L112) | `Obj` |
| `BodyDefinition.add_face` | [L120](../../tests/test_camera_frame_v64.py#L120) | `Obj` |
| `BodyDefinition.createVertexDefinition` | [L126](../../tests/test_camera_frame_v64.py#L126) | — |
| `BodyDefinition.createEdgeDefinitionByCurve` | [L129](../../tests/test_camera_frame_v64.py#L129) | — |
| `BodyDefinition.createBody` | [L134](../../tests/test_camera_frame_v64.py#L134) | `Obj` |
| `ExperimentalNativeContract.test_run_names_document_and_two_child_components_with_read_only_root` | [L139](../../tests/test_camera_frame_v64.py#L139) | `Mock`, `Obj`, `Path`, `Path(tmp).glob`, `ReadOnlyRoot`, `TemporaryDirectory`, `builder.build.assert_called_once_with`, `native.run`, `patch.multiple`, `patch.object`, `self.assertEqual`, `self.assertFalse`, `self.assertIs`, `self.assertIsNot` |
| `ExperimentalNativeContract.test_run_names_document_and_two_child_components_with_read_only_root.ReadOnlyRoot.name` | [L146](../../tests/test_camera_frame_v64.py#L146) | — |
| `ExperimentalNativeContract.test_run_names_document_and_two_child_components_with_read_only_root.add_occurrence` | [L152](../../tests/test_camera_frame_v64.py#L152) | `Obj` |
| `ExperimentalNativeContract.test_topology_reuses_oppositely_oriented_edges_at_every_face` | [L191](../../tests/test_camera_frame_v64.py#L191) | `BodyDefinition`, `Counter`, `Obj`, `json.loads`, `native.swept_brep`, `patch.multiple`, `patch.object`, `s.frame_rings`, `s.section_ring`, `self.assertEqual`, `self.assertTrue` |
| `ExperimentalNativeContract.test_live_flash_masks_enclose_both_optical_meridians` | [L219](../../tests/test_camera_frame_v64.py#L219) | `Obj`, `math.radians`, `native.ExperimentalBuilder.flash_masks`, `native.original.specs.flash_optical_radius`, `self.assertGreaterEqual` |
| `ExperimentalNativeContract.test_exports_keep_assembly_and_both_independent_print_parts` | [L230](../../tests/test_camera_frame_v64.py#L230) | `Counter`, `Obj`, `Path`, `method`, `native.export_parts`, `self.assertEqual`, `self.assertIn`, `self.assertIs` |
| `ExperimentalNativeContract.test_exports_keep_assembly_and_both_independent_print_parts.method` | [L232](../../tests/test_camera_frame_v64.py#L232) | `Obj` |

## `tests/test_camera_openings.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `CameraDimensions.test_active_ordinates_and_both_end_sections_match_the_optimised_candidate` | [L19](../../tests/test_camera_openings.py#L19) | `b.check_camera_layout`, `builder`, `json.loads`, `self.assertAlmostEqual`, `self.assertEqual` |
| `CameraDimensions.test_all_316_stations_match_smooth_nonlinear_cubic_spans` | [L42](../../tests/test_camera_openings.py#L42) | `b.camera_meridian`, `b.camera_radius`, `b.mm`, `builder`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertLess` |
| `CameraDimensions.test_flash_and_microphone_clear_the_required_envelopes` | [L64](../../tests/test_camera_openings.py#L64) | `SCRIPT.specs.flash_optical_radius`, `b.camera_opening_geometry`, `builder`, `self.assertAlmostEqual` |
| `CameraDimensions.test_dense_independent_check_preserves_the_optimised_web_and_optical_margin` | [L79](../../tests/test_camera_openings.py#L79) | `abs(camera - original).max`, `audit.flash_radii`, `audit.web_between`, `b.camera_opening_geometry`, `b.camera_radius`, `builder`, `np.array`, `np.interp`, `np.linspace`, `np.unique`, `self.assertAlmostEqual`, `self.assertGreaterEqual`, `self.assertLess` |
| `CameraDimensions.test_default_passes_and_too_narrow_web_stops_before_creating_any_sketch` | [L90](../../tests/test_camera_openings.py#L90) | `b.build`, `b.check_camera_layout`, `builder`, `outline.assert_not_called`, `patch.object`, `self.assertEqual`, `self.assertGreater`, `self.assertRaisesRegex`, `self.subTest`, `u.reset` |
| `CameraDimensions.test_plateau_flash_clipping_and_microphone_errors_remain_active` | [L103](../../tests/test_camera_openings.py#L103) | `b.check_camera_layout`, `builder`, `self.assertRaisesRegex`, `self.subTest`, `u.reset` |
| `CameraDimensions.test_native_bound_accounts_for_gaps_at_different_depths` | [L114](../../tests/test_camera_openings.py#L114) | `b.aperture_segment_gap`, `builder`, `math.sqrt`, `self.assertAlmostEqual`, `self.assertEqual` |
| `CameraNativeContracts.test_meridians_create_a_prismatic_middle_and_two_caps_and_a_conical_flash_cut` | [L124](../../tests/test_camera_openings.py#L124) | `b.add_camera_openings`, `b.mm`, `b.verify_coordinates`, `builder`, `patch.object`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertIs`, `u.reset` |
| `CameraNativeContracts.test_revolve_cuts_only_the_case_and_rejects_multiple_lumps` | [L154](../../tests/test_camera_openings.py#L154) | `Collection`, `Mock`, `SCRIPT.Builder.require_one_optical_body`, `SCRIPT.Builder.revolve_aperture`, `builder`, `inp.setAngleExtent.assert_called_once_with`, `patch.object`, `register`, `revolves.createInput.assert_called_once_with`, `self.assertEqual`, `self.assertIs`, `self.assertRaisesRegex`, `types.SimpleNamespace` |
| `CameraNativeContracts.test_panel_plane_uses_native_face_normal_and_sense` | [L175](../../tests/test_camera_openings.py#L175) | `P3`, `b.rear_panel_plane`, `builder`, `patch.object`, `self.assertAlmostEqual`, `self.assertRaisesRegex`, `types.SimpleNamespace` |
| `CameraNativeContracts.test_actual_verifier_uses_contiguous_camera_slabs_and_conical_flash_masks` | [L187](../../tests/test_camera_openings.py#L187) | `SCRIPT.Builder.verify_camera_opening`, `builder`, `math.radians`, `math.tan`, `patch.object`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater` |
| `CameraNativeContracts.test_native_radius_probes_detect_off_profile_wall` | [L209](../../tests/test_camera_openings.py#L209) | `b.check_camera_layout`, `b.verify_optical_sections`, `builder`, `patch.object`, `self.assertEqual`, `self.assertRaisesRegex`, `types.SimpleNamespace` |
| `CameraNativeContracts.test_native_radius_probes_detect_off_profile_wall.contains` | [L215](../../tests/test_camera_openings.py#L215) | `b.camera_radius`, `math.hypot` |
| `CameraNativeContracts.test_native_boolean_rejects_missing_material_even_with_a_clean_hole` | [L231](../../tests/test_camera_openings.py#L231) | `Mock`, `b.check_camera_empty`, `b.require_optical_material`, `builder`, `patch.object`, `self.assertRaisesRegex`, `types.SimpleNamespace` |

## `tests/test_camera_v51.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `CameraV51.setUpClass` | [L12](../../tests/test_camera_v51.py#L12) | `audit.analyze`, `json.loads` |
| `CameraV51.test_trace_requires_the_audited_drawing_revision` | [L17](../../tests/test_camera_v51.py#L17) | `audit.load_traces`, `self.assertRaisesRegex` |
| `CameraV51.test_depth_sections_clear_only_a_smaller_part_of_the_plateau` | [L21](../../tests/test_camera_v51.py#L21) | `self.assertAlmostEqual`, `self.assertGreaterEqual`, `self.assertLess` |
| `CameraV51.test_round_flash_cone_contained_at_every_height` | [L34](../../tests/test_camera_v51.py#L34) | `audit.flash_radii`, `np.full_like`, `np.linspace`, `np.maximum.reduce`, `np.testing.assert_allclose`, `self.assertAlmostEqual`, `self.assertEqual` |
| `CameraV51.test_straight_bores_have_no_margin_for_a_frame` | [L47](../../tests/test_camera_v51.py#L47) | `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreaterEqual`, `self.assertLess`, `self.assertTrue` |
| `CameraV51.test_parallel_tapered_edges_get_length_normal_to_the_walls` | [L59](../../tests/test_camera_v51.py#L59) | `audit.web_between`, `np.array`, `np.sqrt`, `self.assertAlmostEqual` |
| `CameraV51.test_full_depth_check_rejects_an_xy_pass` | [L67](../../tests/test_camera_v51.py#L67) | `self.assertAlmostEqual`, `self.assertGreater`, `self.assertLess`, `self.subTest` |
| `CameraV51.test_near_pass_is_sensitive_to_plateau_surface_error` | [L76](../../tests/test_camera_v51.py#L76) | `self.assertAlmostEqual`, `self.assertLess` |
| `CameraV51.test_frame_lip_axial_headroom_flange_relief_and_retained_material` | [L85](../../tests/test_camera_v51.py#L85) | `self.assertAlmostEqual`, `self.assertGreater`, `self.assertLess` |
| `CameraV51.test_v51_report_does_not_claim_native_or_qualified_geometry` | [L105](../../tests/test_camera_v51.py#L105) | `self.assertEqual`, `self.assertFalse` |

## `tests/test_cutout_scope.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `digest` | [L19](../../tests/test_cutout_scope.py#L19) | `hashlib.sha256`, `hashlib.sha256(value.encode()).hexdigest`, `value.encode` |
| `CutoutScope.test_parameter_architecture_verification_sweep_and_exports_are_unchanged` | [L24](../../tests/test_cutout_scope.py#L24) | `ast.get_source_segment`, `ast.parse`, `digest`, `self.assertEqual`, `self.assertTrue`, `self.subTest` |
| `CutoutScope.test_all_original_parameter_definitions_are_unchanged` | [L41](../../tests/test_cutout_scope.py#L41) | `name.startswith`, `self.assertEqual`, `self.subTest` |
| `CutoutScope.test_housing_and_reference_build_steps_are_unchanged` | [L56](../../tests/test_cutout_scope.py#L56) | `ast.dump`, `ast.parse`, `ast.walk`, `digest`, `self.assertEqual`, `self.subTest` |
| `CutoutScope.test_all_31_original_offline_tests_are_retained` | [L75](../../tests/test_cutout_scope.py#L75) | `ast.parse`, `ast.walk`, `n.name.startswith`, `self.assertEqual`, `self.assertTrue` |
| `CutoutScope.test_v4_source_preserves_unrelated_operations_parameters_and_checks` | [L82](../../tests/test_cutout_scope.py#L82) | `WithoutMicrophoneProbe`, `WithoutMicrophoneProbe().visit`, `ast.dump`, `ast.get_source_segment`, `ast.literal_eval`, `ast.parse`, `digest`, `n.startswith`, `self.assertEqual`, `self.assertFalse`, `self.subTest` |
| `CutoutScope.test_v4_source_preserves_unrelated_operations_parameters_and_checks.WithoutMicrophoneProbe.visit_List` | [L102](../../tests/test_cutout_scope.py#L102) | `self.generic_visit` |

## `tests/test_magsafe.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `circle_loop` | [L22](../../tests/test_magsafe.py#L22) | `Collection`, `types.SimpleNamespace` |
| `ring_profiles` | [L26](../../tests/test_magsafe.py#L26) | `Collection`, `circle_loop`, `types.SimpleNamespace` |
| `MagSafeDimensions.test_exact_dimensions_edge_gap_depth_and_provisional_center` | [L35](../../tests/test_magsafe.py#L35) | `b.mag_safe_layout`, `builder`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertIn` |
| `MagSafeDimensions.test_ring_uses_two_circles_and_selects_annulus_instead_of_center_disk` | [L51](../../tests/test_magsafe.py#L51) | `b.mag_safe_ring_profile`, `b.mag_safe_sketches`, `b.verify_coordinates`, `builder`, `ring_profiles`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertIs`, `self.assertIsNot` |
| `MagSafeDimensions.test_inside_plane_keeps_capsule_below_ring_in_a_reversed_sketch` | [L64](../../tests/test_magsafe.py#L64) | `P3`, `Plane`, `b.mag_safe_sketches`, `b.mm`, `builder`, `patch.object`, `self.assertAlmostEqual`, `self.assertEqual` |
| `MagSafeDimensions.test_invalid_annular_profile_is_never_replaced_with_all_profiles` | [L75](../../tests/test_magsafe.py#L75) | `Collection`, `b.mag_safe_ring_profile`, `b.mag_safe_sketches`, `builder`, `ring_profiles`, `self.assertRaises`, `self.subTest` |
| `MagSafeDimensions.test_12_original_trials_recompute_magsafe_and_restore_expressions` | [L83](../../tests/test_magsafe.py#L83) | `b.mag_safe_layout`, `b.mag_safe_sketches`, `b.mm`, `b.verify_coordinates`, `builder`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `u.reset` |
| `MagSafeDimensions.test_thin_panel_collisions_wrong_radius_and_center_gap_are_rejected` | [L98](../../tests/test_magsafe.py#L98) | `b.mag_safe_layout`, `builder`, `self.assertRaises`, `self.subTest`, `u.reset` |
| `MagSafeNativeContracts.test_real_panel_plane_contract_requires_positive_inner_normal_and_full_thickness` | [L110](../../tests/test_magsafe.py#L110) | `P3`, `b.mag_safe_panel_planes`, `builder`, `patch.object`, `self.assertEqual`, `self.assertRaisesRegex`, `self.subTest`, `types.SimpleNamespace` |
| `MagSafeNativeContracts.test_temporary_masks_use_cm_radii_and_true_capsule_length` | [L125](../../tests/test_magsafe.py#L125) | `b.mag_safe_temporary`, `builder`, `cylinders.clear`, `patch.object`, `self.assertAlmostEqual`, `self.assertEqual`, `types.SimpleNamespace` |
| `MagSafeNativeContracts.test_temporary_masks_use_cm_radii_and_true_capsule_length.cylinder` | [L127](../../tests/test_magsafe.py#L127) | — |
| `MagSafeNativeContracts.test_selected_blind_cut_points_toward_exterior_for_both_sketch_orientations` | [L144](../../tests/test_magsafe.py#L144) | `Collection`, `P3`, `b.mag_safe_cut`, `b.mag_safe_sketches`, `builder`, `patch.object`, `register`, `ring_profiles`, `self.assertEqual`, `types.SimpleNamespace` |
| `MagSafeNativeContracts.test_selected_blind_cut_points_toward_exterior_for_both_sketch_orientations.create` | [L151](../../tests/test_magsafe.py#L151) | `self.assertEqual` |
| `MagSafeNativeContracts.test_selected_blind_cut_points_toward_exterior_for_both_sketch_orientations.Objects.add` | [L155](../../tests/test_magsafe.py#L155) | — |
| `MagSafeNativeContracts.test_floor_measurements_use_real_plane_normal_and_reject_wrong_depth` | [L165](../../tests/test_magsafe.py#L165) | `b.body.faces.pop`, `b.mag_safe_floor_faces`, `b.mag_safe_layout`, `builder`, `face`, `patch.object`, `self.assertAlmostEqual`, `self.assertRaisesRegex`, `self.subTest`, `types.SimpleNamespace` |
| `MagSafeNativeContracts.test_floor_measurements_use_real_plane_normal_and_reject_wrong_depth.face` | [L168](../../tests/test_magsafe.py#L168) | `P3`, `types.SimpleNamespace` |
| `MagSafeNativeContracts.verify_contract` | [L181](../../tests/test_magsafe.py#L181) | `Collection`, `SCRIPT.Builder.verify_magsafe`, `b.mag_safe_layout`, `builder`, `patch.object`, `shape`, `types.SimpleNamespace` |
| `MagSafeNativeContracts.verify_contract.shape` | [L187](../../tests/test_magsafe.py#L187) | `types.SimpleNamespace` |
| `MagSafeNativeContracts.verify_contract.boolean` | [L191](../../tests/test_magsafe.py#L191) | `math.isclose` |
| `MagSafeNativeContracts.test_native_checks_cover_empty_pockets_residual_panel_and_central_disk` | [L207](../../tests/test_magsafe.py#L207) | `self.assertAlmostEqual`, `self.assertEqual`, `self.verify_contract` |
| `MagSafeNativeContracts.test_absent_pocket_erased_center_or_back_boolean_failure_and_islands_fail` | [L215](../../tests/test_magsafe.py#L215) | `self.assertRaises`, `self.subTest`, `self.verify_contract` |
| `MagSafeNativeContracts.creation_contract` | [L219](../../tests/test_magsafe.py#L219) | `Collection`, `SCRIPT.Builder.add_magsafe`, `body`, `builder`, `patch.object`, `types.SimpleNamespace` |
| `MagSafeNativeContracts.creation_contract.body` | [L221](../../tests/test_magsafe.py#L221) | `types.SimpleNamespace` |
| `MagSafeNativeContracts.creation_contract.profiles` | [L228](../../tests/test_magsafe.py#L228) | `Collection`, `ring_profiles`, `sketches` |
| `MagSafeNativeContracts.creation_contract.cut` | [L233](../../tests/test_magsafe.py#L233) | `Collection`, `self.assertEqual` |
| `MagSafeNativeContracts.creation_contract.copy` | [L240](../../tests/test_magsafe.py#L240) | `body` |
| `MagSafeNativeContracts.creation_contract.boolean` | [L242](../../tests/test_magsafe.py#L242) | `self.assertEqual`, `self.fail` |
| `MagSafeNativeContracts.test_creation_compares_bodies_before_after_and_both_exact_pocket_masks` | [L260](../../tests/test_magsafe.py#L260) | `self.assertEqual`, `self.assertLess`, `self.creation_contract` |
| `MagSafeNativeContracts.test_absent_incomplete_extra_removal_or_added_material_cannot_claim_success` | [L266](../../tests/test_magsafe.py#L266) | `self.assertRaises`, `self.creation_contract`, `self.subTest` |
| `MagSafeScope.test_v4_magsafe_operations_and_export_are_exact` | [L272](../../tests/test_magsafe.py#L272) | `Path`, `ast.get_source_segment`, `ast.parse`, `calls.index`, `h`, `hashlib.sha256`, `hashlib.sha256(s.encode()).hexdigest`, `json.loads`, `s.encode`, `self.assertEqual`, `self.assertLess`, `self.subTest` |

## `tests/test_open_cutouts.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `Blocks.__init__` | [L17](../../tests/test_open_cutouts.py#L17) | — |
| `Blocks.intersection_volume` | [L20](../../tests/test_open_cutouts.py#L20) | `math.prod` |
| `BoxManager.__init__` | [L27](../../tests/test_open_cutouts.py#L27) | — |
| `BoxManager.createBox` | [L31](../../tests/test_open_cutouts.py#L31) | `types.SimpleNamespace` |
| `BoxManager.booleanOperation` | [L35](../../tests/test_open_cutouts.py#L35) | `tool.intersection_volume` |
| `oriented_box` | [L45](../../tests/test_open_cutouts.py#L45) | — |
| `OpenCutouts.setUp` | [L55](../../tests/test_open_cutouts.py#L55) | `BoxManager`, `p.start`, `patch.object`, `self.addCleanup`, `types.SimpleNamespace` |
| `OpenCutouts.captured_checks` | [L67](../../tests/test_open_cutouts.py#L67) | `b.verify_open_cutouts`, `patch.object`, `self.assertEqual` |
| `OpenCutouts.captured_checks.capture` | [L69](../../tests/test_open_cutouts.py#L69) | — |
| `OpenCutouts.test_thin_wall_checks_use_the_unchanged_cavity_and_all_four_exterior_sections` | [L77](../../tests/test_open_cutouts.py#L77) | `SCRIPT.Builder.verify_housing_wall_sections`, `builder`, `patch.object`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertIs`, `types.SimpleNamespace` |
| `OpenCutouts.test_factory_ordinates_and_nominal_ligaments_are_preserved` | [L93](../../tests/test_open_cutouts.py#L93) | `b.check_cutout_layout`, `b.mm`, `builder`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertNotIn`, `self.subTest` |
| `OpenCutouts.test_rounding_never_obstructs_original_button_or_usb_keepouts` | [L117](../../tests/test_open_cutouts.py#L117) | `b.build`, `b.check_cutout_layout`, `b.verify_coordinates`, `builder`, `self.assertAlmostEqual`, `self.assertGreaterEqual`, `self.assertLessEqual`, `u.reset` |
| `OpenCutouts.test_actual_build_uses_open_cuts_through_wall_and_rim` | [L138](../../tests/test_open_cutouts.py#L138) | `b.build`, `b.mm`, `b.verify_coordinates`, `builder`, `n.endswith`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertFalse`, `self.assertIs`, `self.assertTrue`, `u.reset` |
| `OpenCutouts.test_actual_build_uses_open_cuts_through_wall_and_rim.plane` | [L143](../../tests/test_open_cutouts.py#L143) | — |
| `OpenCutouts.test_shoulders_have_continuous_slope_and_curvature_and_no_vertical_segments` | [L175](../../tests/test_open_cutouts.py#L175) | `b.build`, `b.check_cutout_layout`, `builder`, `derivatives`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertIs`, `self.assertTrue` |
| `OpenCutouts.test_shoulders_have_continuous_slope_and_curvature_and_no_vertical_segments.derivatives` | [L178](../../tests/test_open_cutouts.py#L178) | — |
| `OpenCutouts.test_transverse_curves_keep_a_full_nominal_millimetre_normal_to_the_bend` | [L202](../../tests/test_open_cutouts.py#L202) | `b.build`, `b.check_cutout_layout`, `b.opening_bend_curve`, `b.opening_section_sketch`, `builder`, `math.hypot`, `self.assertAlmostEqual`, `self.assertLess` |
| `OpenCutouts.test_exterior_blends_are_solid_local_cuts_with_station_end_conditions` | [L220](../../tests/test_open_cutouts.py#L220) | `Collection`, `SCRIPT.Builder.add_opening_blend`, `Stations`, `builder`, `patch.object`, `register`, `self.assertEqual`, `self.assertIs`, `self.assertTrue`, `types.SimpleNamespace` |
| `OpenCutouts.test_exterior_blends_are_solid_local_cuts_with_station_end_conditions.Stations.add` | [L226](../../tests/test_open_cutouts.py#L226) | `types.SimpleNamespace` |
| `OpenCutouts.test_closed_roof_is_rejected_even_when_button_center_is_empty` | [L242](../../tests/test_open_cutouts.py#L242) | `Blocks`, `b.body.intersection_volume`, `b.check_solid_box`, `builder`, `self.assertEqual`, `self.assertRaisesRegex`, `self.captured_checks` |
| `OpenCutouts.test_remaining_inner_retaining_lip_is_rejected` | [L252](../../tests/test_open_cutouts.py#L252) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertRaisesRegex`, `self.captured_checks` |
| `OpenCutouts.test_raised_edge_cannot_enter_the_phone_envelope` | [L261](../../tests/test_open_cutouts.py#L261) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertRaisesRegex`, `self.captured_checks` |
| `OpenCutouts.test_empty_open_channel_and_intact_back_box_use_correct_units` | [L269](../../tests/test_open_cutouts.py#L269) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertGreater`, `self.assertIsNot`, `self.captured_checks` |
| `OpenCutouts.test_erased_usb_back_or_local_bridge_fails` | [L282](../../tests/test_open_cutouts.py#L282) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertRaisesRegex`, `self.captured_checks`, `self.subTest` |
| `OpenCutouts.test_boolean_failure_is_not_accepted_as_an_empty_cut` | [L291](../../tests/test_open_cutouts.py#L291) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertRaisesRegex` |
| `OpenCutouts.test_layout_rejects_collision_thin_floor_and_excessive_radius` | [L298](../../tests/test_open_cutouts.py#L298) | `b.check_cutout_layout`, `builder`, `self.assertRaisesRegex`, `self.subTest`, `u.reset` |
| `OpenCutouts.test_isolated_body_or_lump_is_rejected` | [L317](../../tests/test_open_cutouts.py#L317) | `b.verify`, `fixture`, `self.assertRaisesRegex`, `types.SimpleNamespace` |
| `OpenCutouts.test_sweep_restores_parameters_after_new_opening_validation_failure` | [L327](../../tests/test_open_cutouts.py#L327) | `b.check_restored`, `b.sweep`, `b.verify`, `fixture`, `self.assertEqual`, `self.assertRaisesRegex`, `self.assertTrue` |
| `OpenCutouts.test_sweep_restores_parameters_after_new_opening_validation_failure.fail_radius_trial` | [L331](../../tests/test_open_cutouts.py#L331) | `b.mm`, `math.isclose`, `original` |
| `OpenCutouts.test_former_internal_posts_are_rejected` | [L342](../../tests/test_open_cutouts.py#L342) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertRaisesRegex`, `self.captured_checks`, `self.subTest` |
| `OpenCutouts.test_all_retained_end_sections_and_lower_ligaments_require_material` | [L358](../../tests/test_open_cutouts.py#L358) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertEqual`, `self.assertRaisesRegex`, `self.assertTrue`, `self.captured_checks`, `self.subTest` |
| `OpenCutouts.test_merged_boundaries_follow_original_coordinates_and_clearances` | [L370](../../tests/test_open_cutouts.py#L370) | `b.check_cutout_layout`, `b.mm`, `builder`, `self.assertAlmostEqual`, `u.reset` |
| `OpenCutouts.test_recess_boundary_windows_detect_material_or_excessive_cut` | [L394](../../tests/test_open_cutouts.py#L394) | `Blocks`, `b.check_solid_box`, `builder`, `self.assertAlmostEqual`, `self.assertFalse`, `self.assertRaisesRegex`, `self.assertTrue`, `self.captured_checks`, `self.subTest` |

## `tests/test_parameter_sweep.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `CachedUnits.__init__` | [L22](../../tests/test_parameter_sweep.py#L22) | `super().__init__` |
| `CachedUnits.evaluateExpression` | [L26](../../tests/test_parameter_sweep.py#L26) | `super().evaluateExpression` |
| `StaleDerivedParameter.value` | [L35](../../tests/test_parameter_sweep.py#L35) | — |
| `StaleParameters.itemByName` | [L44](../../tests/test_parameter_sweep.py#L44) | `StaleDerivedParameter` |
| `StaleParameters.__iter__` | [L45](../../tests/test_parameter_sweep.py#L45) | `StaleDerivedParameter` |
| `Envelope.__init__` | [L52](../../tests/test_parameter_sweep.py#L52) | — |
| `Envelope.preciseBoundingBox` | [L54](../../tests/test_parameter_sweep.py#L54) | `P3`, `math.isclose`, `types.SimpleNamespace` |
| `Envelope.pointContainment` | [L64](../../tests/test_parameter_sweep.py#L64) | — |
| `fixture` | [L67](../../tests/test_parameter_sweep.py#L67) | `Collection`, `Envelope`, `SCRIPT.Builder`, `Timeline`, `types.SimpleNamespace` |
| `SweepRegression.test_stale_alias_does_not_freeze_trial_expectations` | [L85](../../tests/test_parameter_sweep.py#L85) | `b.d.unitsManager.evaluateExpression`, `b.d.userParameters.itemByName`, `b.verify`, `fixture`, `re.findall`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertTrue` |
| `SweepRegression.test_double_clearance_is_still_rejected` | [L100](../../tests/test_parameter_sweep.py#L100) | `b.verify`, `fixture`, `self.assertRaisesRegex` |
| `SweepRegression.test_all_steps_use_current_values_and_restore_original_formulas` | [L106](../../tests/test_parameter_sweep.py#L106) | `Path`, `SCRIPT.DiagnosticLog`, `b.check_restored`, `b.d.userParameters.itemByName`, `b.sweep`, `b.verify`, `fixture`, `json.loads`, `log.path.read_text().splitlines`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertTrue`, `tempfile.TemporaryDirectory` |
| `SweepRegression.test_trial_exception_restores_model_and_preserves_original_error` | [L128](../../tests/test_parameter_sweep.py#L128) | `b.check_restored`, `b.sweep`, `b.verify`, `fixture`, `self.assertEqual`, `self.assertRaisesRegex`, `self.assertTrue` |
| `SweepRegression.test_restored_geometry_is_revalidated` | [L137](../../tests/test_parameter_sweep.py#L137) | `b.sweep`, `b.verify`, `fixture`, `self.assertFalse`, `self.assertIn`, `self.assertRaisesRegex` |
| `SweepRegression.test_restored_geometry_is_revalidated.on_set` | [L140](../../tests/test_parameter_sweep.py#L140) | — |
| `SweepRegression.test_trial_and_restoration_errors_are_both_retained` | [L148](../../tests/test_parameter_sweep.py#L148) | `b.sweep`, `b.verify`, `fixture`, `self.assertFalse`, `self.assertIn`, `self.assertRaisesRegex` |
| `SweepRegression.test_trial_and_restoration_errors_are_both_retained.on_set` | [L151](../../tests/test_parameter_sweep.py#L151) | — |
| `SweepRegression.test_assignment_failure_still_restores_and_reports_it` | [L161](../../tests/test_parameter_sweep.py#L161) | `b.check_restored`, `b.sweep`, `b.verify`, `fixture`, `self.assertRaisesRegex`, `self.assertTrue` |
| `SweepRegression.test_assignment_failure_still_restores_and_reports_it.on_set` | [L164](../../tests/test_parameter_sweep.py#L164) | — |
| `SweepRegression.test_report_write_failure_does_not_mask_trial_error` | [L172](../../tests/test_parameter_sweep.py#L172) | `b.sweep`, `b.verify`, `fixture`, `self.assertIn`, `self.assertRaisesRegex`, `self.assertTrue` |
| `SweepRegression.test_report_write_failure_does_not_mask_trial_error.fail_write` | [L175](../../tests/test_parameter_sweep.py#L175) | — |

## `tests/test_recompute_pipeline.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `populated` | [L12](../../tests/test_recompute_pipeline.py#L12) | `Collection`, `Envelope`, `b.build`, `builder` |
| `StalePoint.__init__` | [L26](../../tests/test_recompute_pipeline.py#L26) | `P3` |
| `RecomputeRegression.test_token_result_must_preserve_original_api_type` | [L33](../../tests/test_recompute_pipeline.py#L33) | `TypedEntity`, `b.fresh`, `b.remember`, `builder`, `self.assertIs`, `self.assertRaisesRegex`, `types.SimpleNamespace` |
| `RecomputeRegression.test_token_result_must_preserve_original_api_type.TypedEntity.cast` | [L38](../../tests/test_recompute_pipeline.py#L38) | — |
| `RecomputeRegression.test_valid_but_stale_wrapper_is_reacquired_by_token` | [L48](../../tests/test_recompute_pipeline.py#L48) | `Path`, `SCRIPT.DiagnosticLog`, `StalePoint`, `b.remember`, `b.verify`, `json.loads`, `log.path.read_text().splitlines`, `populated`, `self.assertAlmostEqual`, `self.assertEqual`, `tempfile.TemporaryDirectory`, `u.reset` |
| `RecomputeRegression.test_real_frozen_geometry_fails_at_original_tolerance` | [L67](../../tests/test_recompute_pipeline.py#L67) | `Path`, `SCRIPT.DiagnosticLog`, `b.verify`, `json.loads`, `populated`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertRaisesRegex`, `tempfile.TemporaryDirectory`, `u.reset` |
| `RecomputeRegression.test_recompute_barrier_finishes_before_coordinate_reads` | [L91](../../tests/test_recompute_pipeline.py#L91) | `b.verify`, `calls.count`, `populated`, `self.assertEqual` |
| `RecomputeRegression.test_recompute_barrier_finishes_before_coordinate_reads.compute` | [L95](../../tests/test_recompute_pipeline.py#L95) | `self.assertEqual`, `self.assertTrue` |
| `RecomputeRegression.test_recompute_barrier_finishes_before_coordinate_reads.coordinates` | [L102](../../tests/test_recompute_pipeline.py#L102) | `original`, `self.assertTrue` |
| `RecomputeRegression.test_coordinate_failure_during_sweep_restores_all_dependencies` | [L111](../../tests/test_recompute_pipeline.py#L111) | `b.check_restored`, `b.sweep`, `b.verify`, `populated`, `self.assertEqual`, `self.assertRaisesRegex`, `self.assertTrue` |
| `RecomputeRegression.test_coordinate_failure_during_sweep_restores_all_dependencies.on_set` | [L115](../../tests/test_recompute_pipeline.py#L115) | — |
| `RecomputeRegression.test_missing_token_is_not_replaced_by_cached_geometry` | [L126](../../tests/test_recompute_pipeline.py#L126) | `ENTITIES.pop`, `b.verify`, `populated`, `self.assertRaisesRegex` |
| `RecomputeRegression.test_native_parameter_transaction_rejection_restores_baseline` | [L135](../../tests/test_recompute_pipeline.py#L135) | `b.check_restored`, `b.sweep`, `b.verify`, `populated`, `self.assertEqual`, `self.assertIn`, `self.assertRaisesRegex`, `self.assertTrue` |
| `RecomputeRegression.test_native_parameter_transaction_rejection_restores_baseline.modify` | [L139](../../tests/test_recompute_pipeline.py#L139) | `original` |

## `tests/test_side_camera.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `SideOpening.test_selected_side_interval_is_empty_above_the_low_lip` | [L14](../../tests/test_side_camera.py#L14) | `Blocks`, `b.check_cutout_layout`, `b.check_solid_box`, `b.mm`, `builder`, `self.assertAlmostEqual`, `self.assertFalse`, `self.assertGreater`, `self.assertRaisesRegex`, `self.captured_checks` |
| `SideOpening.test_selected_side_rear_panel_is_required_below_cavity_floor` | [L31](../../tests/test_side_camera.py#L31) | `Blocks`, `b.check_solid_box`, `b.mm`, `builder`, `self.assertGreater`, `self.assertLess`, `self.assertRaisesRegex`, `self.assertTrue`, `self.captured_checks` |
| `SideOpening.test_all_openings_require_a_continuous_raised_lip` | [L44](../../tests/test_side_camera.py#L44) | `Blocks`, `b.check_cutout_layout`, `b.check_solid_box`, `builder`, `self.assertGreater`, `self.assertIn`, `self.assertLess`, `self.assertRaisesRegex`, `self.assertTrue`, `self.captured_checks`, `self.subTest` |

## `tests/test_sketch_constraints.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `register` | [L22](../../tests/test_sketch_constraints.py#L22) | — |
| `resolve` | [L29](../../tests/test_sketch_constraints.py#L29) | — |
| `Timeline.moveToEnd` | [L36](../../tests/test_sketch_constraints.py#L36) | — |
| `P3.__init__` | [L40](../../tests/test_sketch_constraints.py#L40) | — |
| `P3.distanceTo` | [L41](../../tests/test_sketch_constraints.py#L41) | `math.sqrt` |
| `Collection.count` | [L46](../../tests/test_sketch_constraints.py#L46) | — |
| `Collection.item` | [L47](../../tests/test_sketch_constraints.py#L47) | — |
| `Units.__init__` | [L51](../../tests/test_sketch_constraints.py#L51) | `self.reset` |
| `Units.evaluate` | [L52](../../tests/test_sketch_constraints.py#L52) | `re.sub`, `re.sub('(?<=\\d)\\s*mm\\b', '', source).replace` |
| `Units.reset` | [L60](../../tests/test_sketch_constraints.py#L60) | `self.evaluate` |
| `Units.evaluateExpression` | [L65](../../tests/test_sketch_constraints.py#L65) | `self.evaluate` |
| `Units.isValidExpression` | [L68](../../tests/test_sketch_constraints.py#L68) | `self.evaluate` |
| `Parameter.__init__` | [L74](../../tests/test_sketch_constraints.py#L74) | — |
| `Parameter.unit` | [L76](../../tests/test_sketch_constraints.py#L76) | — |
| `Parameter.expression` | [L80](../../tests/test_sketch_constraints.py#L80) | `self.units.on_set`, `self.units.reset` |
| `Parameter.value` | [L85](../../tests/test_sketch_constraints.py#L85) | — |
| `Parameters.__init__` | [L91](../../tests/test_sketch_constraints.py#L91) | — |
| `Parameters.itemByName` | [L92](../../tests/test_sketch_constraints.py#L92) | `Parameter` |
| `Parameters.__iter__` | [L93](../../tests/test_sketch_constraints.py#L93) | `Parameter` |
| `modify_parameters` | [L96](../../tests/test_sketch_constraints.py#L96) | — |
| `SP.__init__` | [L104](../../tests/test_sketch_constraints.py#L104) | — |
| `SP.geometry` | [L108](../../tests/test_sketch_constraints.py#L108) | `P3` |
| `SP.isFixed` | [L112](../../tests/test_sketch_constraints.py#L112) | — |
| `SP.isFullyConstrained` | [L116](../../tests/test_sketch_constraints.py#L116) | — |
| `SP.bind` | [L117](../../tests/test_sketch_constraints.py#L117) | `self.locked.add` |
| `Points.add` | [L124](../../tests/test_sketch_constraints.py#L124) | `SP`, `old.geometry.distanceTo`, `register` |
| `Dim.__init__` | [L134](../../tests/test_sketch_constraints.py#L134) | `register` |
| `Dim.expression` | [L140](../../tests/test_sketch_constraints.py#L140) | `self.on_change` |
| `Dim.value` | [L142](../../tests/test_sketch_constraints.py#L142) | `self.units.evaluateExpression` |
| `Dim.dependencyParameters` | [L144](../../tests/test_sketch_constraints.py#L144) | `Parameter`, `re.findall` |
| `Dimensions.__init__` | [L150](../../tests/test_sketch_constraints.py#L150) | `super().__init__` |
| `Dimensions.addDistanceDimension` | [L151](../../tests/test_sketch_constraints.py#L151) | `Dim`, `p.bind`, `self.units.evaluateExpression` |
| `Dimensions.addRadialDimension` | [L160](../../tests/test_sketch_constraints.py#L160) | `Dim`, `c.center_driven_by_endpoints_and_radius`, `self.units.evaluateExpression` |
| `Constraints.addHorizontal` | [L170](../../tests/test_sketch_constraints.py#L170) | `self.addHorizontalPoints` |
| `Constraints.addVertical` | [L172](../../tests/test_sketch_constraints.py#L172) | `self.addVerticalPoints` |
| `Constraints.addHorizontalPoints` | [L174](../../tests/test_sketch_constraints.py#L174) | `p.bind`, `types.SimpleNamespace` |
| `Constraints.addVerticalPoints` | [L177](../../tests/test_sketch_constraints.py#L177) | `p.bind`, `types.SimpleNamespace` |
| `Constraints.createOffsetInput` | [L180](../../tests/test_sketch_constraints.py#L180) | `types.SimpleNamespace` |
| `Constraints.addOffset2` | [L181](../../tests/test_sketch_constraints.py#L181) | `types.SimpleNamespace` |
| `Arc.__init__` | [L188](../../tests/test_sketch_constraints.py#L188) | `P3`, `SP`, `math.hypot`, `register`, `self.center` |
| `Arc.center` | [L199](../../tests/test_sketch_constraints.py#L199) | `P3`, `math.hypot`, `math.sqrt`, `self.radius` |
| `Arc.center_driven_by_endpoints_and_radius` | [L204](../../tests/test_sketch_constraints.py#L204) | — |
| `Arc.geometry` | [L206](../../tests/test_sketch_constraints.py#L206) | `Evaluator`, `self.radius`, `types.SimpleNamespace` |
| `Arc.geometry.Evaluator.getParameterExtents` | [L209](../../tests/test_sketch_constraints.py#L209) | — |
| `Arc.geometry.Evaluator.getPointsAtParameters` | [L210](../../tests/test_sketch_constraints.py#L210) | `P3`, `arc.center`, `arc.radius`, `math.atan2`, `math.cos`, `math.sin` |
| `Curves.__init__` | [L219](../../tests/test_sketch_constraints.py#L219) | — |
| `Curves.__iter__` | [L220](../../tests/test_sketch_constraints.py#L220) | — |
| `Curves.count` | [L222](../../tests/test_sketch_constraints.py#L222) | — |
| `Curves.addByThreePoints` | [L223](../../tests/test_sketch_constraints.py#L223) | `Arc`, `register` |
| `Curves.addByTwoPoints` | [L225](../../tests/test_sketch_constraints.py#L225) | `register`, `types.SimpleNamespace` |
| `Curves.add` | [L228](../../tests/test_sketch_constraints.py#L228) | `register`, `types.SimpleNamespace` |
| `Curves.addByCenterRadius` | [L233](../../tests/test_sketch_constraints.py#L233) | `Circle`, `register` |
| `Curves.addByCenterRadius.Circle.geometry` | [L240](../../tests/test_sketch_constraints.py#L240) | `self.radius`, `types.SimpleNamespace` |
| `Plane.__init__` | [L245](../../tests/test_sketch_constraints.py#L245) | — |
| `Sketch.__init__` | [L250](../../tests/test_sketch_constraints.py#L250) | `Constraints`, `Curves`, `Dimensions`, `P3`, `Points`, `register`, `self.sketchPoints.add`, `types.SimpleNamespace` |
| `Sketch.compute` | [L261](../../tests/test_sketch_constraints.py#L261) | — |
| `Sketch.isFullyConstrained` | [L263](../../tests/test_sketch_constraints.py#L263) | — |
| `Sketches.__init__` | [L267](../../tests/test_sketch_constraints.py#L267) | `super().__init__` |
| `Sketches.add` | [L268](../../tests/test_sketch_constraints.py#L268) | `Sketch` |
| `load_script` | [L272](../../tests/test_sketch_constraints.py#L272) | `importlib.util.module_from_spec`, `importlib.util.spec_from_file_location`, `spec.loader.exec_module`, `sys.modules.update`, `types.ModuleType`, `types.SimpleNamespace` |
| `builder` | [L302](../../tests/test_sketch_constraints.py#L302) | `Harness`, `P3`, `Parameters`, `Plane`, `Sketches`, `Timeline`, `Units`, `types.SimpleNamespace` |
| `builder.Harness.extrude` | [L312](../../tests/test_sketch_constraints.py#L312) | — |
| `builder.Harness.add_opening_blend` | [L313](../../tests/test_sketch_constraints.py#L313) | — |
| `builder.Harness.fillet_at_z` | [L314](../../tests/test_sketch_constraints.py#L314) | — |
| `builder.Harness.verify_camera_opening` | [L316](../../tests/test_sketch_constraints.py#L316) | — |
| `builder.Harness.revolve_aperture` | [L317](../../tests/test_sketch_constraints.py#L317) | — |
| `builder.Harness.require_one_optical_body` | [L318](../../tests/test_sketch_constraints.py#L318) | — |
| `builder.Harness.finish` | [L319](../../tests/test_sketch_constraints.py#L319) | `Collection`, `super().finish`, `types.SimpleNamespace`, `x` |
| `builder.Harness.finish.x` | [L324](../../tests/test_sketch_constraints.py#L324) | — |
| `builder.Harness.add_magsafe` | [L335](../../tests/test_sketch_constraints.py#L335) | `self.mag_safe_sketches` |
| `builder.Harness.verify_magsafe` | [L336](../../tests/test_sketch_constraints.py#L336) | — |
| `builder.Harness.verify_built_open_cutouts` | [L337](../../tests/test_sketch_constraints.py#L337) | — |
| `builder.Harness.verify_housing_wall_sections` | [L338](../../tests/test_sketch_constraints.py#L338) | — |
| `builder.Harness.axis_plane` | [L339](../../tests/test_sketch_constraints.py#L339) | — |
| `Regression.test_symbolic_keys_and_equal_value_independence` | [L344](../../tests/test_sketch_constraints.py#L344) | `key`, `self.assertEqual`, `self.assertNotEqual`, `self.assertRaises` |
| `Regression.test_zero_ordinates_aliases_and_parameter_change` | [L351](../../tests/test_sketch_constraints.py#L351) | `b.sketch`, `b.verify_coordinates`, `b.xy`, `builder`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertIs`, `self.assertIsNot`, `self.assertTrue`, `u.reset` |
| `Regression.test_every_sketch_route_and_bezier_coordinates_survive_sweeps` | [L367](../../tests/test_sketch_constraints.py#L367) | `b.build`, `b.verify_coordinates`, `builder`, `self.assertAlmostEqual`, `self.assertEqual`, `self.assertFalse`, `self.assertTrue`, `transform`, `u.reset` |
| `Regression.test_failure_log_identifies_exact_constraint_and_point` | [L392](../../tests/test_sketch_constraints.py#L392) | `Path`, `SCRIPT.DiagnosticLog`, `b.coordinate_datum`, `b.sketch`, `b.xy`, `builder`, `json.loads`, `path.read_text().splitlines`, `self.assertEqual`, `self.assertIn`, `self.assertRaisesRegex`, `tempfile.TemporaryDirectory` |
| `Regression.test_failure_log_identifies_exact_constraint_and_point.fail` | [L397](../../tests/test_sketch_constraints.py#L397) | — |
| `Regression.test_reversed_and_swapped_sketch_axes` | [L408](../../tests/test_sketch_constraints.py#L408) | `P3`, `Plane`, `b.sketch`, `b.verify_coordinates`, `b.xy`, `builder`, `self.assertAlmostEqual` |

## `tests/verify_geometry.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `line_distances` | [L17](../../tests/verify_geometry.py#L17) | `((block[:, None] - a - t[:, :, None] * v) ** 2).sum`, `((block[:, None] - a - t[:, :, None] * v) ** 2).sum(axis=2).min`, `((block[:, None] - a) * v).sum`, `(v * v).sum`, `np.array`, `np.clip`, `np.sqrt`, `np.sum` |
| `nn_plateau_section` | [L30](../../tests/verify_geometry.py#L30) | `drawing[3].get_drawings`, `pymupdf.open` |
| `verify` | [L48](../../tests/verify_geometry.py#L48) | `dense.max`, `dense.min`, `drawing_pdf`, `expected`, `hashlib.sha256`, `hashlib.sha256(pdf.read_bytes()).hexdigest`, `json.dumps`, `json.loads`, `line_distances`, `math.isclose`, `math.radians`, `math.tan`, `nn_plateau_section`, `np.all`, `np.allclose`, `np.array`, `np.concatenate`, `np.diff`, `np.dot`, `np.linspace`, `np.max` |

## `tools/analyze_camera_frame_v6.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `Frame.__post_init__` | [L41](../../tools/analyze_camera_frame_v6.py#L41) | `asdict`, `math.isfinite` |
| `sections` | [L54](../../tools/analyze_camera_frame_v6.py#L54) | — |
| `flash_at` | [L58](../../tools/analyze_camera_frame_v6.py#L58) | `v51.flash_radii` |
| `maximum_flash_depth` | [L64](../../tools/analyze_camera_frame_v6.py#L64) | `math.radians`, `math.tan` |
| `camera_optical_bounds` | [L79](../../tools/analyze_camera_frame_v6.py#L79) | `math.radians`, `math.tan` |
| `sample_tpu_meridian` | [L86](../../tools/analyze_camera_frame_v6.py#L86) | `(radius[index] * np.column_stack((u ** 3, 3 * u * u * t, 3 * u * t * t, t ** 3))).sum`, `np.array`, `np.clip`, `np.column_stack`, `np.interp`, `np.linspace`, `np.searchsorted`, `np.unique` |
| `candidate_crest_points` | [L101](../../tools/analyze_camera_frame_v6.py#L101) | `flash_at`, `math.dist`, `math.hypot`, `math.sqrt` |
| `assess` | [L119](../../tools/analyze_camera_frame_v6.py#L119) | `Frame`, `asdict`, `bottom_case`, `camera_optical_bounds`, `candidate_crest_points`, `flash_at`, `inner_opening_at_rim.max`, `inner_opening_at_rim.min`, `math.sqrt`, `maximum_flash_depth`, `np.linspace`, `np.max`, `np.maximum`, `np.min`, `sample_tpu_meridian`, `sections`, `v51.body_radii`, `v51.cap_margin_to_magsafe`, `v51.load_traces`, `v51.sample`, `v51.sidewall_axis_margin` |
| `assess.bottom_case` | [L140](../../tools/analyze_camera_frame_v6.py#L140) | — |
| `main` | [L249](../../tools/analyze_camera_frame_v6.py#L249) | `Frame`, `argparse.ArgumentParser`, `assess`, `json.dumps`, `json.loads`, `parser.add_argument`, `parser.error`, `parser.parse_args`, `replace` |

## `tools/analyze_camera_frame_v61.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `Arc.point` | [L29](../../tools/analyze_camera_frame_v61.py#L29) | `math.cos`, `math.sin` |
| `Arc.tangent` | [L32](../../tools/analyze_camera_frame_v61.py#L32) | `math.cos`, `math.sin` |
| `Arc.mirror_reversed` | [L36](../../tools/analyze_camera_frame_v61.py#L36) | `Arc` |
| `Line.tangent` | [L46](../../tools/analyze_camera_frame_v61.py#L46) | `math.dist` |
| `Line.mirror_reversed` | [L50](../../tools/analyze_camera_frame_v61.py#L50) | `Line` |
| `angle` | [L55](../../tools/analyze_camera_frame_v61.py#L55) | `math.atan2` |
| `unified_outline` | [L59](../../tools/analyze_camera_frame_v61.py#L59) | `Arc`, `Line`, `angle`, `math.hypot`, `math.sqrt`, `s.mirror_reversed` |
| `endpoints` | [L112](../../tools/analyze_camera_frame_v61.py#L112) | `segment.point` |
| `curvature` | [L118](../../tools/analyze_camera_frame_v61.py#L118) | `math.copysign` |
| `g1_diagnostics` | [L122](../../tools/analyze_camera_frame_v61.py#L122) | `current.tangent`, `curvature`, `endpoints`, `following.tangent`, `math.dist` |
| `polygon` | [L134](../../tools/analyze_camera_frame_v61.py#L134) | `math.ceil`, `np.asarray`, `np.linspace`, `s.point` |
| `g2_shoulders` | [L145](../../tools/analyze_camera_frame_v61.py#L145) | `a.point`, `a.tangent`, `b.tangent`, `curvature`, `cut`, `endpoints`, `evaluate`, `k.min`, `math.ceil`, `np.array`, `np.asarray`, `np.diff`, `np.linalg.norm`, `np.linspace`, `poles.tolist` |
| `g2_shoulders.cut` | [L147](../../tools/analyze_camera_frame_v61.py#L147) | `Arc`, `Line`, `math.copysign`, `math.dist`, `s.tangent` |
| `g2_shoulders.evaluate` | [L184](../../tools/analyze_camera_frame_v61.py#L184) | `math.comb`, `np.hstack` |
| `distance_to_axis` | [L199](../../tools/analyze_camera_frame_v61.py#L199) | `((points - lo) * segment).sum`, `(axis * span).sum`, `(segment * segment).sum`, `(span * span).sum`, `np.any`, `np.asarray`, `np.clip`, `np.linalg.norm`, `np.linalg.norm(axis - t[:, None] * span, axis=1).min`, `np.linalg.norm(points - lo - t[:, None] * segment, axis=1).min`, `np.roll` |
| `simple_polygon` | [L215](../../tools/analyze_camera_frame_v61.py#L215) | `cross`, `np.all`, `np.any`, `np.maximum`, `np.minimum`, `np.roll` |
| `simple_polygon.cross` | [L219](../../tools/analyze_camera_frame_v61.py#L219) | — |
| `envelope` | [L231](../../tools/analyze_camera_frame_v61.py#L231) | `points.max`, `points.min` |
| `contains_point` | [L237](../../tools/analyze_camera_frame_v61.py#L237) | `np.count_nonzero`, `np.roll` |
| `rf_left` | [L245](../../tools/analyze_camera_frame_v61.py#L245) | `math.sqrt` |
| `assess` | [L253](../../tools/analyze_camera_frame_v61.py#L253) | `contains_point`, `distance_to_axis`, `envelope`, `g1_diagnostics`, `g2_shoulders`, `math.atan2`, `math.cos`, `math.degrees`, `math.radians`, `math.tan`, `np.array`, `np.hypot`, `np.hypot(ring_pts[:, 0] - v51.RING_X, ring_pts[:, 1] - v51.RING_Y).min`, `np.linspace`, `np.min`, `np.unique`, `plateau.max`, `polygon`, `product`, `rf_left`, `rim[:, 0].max`, `simple_polygon`, `unified_outline`, `v51.body_radii`, `v51.flash_radii`, `v51.load_traces`, `v51.sample`, `v51.sidewall_axis_margin`, `v6.Frame`, `v6.assess`, `v6.camera_optical_bounds`, `v6.flash_at`, `v6.maximum_flash_depth`, `v6.sample_tpu_meridian` |
| `main` | [L398](../../tools/analyze_camera_frame_v61.py#L398) | `assess`, `json.dumps`, `json.loads` |

## `tools/analyze_camera_frame_v62.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `verify_keepout_section` | [L24](../../tools/analyze_camera_frame_v62.py#L24) | `drawing_pdf`, `hashlib.sha256`, `hashlib.sha256(source.read_bytes()).hexdigest`, `page.get_drawings`, `page.search_for`, `pymupdf.open` |
| `rounded_rf_distance` | [L47](../../tools/analyze_camera_frame_v62.py#L47) | `np.array`, `np.linalg.norm`, `np.max`, `np.maximum`, `np.minimum` |
| `flash_x_on_keepout_axis` | [L59](../../tools/analyze_camera_frame_v62.py#L59) | `math.sqrt` |
| `keepout_section` | [L66](../../tools/analyze_camera_frame_v62.py#L66) | `flash_x_on_keepout_axis`, `v6.flash_at` |
| `limit_depth_for_wall` | [L74](../../tools/analyze_camera_frame_v62.py#L74) | `keepout_section` |
| `first_flash_intersection_of_rf_ray` | [L86](../../tools/analyze_camera_frame_v62.py#L86) | `keepout_section` |
| `support_polygon` | [L100](../../tools/analyze_camera_frame_v62.py#L100) | `chain`, `np.array` |
| `support_polygon.cross` | [L102](../../tools/analyze_camera_frame_v62.py#L102) | — |
| `support_polygon.chain` | [L105](../../tools/analyze_camera_frame_v62.py#L105) | `cross`, `result.pop` |
| `smoothstep` | [L115](../../tools/analyze_camera_frame_v62.py#L115) | `np.clip` |
| `height_trial` | [L120](../../tools/analyze_camera_frame_v62.py#L120) | `(strip * strip).sum`, `(toward_flash * strip).sum`, `ceiling.min`, `lengths.sum`, `np.arctan2`, `np.argmax`, `np.array`, `np.clip`, `np.column_stack`, `np.column_stack((s, h, ceiling)).tolist`, `np.count_nonzero`, `np.cumsum`, `np.degrees`, `np.isclose`, `np.linalg.norm`, `np.linspace`, `np.min`, `np.minimum`, `np.minimum.reduce`, `np.roll`, `optic_gap.min`, `outline.tolist`, `rf_gap.min`, `rounded_rf_distance`, `shorter[unsafe(high)].max`, `shorter[unsafe(low)].max`, `smoothstep`, `support_polygon`, `unsafe`, `v51.flash_radii`, `v6.maximum_flash_depth` |
| `height_trial.unsafe` | [L136](../../tools/analyze_camera_frame_v62.py#L136) | — |
| `assess` | [L185](../../tools/analyze_camera_frame_v62.py#L185) | `first_flash_intersection_of_rf_ray`, `flash_x_on_keepout_axis`, `height_trial`, `keepout_section`, `limit_depth_for_wall`, `math.hypot`, `math.radians`, `math.tan`, `v6.Frame`, `v6.camera_optical_bounds`, `v6.flash_at`, `v61.g2_shoulders`, `v61.simple_polygon`, `v61.unified_outline`, `verify_keepout_section` |
| `main` | [L275](../../tools/analyze_camera_frame_v62.py#L275) | `assess`, `json.dumps`, `json.loads` |

## `tools/analyze_camera_frame_v63.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `extend_lobe` | [L25](../../tools/analyze_camera_frame_v63.py#L25) | `normals.copy`, `np.clip`, `np.linalg.norm`, `points.copy`, `v62.smoothstep` |
| `right_at_y` | [L42](../../tools/analyze_camera_frame_v63.py#L42) | `np.roll` |
| `sweep_trial` | [L49](../../tools/analyze_camera_frame_v63.py#L49) | `extend_lobe`, `right_at_y`, `v6.flash_at`, `v61.distance_to_axis`, `v61.envelope`, `v61.rf_left`, `v61.simple_polygon`, `v62.keepout_section` |
| `optical_bounds` | [L87](../../tools/analyze_camera_frame_v63.py#L87) | `v6.flash_at` |
| `skin_keepout_witness` | [L107](../../tools/analyze_camera_frame_v63.py#L107) | `math.radians`, `math.tan`, `v61.rf_left`, `v62.first_flash_intersection_of_rf_ray`, `v62.keepout_section`, `v62.limit_depth_for_wall` |
| `assess` | [L144](../../tools/analyze_camera_frame_v63.py#L144) | `optical_bounds`, `skin_keepout_witness`, `sweep_trial`, `v6.Frame`, `v6.maximum_flash_depth`, `v61.g2_shoulders`, `v61.rf_left`, `v61.unified_outline`, `v62.verify_keepout_section` |
| `main` | [L214](../../tools/analyze_camera_frame_v63.py#L214) | `assess`, `json.dumps`, `json.loads` |

## `tools/analyze_camera_frame_v64.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `resample` | [L29](../../tools/analyze_camera_frame_v64.py#L29) | `np.arange`, `np.array`, `np.cumsum`, `np.diff`, `np.interp`, `np.linalg.norm`, `np.vstack` |
| `cubics` | [L38](../../tools/analyze_camera_frame_v64.py#L38) | `np.asarray`, `s.periodic_span` |
| `subdivide` | [L42](../../tools/analyze_camera_frame_v64.py#L42) | `np.stack`, `np.stack((left, right), axis=1).reshape` |
| `box_distance` | [L53](../../tools/analyze_camera_frame_v64.py#L53) | `np.linalg.norm`, `np.maximum`, `points.max`, `points.min` |
| `flash_support_bound` | [L58](../../tools/analyze_camera_frame_v64.py#L58) | `((FLASH - start) * leg).sum`, `(leg * leg).sum`, `inner.mean`, `np.clip`, `np.concatenate`, `np.linalg.norm`, `outer.mean`, `support.sum`, `support.sum(axis=2).min` |
| `candidate` | [L70](../../tools/analyze_camera_frame_v64.py#L70) | `(cross / np.linalg.norm(edge, axis=1)).min`, `(r - phone.flash_radii(h)[2] - v6.FLASH_MARGIN).min`, `(towards_flash * normal).sum`, `cubics`, `flash_support_bound`, `inner[:, :, 2].max`, `np.array`, `np.clip`, `np.column_stack`, `np.isclose`, `np.linalg.norm`, `np.roll`, `phone.flash_radii`, `resample`, `s.low_boundaries`, `subdivide`, `v6.maximum_flash_depth`, `v61.g2_shoulders`, `v61.unified_outline`, `v62.support_polygon`, `v63.extend_lobe` |
| `distance_to_center_segment` | [L101](../../tools/analyze_camera_frame_v64.py#L101) | `((chunks * normal[:, None]).sum(axis=2).min(axis=1) - support).min`, `(chunks * normal[:, None]).sum`, `(chunks * normal[:, None]).sum(axis=2).min`, `chunks.mean`, `np.clip`, `np.column_stack`, `np.full`, `np.linalg.norm`, `np.maximum` |
| `frame_boundary_certificate` | [L112](../../tools/analyze_camera_frame_v64.py#L112) | `cubics`, `np.all`, `np.any`, `np.arange`, `np.arange(len(vertices)).reshape`, `np.asarray`, `np.bincount`, `np.concatenate`, `np.cross`, `np.einsum`, `np.einsum('ij,ij->i', a, np.cross(b, c)).sum`, `np.linalg.norm`, `np.linalg.norm(np.cross(b - a, c - a), axis=1).min`, `np.moveaxis`, `np.roll`, `np.sign`, `np.sort`, `np.stack`, `np.stack((k, diagonal, j), axis=-1).reshape`, `np.stack((k, i, diagonal), axis=-1).reshape`, `np.stack((triangles, np.roll(triangles, -1, axis=1)), axis=-1).reshape`, `np.unique`, `rows.reshape`, `s.frame_rings`, `subdivide` |
| `housing_edges` | [L141](../../tools/analyze_camera_frame_v64.py#L141) | `np.array`, `np.asarray`, `np.linalg.norm`, `np.roll`, `subdivide`, `transform` |
| `planar_certificates` | [L159](../../tools/analyze_camera_frame_v64.py#L159) | `((directions * mid[:, None]).sum(axis=-1) / np.linalg.norm(mid, axis=1)[:, None]).min`, `(corners * directions).sum`, `(directions * mid[:, None]).sum`, `(dy[:, :, None] * nx[:, None, :] - dx[:, :, None] * ny[:, None, :]).min`, `(outer @ directions.T - (corners * directions).sum(axis=1)).min`, `box_distance`, `box_distance(largest, (ring_x, ring_y)).min`, `cubics`, `cubics(base + s.LINER_CUT * normal).reshape`, `directions.mean`, `distance_to_center_segment`, `housing_edges`, `largest[:, :, 1].min`, `np.diff`, `np.linalg.norm`, `np.moveaxis`, `subdivide`, `v6.camera_optical_bounds`, `v61.contains_point`, `v61.simple_polygon` |
| `summarize_grid` | [L212](../../tools/analyze_camera_frame_v64.py#L212) | `base64.b64encode`, `base64.b64encode(zlib.compress(np.packbits(mask).tobytes())).decode`, `col.max`, `col.min`, `indices.max`, `indices.min`, `m.any`, `m.sum`, `math.prod`, `np.nonzero`, `np.packbits`, `np.packbits(mask).tobytes`, `row.max`, `row.min`, `zlib.compress` |
| `inside_grid` | [L230](../../tools/analyze_camera_frame_v64.py#L230) | `((cross[:, None] > x).sum(axis=0) % 2).astype`, `(cross[:, None] > x).sum`, `np.roll`, `np.zeros` |
| `rf_audit` | [L241](../../tools/analyze_camera_frame_v64.py#L241) | `(reduced & ~removed).sum`, `(reduced & ~removed).sum(axis=0).max`, `(removed & ~reduced).sum`, `(removed & ~reduced).sum(axis=0).max`, `active.all`, `active.any`, `cubics`, `inside_grid`, `np.arange`, `np.clip`, `np.column_stack`, `np.diff`, `np.flatnonzero`, `np.full_like`, `np.meshgrid`, `np.roll`, `np.stack`, `np.vstack`, `np.where`, `np.zeros_like`, `p[:, 0].max`, `p[:, 1].max`, `p[:, 1].min`, `s.low_boundaries`, `subdivide`, `summarize_grid`, `v62.keepout_section`, `v62.rounded_rf_distance` |
| `assess` | [L329](../../tools/analyze_camera_frame_v64.py#L329) | `base.tolist`, `body.max`, `candidate`, `cubics`, `cubics(heights[:, None]).min`, `frame_boundary_certificate`, `geometry.update`, `hashlib.sha256`, `hashlib.sha256(json.dumps(profile_geometry, separators=(',', ':')).encode()).hexdigest`, `heights.max`, `heights.min`, `heights.tolist`, `json.dumps`, `json.dumps(profile_geometry, separators=(',', ':')).encode`, `normal.tolist`, `np.linspace`, `np.unique`, `phone.body_radii`, `phone.load_traces`, `phone.sample`, `planar_certificates`, `rf_audit`, `s.certified_dimensions`, `s.low_boundaries`, `selected['hull'].tolist`, `subdivide`, `v61.envelope`, `v62.verify_keepout_section` |
| `main` | [L404](../../tools/analyze_camera_frame_v64.py#L404) | `assess`, `hashlib.sha256`, `hashlib.sha256(report_text.encode()).hexdigest`, `json.dumps`, `json.loads`, `report_text.encode` |

## `tools/analyze_camera_v51.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `linked_trace` | [L31](../../tools/analyze_camera_v51.py#L31) | `np.any`, `np.array`, `np.diff`, `transform` |
| `load_traces` | [L40](../../tools/analyze_camera_v51.py#L40) | `drawing[1].get_drawings`, `drawing[3].get_drawings`, `drawing_pdf`, `hashlib.sha256`, `hashlib.sha256(pdf.read_bytes()).hexdigest`, `linked_trace`, `np.array`, `pymupdf.open` |
| `sample` | [L81](../../tools/analyze_camera_v51.py#L81) | `np.interp` |
| `body_radii` | [L85](../../tools/analyze_camera_v51.py#L85) | `np.clip`, `np.hypot`, `np.hypot(vertices[:, 0] - CAMERA_X, vertices[:, 1] - np.clip(vertices[:, 1], CAMERA_Y1, CAMERA_Y2)).max`, `np.maximum`, `np.maximum.reduce`, `np.minimum.reduce`, `vertices.max`, `vertices.min` |
| `flash_radii` | [L105](../../tools/analyze_camera_v51.py#L105) | `cone`, `np.asarray`, `np.full_like`, `np.maximum.reduce` |
| `flash_radii.cone` | [L107](../../tools/analyze_camera_v51.py#L107) | `math.radians`, `math.tan`, `np.maximum`, `np.minimum` |
| `web_between` | [L114](../../tools/analyze_camera_v51.py#L114) | `closest`, `np.argmin`, `np.column_stack` |
| `web_between.closest` | [L131](../../tools/analyze_camera_v51.py#L131) | `((delta - projected[:, :, None] * vectors) ** 2).sum`, `(delta * vectors).sum`, `(vectors ** 2).sum`, `np.clip`, `np.diff`, `np.sqrt`, `np.unravel_index`, `squared.argmin` |
| `sidewall_axis_margin` | [L147](../../tools/analyze_camera_v51.py#L147) | `((center_top - points[:-1][keep]) * normals).sum`, `((center_top - points[:-1][keep]) * normals).sum(axis=1).min`, `np.array`, `np.asarray`, `np.diff`, `np.linalg.norm`, `np.linspace` |
| `smooth_radius_profile` | [L167](../../tools/analyze_camera_v51.py#L167) | `(weights * controls[index]).sum`, `error.argmax`, `error.max`, `np.array`, `np.clip`, `np.column_stack`, `np.diff`, `np.minimum`, `np.ones`, `np.searchsorted`, `row.tolist` |
| `cap_margin_to_magsafe` | [L200](../../tools/analyze_camera_v51.py#L200) | `math.hypot` |
| `flange_envelope_gap` | [L206](../../tools/analyze_camera_v51.py#L206) | `np.maximum`, `np.min` |
| `screen_frame_options` | [L213](../../tools/analyze_camera_v51.py#L213) | `body_radii`, `flange_envelope_gap`, `flash_radii`, `np.linspace`, `product`, `sample` |
| `trial_metrics` | [L238](../../tools/analyze_camera_v51.py#L238) | `body_radii`, `cap_margin_to_magsafe`, `flange_envelope_gap`, `flash_radii`, `inner_r.max`, `np.linspace`, `np.maximum`, `outer_r.max`, `result.update`, `sample`, `web_between` |
| `analyze` | [L281](../../tools/analyze_camera_v51.py#L281) | `body_radii`, `flash_radii`, `load_traces`, `metrics.update`, `name.startswith`, `np.array`, `np.column_stack`, `np.column_stack((grid, body, tpu_radius, flash_radius)).tolist`, `np.concatenate`, `np.linspace`, `np.min`, `np.unique`, `optical.max`, `product`, `sample`, `screen_frame_options`, `sidewall_axis_margin`, `smooth_radius_profile`, `trial_metrics`, `web_between`, `witness.max` |
| `main` | [L389](../../tools/analyze_camera_v51.py#L389) | `analyze`, `json.dumps`, `json.loads` |

## `tools/analyze_pdf.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `distances_to_polyline` | [L24](../../tools/analyze_pdf.py#L24) | `np.clip`, `np.min`, `np.sqrt`, `np.sum` |
| `recover` | [L33](../../tools/analyze_pdf.py#L33) | `ANCHORS.tolist`, `Path.home`, `curves.tolist`, `distances_to_polyline`, `doc[1].get_drawings`, `drawing_pdf`, `hashlib.sha256`, `hashlib.sha256(pdf.read_bytes()).hexdigest`, `json.dumps`, `np.arange`, `np.argmin`, `np.array`, `np.clip`, `np.concatenate`, `np.cumsum`, `np.diff`, `np.linalg.lstsq`, `np.linalg.norm`, `np.linspace`, `np.sign`, `np.sqrt`, `np.zeros`, `np.zeros_like`, `page.get_text`, `pymupdf.open`, `scale.tolist`, `trace.tolist` |

## `tools/create_preview.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |

## `tools/iphone16_drawing.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `drawing_pdf` | [L10](../../tools/iphone16_drawing.py#L10) | `LOCAL_PDF.is_file`, `Path`, `Path(configured).expanduser`, `Path(recorded_path).expanduser`, `path.is_file` |

## `tools/prepare_spline_fixture.py`

| Символ | Строка | Прямые вызовы в исходнике |
| --- | ---: | --- |
| `digest` | [L15](../../tools/prepare_spline_fixture.py#L15) | `hashlib.sha256`, `hashlib.sha256(path.read_bytes()).hexdigest` |
| `extract` | [L19](../../tools/prepare_spline_fixture.py#L19) | `(run / 'diagnostics.jsonl').read_text().splitlines`, `digest`, `json.loads`, `plan.label_indices`, `plan.polygons` |

