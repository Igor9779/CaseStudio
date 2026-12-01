# Архитектура Case Studio

Проектная цель — один движок с версионированными данными телефонов, независимыми деталями, проверками и выбором геометрической стратегии. Текущая реализация и ограничения описаны в [аудите](cad-engine-audit.md). Интерфейсы ниже относятся к проекту Phase 1.

## Слои и направление данных

| Слой | Вход и выход | Ответственность |
| --- | --- | --- |
| Web | `ParameterDefinition`, `PhoneProfile` summary, `CaseConfiguration` edits. Потребляет события, `BuildResult` и список артефактов. | React, Vite, Tailwind, Zustand. Показывает формы, объяснения зависимостей и статусы. Единицы отображения можно менять локально. |
| Local API | Получает набор overrides и идентификаторы ревизий, формирует и хранит `ProjectVersion` и `BuildRequest`. | Express, TypeScript, SQLite. Уникальные версии, очередь, валидация формы запроса, доставка разрешённых локальных файлов. |
| CAD Core | Принимает разрешённые входы, формирует `GeometryPlan`, `ValidationPlan` и стабильные роли деталей. | Чистый Python и обычные типы. Геометрические примитивы, нормали, формулы, политика проверок, выбор стратегии. |
| Fusion runner | Принимает план/текущую версию задания в допустимом контексте Fusion. Возвращает нативные свидетельства, состояние документа и артефакты. | Python Add-in, преобразование в объекты Autodesk, строго один исполнитель нативных операций, изоляция документа и диагностика. [Интеграция](fusion-integration.md) |

