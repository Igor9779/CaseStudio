# Матрица GeometryPlan → Fusion API

Реестр охватывает все 12 декларативных типов. Каждый проверяет вход, зависимости, роль и тип результата. Все вызовы Fusion в таблице относятся к будущему исполнителю. Для каждого типа нативная реализация имеет статус `notImplemented`.

| Операция | Вход, зависимость и выход | Роль | Будущий Fusion API | Возможный отказ и нативная проверка |
| --- | --- | --- | --- | --- |
| `createComponent` | Корневой узел → `component` | TPU или рамка | `Occurrences.addNewComponent`, имя вложенного компонента | Повтор роли, сбой транзакции. Сверить раздельные компоненты |
| `createPlane` | `plane` и компонент → `plane` | TPU или рамка | `ConstructionPlanes.createInput`, `setByOffset` для параллельных параметрических плоскостей, `setByPlane` в direct modeling | Неверный контекст или нормаль. Сверить начало и ориентацию |
| `sketchContour` | `section` с контуром и совпадающая плоскость → `sketch` | TPU или рамка | `Sketches.add`, линии, дуги и сплайны, `Sketch.profiles` | Разрыв и самопересечение. Проверить профиль, площадь и ориентацию |
| `createGuide` | `guide` и компонент → `guide` | TPU | Кривые планарного или 3D-эскиза | Разрыв и несовпадение со станциями. Сверить пересечения с сечениями |
| `loft` | Упорядоченные сечения и связанные эскизы → `bodyFeature/tool` | TPU | `LoftFeatures.createInput`, `loftSections.add`, `centerLineOrRails` | Перекрут, несшитый объём и ошибка соответствия. Проверить solid, габариты и G2 |
| `cut` | Корпус и полостной `tool` с `normalOffset` либо корпус и камерные сечения → `bodyFeature` | TPU | `CombineFeatures` или loft-cut с явным телом | Расчленение, операция по чужому телу. Сверить связность, стенки, плоскости выреза |
| `extrude` | Границы опор и предыдущая деталь → `bodyFeature` | TPU | `ExtrudeFeatures` после появления точных профилей и пределов | Witness bounds недостаточно. Проверить профили, соединение опор и clearance |
| `formFunctionalOpening` | `transitionProfile`, деталь и связанная направляющая → `bodyFeature` | TPU | Режущий loft и Boolean Cut | Дрейф G2, потеря web. Сверить станции, вырезы и конверты доступа |
| `formMagneticPocket` | Контуры, лицевая и донная плоскости, деталь → `bodyFeature` | TPU | Extrude Cut с пределом по дну | Пробой дна и конфликт карманов. Сверить глубины, зазоры и заднюю перемычку |
| `formCameraFrame` | `ruledSurface`, `stationProfile`, эскиз → `bodyFeature` | Рамка | Сшивка стенок по сечениям и rails с замыканием | Скрутка и разрыв на скосе или гребне. Сверить рейки и замкнутый объём |
| `formRetentionGroove` | `ruledSurface`, рамка и вырез TPU → `bodyFeature` | Рамка | Sweep/cut или меридиональное построение с двумя губами | Прерывание паза, потеря web или зазора. Проверить сечения и сопряжение |
| `formFinishOpening` | `section` и вырез TPU → `outline` | Кожа, подкладка и клей | Планарный эскиз локального отверстия | Разрыв контура, ошибка подрезки. Сверить локальное замыкание и допуск |

Preflight сохраняет исходные `planned`/ `unresolved`. Номинал содержит 8 `unresolved`. Топологическая проверка выявляет циклы, пропущенные зависимости, дубли, неверные ссылки и типы. Корни без реализации получают `unsupported`, их зависимости `blocked`, операции вне цели `skipped`.

Будущий исполнитель работает в отдельном документе из актуального плана. Legacy полезен для сопоставления подходов к компонентам, Loft и Cut. Старый Parameter Sweep не является источником планируемого графа. [ConstructionPlane.setByOffset](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_ConstructionPlaneInput_setByOffset.htm) · [ConstructionPlane.setByPlane](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_ConstructionPlaneInput_setByPlane.htm) · [LoftFeature](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_LoftFeature.htm) · [CombineFeatures](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_CombineFeatures_createInput.htm) · [ExtrudeFeatureInput](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_ExtrudeFeatureInput.htm) · [V5.1](../../FusionIPhone16Case/FusionIPhone16Case.py) · [V6.4](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py)
