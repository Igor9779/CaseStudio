# Build Package 1.0.0

Скачивается один UTF-8 файл `*.build.json`, соответствующий `FusionBuildPackage`. Его логические документы представлены так.

| Логический файл | Поле |
| --- | --- |
| `manifest.json` | `manifest` с версией, ID задания, Job ID расчёта, ревизией, хешами, пином плана и целями |
| `build-request.json` | Исходная JSON-строка `files["build-request.json"]` |
| `geometry-plan.json` | Оригинальный ответ Python в `files["geometry-plan.json"]` |

Манифест хранит длину UTF-8 и SHA-256 каждой строки. Предел 4 МиБ на строку и 8 МиБ на пакет. Разрешены только два ожидаемых имени. Проверяется строгий UTF-8, уникальность JSON-ключей, схема и совместимость. Из пакета ничего не распаковывается и не исполняется. Дополнительные файлы, PDF и локальные абсолютные пути отсутствуют в рабочем пакете.

Схемы исходных `BuildRequest` и `BuildResult` версии 1.0.0 сохранены. Для preflight у запроса `mode: experimental`, `requestedStages: ["schema"]`, пустые `requestedChecks`, `exportTargets` и `experimentalExceptions`. `projectVersionId=draft.<calculationJobId>` обозначает временную версию. Целевые физические роли находятся в манифесте.

Мост проверяет опубликованные ссылки профиля, шаблона, каталога и политики. Из BuildRequest и GeometryPlan восстанавливается исходный `GeometryCalculationRequest`. Проверки охватывают SHA-256 запроса, конфигурации, входа и происхождения, а также всего результата без `identity.resultSha256`. Используется каноническое binary64 проекта. Хеш манифеста связывает оба документа и выбор целей с отчётом.

`FusionBridgeReport` содержит версию моста, GeometryPlanRef, хеш манифеста, preflight, статусы операций и существующий BuildResult. Хеши подтверждают связность и целостность ручного обмена. Подпись автора отчёта относится к будущему протоколу.

[Схема пакета](../../packages/config-schema/src/schemas/v1/fusion-build-package.schema.json) · [Схема отчёта](../../packages/config-schema/src/schemas/v1/fusion-bridge-report.schema.json)
