# Case Studio

Case Studio — локальный конфигуратор для параметрического проектирования чехлов с интеграцией Autodesk Fusion 360. Phase 2B добавляет проверяемую офлайн-библиотеку из профиля iPhone 16, шаблона `universal-leather-case` и его первой конфигурации V6.4 Experimental. V5.1 остаётся исторической реализацией, источником алгоритмов и регрессионным эталоном. Phase 2C.1 добавляет независимое от Fusion математическое ядро. [Geometry Core](docs/architecture/geometry-core.md), [паритет](docs/architecture/phase-2c1-parity-report.md). [Архитектура камерной системы](docs/architecture/camera-contour-generator.md).

Phase 2C.2 рассчитывает корпус, функциональные вырезы, пазы MagSafe и стек материалов из версионируемых входов. [Параметрический корпус](docs/architecture/parametric-case-body.md), [паритет](docs/architecture/phase-2c2-parity-report.md).

Phase 2C.3A рассчитывает асимметричный и скруглённый прямоугольный камерные проёмы, сопрягаемые контуры на плоскостях корпуса и предварительные геометрические зазоры. Точный эталон V6.4 Experimental сохраняет статус Keepout 2 `fail`. Новые варианты доступны через инженерный API для предварительных расчётов. [Камерные контуры](docs/architecture/parametric-camera-contours.md), [паритет](docs/architecture/phase-2c3a-parity-report.md).

Phase 2C.3B рассчитывает отдельную пространственную рамку, H-образный паз, удерживающие выступы, гребень и внутренний скос. Вырез TPU, отверстия кожи и подкладки используют общий контур и фактический пакет слоёв. Инженерный режим также поддерживает сквозной вырез без рамки. [Камерная рамка](docs/architecture/parametric-camera-frame.md), [паритет V6.4](docs/architecture/phase-2c3b-parity-report.md).

Phase 2C.3C проверяет рассчитанные поверхности, доступные оптические меридианы, толщину, посадку, защиту объективов, Keepout и предварительную геометрию FDM. Результаты сохраняют доказанные нарушения, условные оценки и невыполненные проверки. [Политика валидации](docs/architecture/engineering-validation-policy.md), [паритет и сценарии](docs/architecture/phase-2c3c-parity-report.md).

Phase 2C.3D восстанавливает динамический профиль высоты V6.4 по меридианам вспышки и измеряет оптические зазоры на фактических гранях. Для вариантов с изменённой глубиной паза внутренние оптические поверхности сохраняются. [Оптическая регрессия](docs/architecture/phase-2c3d-optical-regression-report.md).

Phase 2C.4 предоставляет единый GeometryPlan 1.0.0 через программный API Python и JSON CLI. План включает результаты математических модулей, декларативные CAD-операции, измерения, инженерные проверки и причины блокировки. [Контракт GeometryPlan](docs/architecture/geometry-plan.md), [отчёт Phase 2C.4](docs/architecture/phase-2c4-integration-report.md).

## Case Studio Web

Phase 3.1 добавляет локальное рабочее пространство с эталонными данными iPhone 16 и GeometryPlan V6.4 Experimental.

```sh
npm ci
npm run dev
npm run build:web
npm run test:web
```

