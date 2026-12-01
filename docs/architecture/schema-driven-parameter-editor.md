# Параметры редактора черновика

Вкладки Parameters сохраняют архивный браузер и инспектор. Разрешённые поля черновика получают подпись, тип, единицу, исходное и, где определено, каталожное значение. Переключатели связаны с Boolean, списки с Enum, текстовые поля обрабатывают Number и Integer. Поля Number понимают точку и запятую, берут исходное число при возврате к режиму просмотра и сохраняют точность JavaScript Number. Строковый редактор предусмотрен для разрешённого строкового поля. У текущего профиля таких полей нет.

В таблице перечислены все 60 идентификаторов сохраняемых инженерных входов. Из них 8 имеют ограничения и выделены в интерфейсе. Для составных входов число отдельных элементов управления больше. Из 222 сущностей Parameter Inspector 162 недоступны как прямые overrides, включая производные размеры отверстия и паза. Размеры отверстия доступны через составной ручной ввод.

| Раздел | Инженерные входы |
| --- | --- |
| Case Body | `fusion.wallThickness`, `fusion.backThickness`, `fusion.fitClearance`, `fusion.rearAirGap`, `fusion.innerFillet`, `fusion.outerFillet`, `preview.wallHeight`, `preview.fitX`, `preview.fitY` |
| Screen Protection | `fusion.frontGlassGap`, `fusion.lipFillet`, `fusion.lipHeight`, `fusion.retentionInset` |
| Functional Zones | `fusion.bottomCutoutExtraClearance`, `fusion.buttonClearance`, `fusion.buttonCutoutExtraClearance`, `fusion.cutoutOverrun`, `fusion.cutoutRadius`, `fusion.openCutoutBottomLipHeight`, `fusion.openCutoutButtonLipHeight`, `fusion.openCutoutControlLipHeight`, `fusion.openCutoutTransitionLength` |
| Camera System — контур | `camera-system.strategy` (Auto, Asymmetric, Rounded Rectangle), `engineering.manualOpening` (ширина, высота, центр X/Y), `camera-system.cornerRadius`, `camera-system.asymmetricContour` (радиусы камер и вспышки, смещение вспышки X/Y, радиус плеча, длина перехода, станции), `camera-system.cameraClearance`, `camera-system.flashClearance` |
| Camera System — рамка | `camera-system.frameEnabled`, `camera-system.frameWallThickness`, `camera-system.radialFitClearance`, `camera-system.axialFitClearance`, `camera-system.flangeOverlap`, `camera-system.innerFlangeThickness`, `camera-system.innerBevelEnabled`, `camera-system.leatherOpeningAllowance`, `camera-system.liningOpeningAllowance` |
| Camera System — ограниченная поддержка | `camera-system.frameHeight`, `camera-system.variableHeightProfile`, `engineering.grooveDepth`, `engineering.grooveWidth` (Auto/Manual по наличию override), `camera-system.outerFlangeThickness`, `camera-system.bevelAngle`, `camera-system.bevelWidth`, `camera-system.transitionLength` |
| MagSafe | `camera-system.magsafeEnabled`, `fusion.magSafeAlignmentGap`, `fusion.magSafeAlignmentLength`, `fusion.magSafeAlignmentWidth`, `fusion.magSafeInnerDiameter`, `fusion.magSafeInsertThickness`, `fusion.magSafeOuterDiameter`, `fusion.magSafePocketDepth`, `preview.magnetAdhesive` |
| Materials | `camera-system.leatherEnabled`, `camera-system.liningEnabled`, `v64.LEATHER`, `v64.LINING`, `preview.outerAdhesive`, `preview.innerAdhesive` |

Ввод габаритов становится доступен в режиме Manual. Стартовые габариты и центр сняты с архивного математического контура на этапе подготовки метаданных. X направлен вправо, Y вниз в задней проекции профиля. Python строит новый контур по ручному запросу. Архивный контур и результаты его измерений продолжают отображаться отдельно. Для асимметрии интерфейс передаёт только заданные свойства. Размах и расширение лопасти остаются задачей Python при ручном размере.

**Linked impact** использует `geometryPlanParameterImpact` и явные ссылки инженерного индекса на параметры, компоненты, измерения и проверки. Связи относятся к архиву и показывают, где нужен пересчёт. Производные размеры обновляются при поступлении нового результата Python.

[Политика разрешений](frontend-editing-policy.md)
