# Case Studio

Case Studio — локальный конфигуратор для параметрического проектирования чехлов с интеграцией Autodesk Fusion 360. Phase 2B добавляет проверяемую офлайн-библиотеку из профиля iPhone 16, шаблона `universal-leather-case` и его первой конфигурации V6.4 Experimental. V5.1 остаётся исторической реализацией, источником алгоритмов и регрессионным эталоном. [Архитектура камерной системы](docs/architecture/camera-contour-generator.md).

## Что есть в проекте

| Путь                                                 | Содержание                                                                                                                          |
| ---------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------- |
| [`packages/config-schema/`](packages/config-schema/) | Канонические JSON Schema Draft 2020-12, TypeScript-типы, Ajv, каталог из 166 записей и отдельный перечень будущих опций.            |
| [`packages/shared/`](packages/shared/)               | Правила переопределений, зависимости и чистые функции для будущего редактора.                                                       |
| [`cad-engine/`](cad-engine/)                         | Офлайн-валидатор Python для тех же контрактов.                                                                                      |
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

Следующий этап — материализация проверенного профиля через CAD-адаптер и проверка нативного паритета V6.4. Планируемые стратегии и настройки требуют собственных инженерных данных, алгоритмов и проверок. [Дорожная карта CAD Engine](docs/architecture/migration-roadmap.md).

## Локальные файлы

Резервные копии, нативные CAD-экспорты, результаты отдельных запусков Fusion, локальные журналы, PDF Apple и извлечённые из него страницы и фрагменты хранятся локально. В репозитории сохраняются код, числовые исходные данные и профили, тесты, расчёты и документация. Часть архивных ссылок в README_RU.md указывает на локальные материалы прежних запусков.