Совместный запуск открывает интерфейс на `http://127.0.0.1:5174/` и API на `http://127.0.0.1:4317/`. После подготовки Python кнопка Calculate считает текущий черновик и позволяет скачать GeometryPlan. `npm run dev:web` открывает отдельный архивный режим на 5173, а `npm run dev:api` запускает только API. [Локальный запуск](docs/development/local-setup.md#case-studio-web) · [архитектура API](docs/architecture/local-calculation-api.md) · [отчёт Phase 4.1](docs/architecture/phase-4-1-report.md).

Phase 3.2 добавляет Parameter Inspector, Measurement Explorer, Component Explorer, расширенную Validation и общий поиск Cmd+K / Ctrl+K. Переходы используют опубликованные ссылки GeometryPlan. [Инженерное рабочее пространство](docs/architecture/engineering-workspace.md), [отчёт Phase 3.2](docs/architecture/phase-3-2-report.md).

Phase 3.3 добавляет локальный инженерный черновик, редактирование разрешённых параметров, историю и сравнение изменений. Запрос из интерфейса можно экспортировать для офлайн Python CLI. [Черновик конфигурации](docs/architecture/configuration-draft-editor.md), [состав полей](docs/architecture/schema-driven-parameter-editor.md), [отчёт Phase 3.3](docs/architecture/phase-3-3-report.md).

Phase 5.1 добавляет **Prepare Fusion Build** на вкладке Export. Пакет связывает рассчитанный GeometryPlan с BuildRequest. Пользователь подтвердил полный файловый обмен с Autodesk Fusion 360 для задания `build.43f70bae-b77d-4a27-9492-c258838f2b21`. CaseStudioFusionBridge прочитал скачанный пакет, успешно проверил 41 декларативную CAD-операцию и сохранил `preflight.json`. Case Studio приняла отчёт обратно в то же задание. Статусы Native build и Native BRep — `notRun`, Production — `blocked`. [Ручной запуск на macOS](docs/development/fusion-bridge-manual-setup.md) · [Отчёт Phase 5.1](docs/architecture/phase-5-1-report.md#ручная-проверка-в-autodesk-fusion-360).

**Phase 5.2B — Completed.** Пользователь построил четыре варианта `TPU_Case` в Autodesk Fusion, вручную проверил толщины и сечения, подтвердил три отказа preflight и полный файловый обмен для номинального задания `build.9cef6ec9-7c23-4e3f-92f0-6bedeb735a89`. Все 22 автоматических сравнения каждого корпуса уложились в допуск 0,03 мм. **TPU base body BRep — Pass** для всех четырёх отчётов. **Full Case BRep — Not Run. Production readiness — Blocked.** **Phase 5.3 — Ready to Start** после отдельного согласования. [Отчёт Phase 5.2B](docs/architecture/phase-5-2-report.md#phase-52b-ручная-проверка) · [Проверка на macOS](docs/development/native-body-manual-test.md).

## Что есть в проекте

| Путь                                                 | Содержание                                                                                                                          |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| [`apps/web/`](apps/web/) | Локальное рабочее пространство React с редактором, инженерной диагностикой и живым GeometryPlan. |
| [`apps/api/`](apps/api/) | Локальный Express API, очередь расчётов и исполнитель Python CLI. |
| [`packages/config-schema/`](packages/config-schema/) | Канонические JSON Schema Draft 2020-12, TypeScript-типы, Ajv, каталог из 166 записей и отдельный перечень будущих опций.            |
| [`packages/shared/`](packages/shared/)               | Правила переопределений, зависимости и чистые функции для будущего редактора.                                                       |
| [`cad-engine/`](cad-engine/)                         | Офлайн-валидатор, математическое ядро и параметрический расчёт корпуса, зон доступа, MagSafe и камерных контуров.                   |
| [`phone-profiles/`](phone-profiles/)                 | Версионируемый профиль iPhone 16 со ссылками на источники.                                                                          |
| [`case-templates/`](case-templates/)                 | Универсальный шаблон и его политика инженерных проверок.                                                                            |
| [`case-configurations/`](case-configurations/)       | Закреплённый по хешам снимок V6.4 Experimental.                                                                                     |
| [`FusionIPhone16Case/`](FusionIPhone16Case/)         | V5.1. Примерочный TPU-чехол с внутренними пазами MagSafe, профилированным проёмом камеры и отдельным отверстием вспышки.            |
| [`FusionIPhone16CaseV64/`](FusionIPhone16CaseV64/)   | V6.4 Experimental. TPU-чехол и отдельная рамка с единым фигурным проёмом. Экспериментальные отклонения Keepout 2 описаны в расчёте. |
| [`FusionSplineExperiment/`](FusionSplineExperiment/) | Изолированный эксперимент Fusion по ограничениям сплайна и записанный JSON-сценарий.                                                |
| [`analysis/`](analysis/)                             | Расчётные данные, контрольные суммы, инженерные отчёты и история итераций.                                                          |
| [`tools/`](tools/) и [`tests/`](tests/)              | Инструменты расчёта по чертежу Apple, офлайн-тесты и тестовые данные.                                                               |

Генераторы используют JSON-профили и манифесты из своих каталогов. V6.4 также читает данные и код V5.1 и проверяет контрольную сумму [расчёта V6.4](analysis/V6_4_experimental_geometry.json). Git сохраняет окончания строк LF, чтобы хеш отчёта совпадал после извлечения файлов на любой платформе. Для ручного запуска держите эти каталоги рядом с `analysis/` и подключите нужный скрипт в **Fusion → Utilities → Add-Ins → Scripts and Add-Ins**. Python-пакеты из инструкции ниже нужны офлайн-инструментам. Инструкции по построению, инженерные решения и история проекта собраны в [README_RU.md](README_RU.md).

## Установка и проверка контрактов

Выполните команды из корня проекта с Node.js 24, npm 11 и CPython 3.14.

```sh
npm ci
python3.14 -m venv .venv
.venv/bin/python -m pip install -r cad-engine/requirements-contracts.txt
npm run contracts:check
npm run reference:check
npm run typecheck
npm run lint
npm run format:check
npm test
```

TypeScript и Python читают общие синтетические фикстуры Phase 2A и проверяют реальные записи библиотеки Phase 2B. Команда `npm run reference:check` сверяет ревизии, хеши, выбор камеры и статус нарушения Keepout 2. Команда `npm run contracts:generate` обновляет TypeScript-типы, индекс схем и каталог из исходного реестра Phase 1. Подробности описаны в документации. [Локальная установка](docs/development/local-setup.md), [контракты данных](docs/architecture/data-contracts.md), [структура монорепозитория](docs/architecture/monorepo-structure.md), [основа интерфейса](docs/architecture/schema-driven-ui.md).

## Проверки Geometry Core

```sh
npm run test:geometry
npm run geometry:parity
```

Команда `npm test` включает тесты ядра. Отдельно их можно выполнить стандартным Python без сторонних пакетов через `python3 -S -m unittest discover -s tests/geometry_python -v`. Паритет сравнивает независимые результаты с legacy. Границы применения и допуск каждого вида проверки указаны в документации. [Политика допусков](docs/architecture/geometry-tolerance-policy.md), [отчёт](docs/architecture/phase-2c1-parity-report.md).

## Проверки корпуса Phase 2C.2

```sh
npm run body:check
npm run body:parity
npm run test:case-body
```

Проверка `body:check` рассчитывает эталон через доверенные контракты. Тесты корпуса и команда паритета также запускаются с `python -S`. Доступные инженерные вводы и границы указаны в документации. [Корпус](docs/architecture/parametric-case-body.md), [функциональные зоны](docs/architecture/functional-zone-engine.md), [MagSafe](docs/architecture/magsafe-geometry-engine.md), [пакет материалов](docs/architecture/material-stack.md).

## Проверки камерных контуров Phase 2C.3A

```sh
npm run camera:check
npm run camera:parity
npm run test:camera
```

`camera:check` проверяет расчёт по доверенным данным библиотеки, `camera:parity` выводит независимые сравнения с числовыми результатами V6.4. Математические тесты и паритет выполняются с `python -S`. [Стратегии](docs/architecture/camera-geometry-strategies.md), [смещения](docs/architecture/camera-contour-offsets.md).

## Проверки камерной рамки Phase 2C.3B

```sh
npm run frame:check
npm run frame:parity
npm run frame:scenarios
npm run test:frame
```

`frame:check` строит математический план архивной V6.4, `frame:parity` сравнивает независимый пересчёт с исходными кольцами, `frame:scenarios` выводит результаты инженерных проб. Геометрические тесты и сравнения выполняются с `python -S`.

## Инженерная проверка Phase 2C.3C

```sh
npm run engineering:check
npm run engineering:check -- --json
npm run engineering:parity
npm run engineering:scenarios
npm run engineering:regression
npm run test:engineering
```

`engineering:check` и `engineering:scenarios` используют локальный PDF iPhone 16 и зависимости анализа из инструкции ниже. `engineering:parity`, `engineering:regression` и математические тесты выполняются с `python -S`. Флаг `-- --previous-height-law` у `engineering:scenarios` воспроизводит прежний профиль высоты для сравнения. Код завершения аудита показывает, выполнен ли расчёт. Допуск изделия указан в самих результатах.

## GeometryPlan и локальная CLI

```sh
npm run --silent geometry-plan -- --describe
npm run --silent geometry-plan -- docs/architecture/examples/geometry-request.json --output /tmp/case-geometry.json
npm run geometry-plan:check
npm run --silent geometry-plan:scenarios -- --jobs 4
```

Запись плана завершается кодом 0 при корректном вычислении результата, в том числе при заблокированной инженерной готовности. Коды 2 и 3 означают отклонённый ввод и технический сбой соответственно. JSON поступает в stdout или в указанный файл. [Локальный запуск](docs/development/local-setup.md#geometryplan), [контракт Phase 3](docs/architecture/frontend-integration-contract.md).

## Исходные офлайн-тесты

Для 118 тестов исходных генераторов дополнительно установите NumPy и PyMuPDF из [файла зависимостей](analysis/requirements-analysis.txt).

```sh
.venv/bin/python -m pip install -r analysis/requirements-analysis.txt
mkdir -p .local
curl -fsSL https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-16.pdf -o .local/iphone-16.pdf
shasum -a 256 .local/iphone-16.pdf
npm run test:legacy
```

На Windows путь к интерпретатору виртуальной среды — `.venv\Scripts\python.exe`. Для проверок, читающих векторные линии [чертежа Apple](https://developer.apple.com/download/files/accessories/dimensional-drawings/iphone-16.pdf), нужна ревизия с SHA-256 `61e491a19889a8ab002533480ba8b3669fcc6041760854f1bd1671e60099236f`. Сверьте хеш перед запуском. Если PDF уже скачан в другое место, задайте путь через `CASE_STUDIO_IPHONE16_PDF`. При отсутствии обоих вариантов офлайн-инструменты проверяют исторический путь из данных проекта. Другая ревизия PDF отклоняется существующими проверками SHA-256.

Команда `npm run check` запускает контрактные и исходные проверки. Офлайн-тесты выполняют математические проверки и используют тестовые объекты вместо Fusion API. Нативное построение проверяется отдельно. Дополнительный скрипт `tests/verify_geometry.py` воспроизводит архивную проверку V5. Инструменты в `tools/` могут перезаписывать расчётные JSON при явном запуске.

## Планируемая архитектура

| Будущий каталог | Назначение и стек                                                                                       |
| --------------- | ------------------------------------------------------------------------------------------------------- |
| `apps/web/`     | Конфигуратор на React, TypeScript и Vite. Tailwind CSS для интерфейса, Zustand для состояния редактора. |
| `apps/api/`     | Локальный API на Node.js и Express. Ajv для контрактов, SQLite для сохранения проектов и конфигураций.  |
| `fusion-addin/` | Локальная интеграция с Fusion для получения проверенных заданий и публикации событий построения.        |

Phase 2C.4 объединит рассчитанные компоненты и результаты инженерных проверок в Geometry Plan. Нативное построение следует отдельным этапом. [Дорожная карта CAD Engine](docs/architecture/migration-roadmap.md).

## Локальные файлы

Резервные копии, нативные CAD-экспорты, результаты отдельных запусков Fusion, локальные журналы, PDF Apple и извлечённые из него страницы и фрагменты хранятся локально. В репозитории сохраняются код, числовые исходные данные и профили, тесты, расчёты и документация. Часть архивных ссылок в README_RU.md указывает на локальные материалы прежних запусков.