`GeometryPlan` сохраняет намерение построения, порядок операций, ссылки по ролям и выражения в структурированном виде. Сырые объекты `adsk` принадлежат контексту Fusion. После временного пересчёта разрешение сущностей происходит в адаптере по их устойчивым ролям и подтверждённым связям. `entityToken` полезен внутри одного нативного документа, его строки нельзя использовать как внешний постоянный ID сущности. Слой математики тестируется без Autodesk и независимо от Vite. [Текущий способ получения сущностей](../../FusionIPhone16Case/FusionIPhone16Case.py#L100), [повторное получение после solve](../../FusionIPhone16Case/FusionIPhone16Case.py#L153), [документация Autodesk](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/fusion_Design_findEntityByToken.htm)

## Модульные интерфейсы CAD

Единица подсчёта — проектная ответственность. **8 универсальных модулей** используют профиль и правила шаблона как данные. **3 модуля с модельно-зависимыми стратегиями** получают диспетчеризацию по описанным возможностям телефона. Новая модель добавляет профиль и при необходимости стратегию. Общие артефакты реализаций V5.1 и V6.4 сохраняются при переносе. [Аудит переиспользования](cad-engine-audit.md#границы-переиспользования-и-дублирование)

| Модуль | Класс | Интерфейс и зависимости |
| --- | --- | --- |
| Geometry Core | Универсальный | `resolve(ConfigInputs, Definitions) → ResolvedConfig`, `solveCurves(CurvePlan) → CurvePlan`. Единицы, примитивы, касательные, B-spline, AST выражений, порядок вычислений. Зависит от типов контракта. |
| Phone Profile Loader | Универсальный | `loadProfile(ProfileRef) → PhoneProfile`. Версии, относительные файлы, хеши, полнота данных, преобразования координат и доступность стратегий. Зависит от схемы и Geometry Core. |
| Case Body Builder | Универсальный | `planBody(profile, config, template) → BodyPlan`. Полость, панель, борта, скругления и опоры по явно поддерживаемому типу контура. Стабильные роли `case.body`, `case.rearExterior`, `case.cavityFloor`. Зависит от Geometry Core и профиля. |
| Functional Cutout Builder | Стратегии модели | `planCutouts(features, bodyPlan, template) → CutoutPlan`. Группировка по сторонам, одиночные и объединённые проёмы, зоны запрета. Получает `Button`, `Port`, `Speaker` и универсальные операторы выреза. |
| CameraContourGenerator | Стратегии модели | Выбирает пространственный профиль по `PhoneProfile`, стратегии, стеку и конфигурации. Корпус, рамка и раскрой используют именованные производные одного профиля. В Phase 2B зарегистрирован проверенный профиль V6.4. [Камерная система](camera-contour-generator.md) |
| Camera Frame Builder | Стратегии модели | `planFrame(cameraContourProfile, partOptions) → FramePlan?`. Использует общие кольца, стенку скоса, корень паза и удерживающие выступы. Проверяет согласованную посадку, опоры и разрешённое осевое перемещение. |
| MagSafe Builder | Универсальный | `planMagSafe(magSafeSpec?, bodyPlan, config) → PocketPlan?`. Кольцо, ориентация, глубина, остаток, референсы карманов. Присутствие, положение и геометрия берутся из профиля и выбранной вставки. |
| Leather Template Builder | Универсальный | `planFinish(finishStack, bodyPlan, cameraContourProfile) → FinishTemplatePlan`. Берёт именованные сечения камерного профиля для кожи и подкладки. Применяет технологические припуски и проверяет линии подрезки. |
| Validation Engine | Универсальный | `validatePlan(plan) → ValidationResult[]`, `validateNative(intent, modelRef, port) → ValidationResult[]`. Проверки входа, аналитика, нативные BRep и раздельные физические свидетельства. Политика задаёт применимость, строгость и блокировку. |
| Export Engine | Универсальный | `export(modelRef, targets, validationPolicy, port) → ExportArtifact[]`. Разрешённые пары формат/роль, единицы, независимые ошибки, проверка существования и хеш файла. Зависит от результата проверок и Fusion-порта. |
| Fusion Integration Layer | Универсальный | `FusionPort.startDocument/execute/resolve/measure/export/close`. Точки, эскизы, временные тела, фичи и единицы Autodesk. Принимает операции плана. Зависит от Fusion API, транспортная обвязка отделена от CAD. |

### Очерёдность и инварианты

1. Schema validation, загрузка и проверка ревизий телефона/шаблона, затем DAG исходных и вычисляемых параметров. Неподдерживаемая стратегия и недостающие критические данные обнаруживаются перед созданием документа.
2. Чистые планы оболочки, камеры, паза/отделки, MagSafe и функциональных вырезов. Проверки пересечений используют опубликованные оболочки соседних модулей. Потребитель профиля не должен заранее предполагать капсулу камеры V5.1.
3. Runner материализует операции в порядке сохранённого legacy-плана для каждой поставляемой версии. Для первой миграции сохраняется порядок «корпус и опоры → камера → функциональные вырезы → MagSafe → проверка → рамка при проверке V6.4». Любая перестановка нативных операций требует отдельного паритета. [V5.1 build](../../FusionIPhone16Case/FusionIPhone16Case.py#L1803), [V6.4 verify](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L361)
4. Аналитические preflight и native BRep имеют отдельные результаты. Все обязательные проверки и объявленная политика Sweep должны допускать выпуск конкретного артефакта. Предупреждение Keepout 2 в экспериментальном шаблоне сохраняется в результате независимо от успеха BRep.
5. Экспорт обрабатывается по формату и роли. Частичный выпуск сохраняет доказанные файлы и конкретную ошибку. Итоговый агрегат учитывает обязательные артефакты и статус восстановления исходного экземпляра.

### Версионируемый JSON-контракт

Предлагаемая модель использует JSON Schema Draft 2020-12 как источник общего структурного контракта. DTO генерируются из общих схем или проверяются в CI для TS и Python. Node может использовать Zod на границах приложения, общую схему и тесты паритета — для недопущения расхождений. Python валидирует тем же диалектом. Порядок DAG, физические ограничения и влияние на CAD проверяются отдельно. [JSON Schema Draft 2020-12](https://json-schema.org/draft/2020-12)

| Тип | Обязательная часть и инварианты |
| --- | --- |
| `PhoneProfile` | `identity.id`, `profileRevision`, `coordinateFrame`, `sources[]`, `capabilities`, геометрические разделы и `keepouts[]`. Пропуск данных требует явного статуса или неприменимости. [Профиль телефона](phone-profile-design.md) |
| `CaseTemplate` | `id`, `revision`, поддерживаемые `profileCapabilities`, `strategyIds`, `partRoles`, `parameterSetRef`, `validationPolicyRef`, осмысленные defaults и набор возможных экспортных целей. |
| `CaseConfiguration` | `profileRef`, `templateRef`, `overrides` по `parameterId`, версия каталога, пользовательские единицы отображения. Вычисляемые поля собираются сервером и движком из выражений, не входят в overrides. |
| `ParameterDefinition` | `id`, `type`, `unit`, `category`, `sourceKind`, `default` или `derivation`, `dependsOn`, `availability`, `editor`, `validatorRefs`, `changeImpact`. [Каталог параметров](parameter-catalog.md) |
| `BuildRequest` | `requestId`, `projectVersionId`, `configuration`, хеши и версии входов, `engineVersion` или совместимый диапазон, `requestedChecks`, `exportTargets[]`, идентификатор рабочего каталога. Режим выполнения и политика обязательности входят в хеш запроса. |
| `BuildResult` | `requestId`, `projectVersionId`, `runtime`, `status`, `resolvedParameters`, `components[]`, `checks[]`, `exports[]`, `errors[]`, `warnings[]`, `sweepOutcome`, `restoration`, временные метки и `docRef?`. Состояния включают `success`, `partial`, `failed`, `cancelled`, `interrupted`. |
| `ValidationResult` | `checkId`, `stage` (`input/offline/native/physical`), `status` (`pass/fail/notRun/notApplicable`), `severity`, `policyOutcome`, `measured`, `threshold`, `unit`, `partRoles[]`, `evidenceRefs[]`. Отклонение с `advisory` остаётся `fail`. |
| `ExportArtifact` | `format`, `targetRole` или `assembly`, `status`, `relativePath?`, `byteSize?`, `sha256?`, `unit`, `error?`. `relativePath` проверяется внутри корня задания. `unit=mm` для STL является декларацией интерпретации. |
| `ProjectVersion` | Неизменяемая запись `projectVersionId`, `parentId?`, `createdAt`, `configurationHash`, исходные refs с версиями и хешами, конфигурация, связи с последовательными заданиями. Повторный запуск конфигурации создаёт новый `requestId`, идентичная доставка того же запроса идемпотентна. |

#### Правила формата

- Верхний уровень каждого передаваемого документа содержит `type` и `schemaVersion`. Major определяет совместимость. Добавления в minor допускаются только там, где схема разрешает необязательные поля. Миграции проекта явные, исходный хеш остаётся в истории.
- Канонические числа — конечные JSON numbers. Длины и координаты в `mm`, углы в `deg`, площадь в `mm2`, объём в `mm3`. Единица обязательна в определении поля или в описании структуры с однозначным наследованием. Градусы и миллиметры преобразуются только на границе интеграции.
- Вычисляемое значение сохраняется как `{id, value, unit, sourceKind, derivedFrom}`. Для зависимостей используется управляемый AST или перечисление правил вместо передачи строк в `eval`. Legacy-выражение можно хранить для диагностики и паритета.
- Ошибка содержит `code`, `stage`, `message`, `retryable`, `fieldPaths[]`, `evidenceRefs[]`. Предупреждения указывают правило и политику. Компоненты, опорные поверхности и артефакты обозначаются стабильными ролями независимо от отображаемых имён.
- Данные в SQLite, файле запроса и результате связаны хешем. Для кросс-языкового хеша определяется одна канонизация, UTF-8, политика чисел и порядок ключей с совместными контрольными векторами. Хеши существующего отчёта V6.4 являются хешами его конкретных байтов и версионируются как legacy-формат. [Привязка V6.4](../../FusionIPhone16CaseV64/FusionIPhone16CaseV64.py#L125)

#### Пример проверки экспериментального профиля

```json
{
  "type": "ValidationResult",
  "schemaVersion": "1.0.0",
  "checkId": "apple.keepout2.uniformDielectric",
  "stage": "offline",
  "status": "fail",
  "severity": "warning",
  "policyOutcome": "allowedExperimental",
  "partRoles": ["case.body", "camera.frame"],
  "evidenceRefs": ["report:keepout2"]
}
```

Границы миграции и имена каталогов описаны в [дорожной карте](migration-roadmap.md).

## Единый математический план

`CaseConfiguration → GeometryCalculationRequest → GeometryPlan → BuildRequest → Native CAD → BuildResult`. Локальная CLI отдаёт манифест, план и диагностику. Ссылка в BuildRequest закрепляет вход и рассчитанную геометрию. Native CAD и Export получают собственные результаты после выполнения. [GeometryPlan](geometry-plan.md), [Calculation Pipeline](calculation-pipeline.md), [контракт Phase 3](frontend-integration-contract.md).
