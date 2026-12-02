# Матрица GeometryPlan → Fusion API

Реестр preflight охватывает все 12 декларативных типов. Каждый проверяет вход, зависимости, роль и тип результата. Native Body Prototype реализует **5 типов** для **18 узлов** подграфа базового корпуса. Прежний формат отчёта preflight хранит исходные статусы и сведения об отсутствии исполнения в этом режиме. Фактические нативные статусы находятся в `FusionNativeBodyReport`.

| Операция | Вход, зависимость и выход | Роль | Fusion API | Возможный отказ и нативная проверка |
| --- | --- | --- | --- | --- |
| `createComponent` | Корневой узел → `component` | TPU или рамка | Реализован для TPU через `Occurrences.addNewComponent` с единичным преобразованием | Повтор роли, сбой транзакции. Сверить новый компонент |
| `createPlane` | `plane` и компонент → `plane` | TPU или рамка | Реализован для базовых станций через `ConstructionPlanes.createInput` и `setByOffset` от XY | Неверный контекст или нормаль. Сверить Z и ориентацию |
| `sketchContour` | `section` с контуром и совпадающая плоскость → `sketch` | TPU или рамка | Реализован для базовых станций через `Sketches.addWithoutEdges`, линии, дуги и фиксированные кубики NURBS | Разрыв и самопересечение. Проверить профиль, площадь и геометрию кривых |
| `createGuide` | `guide` и компонент → `guide` | TPU | Кривые планарного или 3D-эскиза | Разрыв и несовпадение со станциями. Сверить пересечения с сечениями |
| `loft` | Упорядоченные сечения и связанные эскизы → `bodyFeature/tool` | TPU | Реализованы твёрдотельные пролёты `LoftFeatures`, удлинение внешней стенки Extrude и `CombineFeatures` Join | Перекрут, несшитый объём и ошибка соответствия. Проверить solid и размеры. G2 остаётся открытым |
| `cut` | Корпус и полостной `tool` с `normalOffset` либо корпус и камерные сечения → `bodyFeature` | TPU | Реализован только Cut полости через `CombineFeatures` после временного пересечения | Расчленение, операция по чужому телу. Сверить связность, стенки и открытую полость |
| `extrude` | Границы опор и предыдущая деталь → `bodyFeature` | TPU | `ExtrudeFeatures` после появления точных профилей и пределов | Witness bounds недостаточно. Проверить профили, соединение опор и clearance |
| `formFunctionalOpening` | `transitionProfile`, деталь и связанная направляющая → `bodyFeature` | TPU | Режущий loft и Boolean Cut | Дрейф G2, потеря web. Сверить станции, вырезы и конверты доступа |
| `formMagneticPocket` | Контуры, лицевая и донная плоскости, деталь → `bodyFeature` | TPU | Extrude Cut с пределом по дну | Пробой дна и конфликт карманов. Сверить глубины, зазоры и заднюю перемычку |
| `formCameraFrame` | `ruledSurface`, `stationProfile`, эскиз → `bodyFeature` | Рамка | Сшивка стенок по сечениям и rails с замыканием | Скрутка и разрыв на скосе или гребне. Сверить рейки и замкнутый объём |
| `formRetentionGroove` | `ruledSurface`, рамка и вырез TPU → `bodyFeature` | Рамка | Sweep/cut или меридиональное построение с двумя губами | Прерывание паза, потеря web или зазора. Проверить сечения и сопряжение |
| `formFinishOpening` | `section` и вырез TPU → `outline` | Кожа, подкладка и клей | Планарный эскиз локального отверстия | Разрыв контура, ошибка подрезки. Сверить локальное замыкание и допуск |

Preflight сохраняет исходные `planned`/ `unresolved`. Номинал содержит 8 `unresolved`. Топологическая проверка выявляет циклы, пропущенные зависимости, дубли, неверные ссылки и типы. Корни без реализации получают `unsupported`, их зависимости `blocked`, операции вне цели `skipped`.

Операции за пределами подграфа получают `skipped` в нативном режиме. Вызов Extrude для наружного торца входит в реализацию `op.case.exterior`. Декларация `op.case.supports` ожидает точных контуров опор. Каждый пакет строится из актуального плана в отдельном документе. [Описание подграфа](native-tpu-body.md) · [ConstructionPlane.setByOffset](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_ConstructionPlaneInput_setByOffset.htm) · [LoftFeature](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_LoftFeature.htm) · [CombineFeatures](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_CombineFeatures_createInput.htm)
