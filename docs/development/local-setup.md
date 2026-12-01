# Локальная установка и проверки

Для TypeScript используются Node.js 24 и npm 11. Офлайн-тесты проверены с CPython 3.14. Запускайте команды из корня репозитория.

```sh
npm ci
python3.14 -m venv .venv
.venv/bin/python -m pip install -r cad-engine/requirements-contracts.txt
npm run reference:check
npm test
```

На Windows используйте `.venv\Scripts\python.exe`. Корневой запуск Python-тестов читает переменную `PYTHON`, затем ищет `.venv`, затем использует системный интерпретатор.

| Команда                      | Что проверяет                                                                              |
| ---------------------------- | ------------------------------------------------------------------------------------------ |
| `npm run contracts:generate` | Перегенерирует объявления TypeScript, индекс схем и перенесённый каталог.                  |
| `npm run contracts:check`    | Сравнивает воспроизведённые объявления, индекс и каталог с файлами репозитория.            |
| `npm run reference:check`    | Сверяет ревизии, хеши, стратегию, архивные вычислительные проверки и исключение Keepout 2. |
| `npm run typecheck`          | Строгая компиляция пакетов и проверка типов тестов.                                        |
| `npm run lint`               | ESLint для новых пакетов, скриптов и TypeScript-тестов.                                    |
| `npm run format:check`       | Форматирование новых JS, TS и JSON-файлов.                                                 |
| `npm run test:ts`            | Vitest, включая синтетические общие сценарии.                                              |
| `npm run test:python`        | Python-тесты, которые читают те же сценарии.                                               |
| `npm run test:legacy`        | Исходные 118 офлайн-тестов моделирования.                                                  |
| `npm run check`              | Все перечисленные проверки и тесты. Для legacy нужны дополнительные зависимости и чертёж.  |

Для полного набора установите требования вычислительных инструментов. Подготовьте чертёж Apple известной ревизии по инструкции в корневом README. Контрактные тесты и проверка библиотеки запускаются без PDF. Все команды выполняются без запуска Fusion. [Подготовка чертежа](../../README.md#исходные-офлайн-тесты).

```sh
.venv/bin/python -m pip install -r analysis/requirements-analysis.txt
npm run check
```

После изменения схем сначала обновите генерацию, затем проверяйте типы и оба валидатора. Новые общие случаи помещайте в `tests/contracts/fixtures/cases.json`. Сценарии содержат валидные документы, отклоняемые изменения полей и варианты переопределений с ожидаемыми кодами и путями ошибок.

## GeometryPlan

CLI требует Python с `cad-engine/requirements-contracts.txt`. При наличии зависимостей `analysis/requirements-analysis.txt` и локального проверенного PDF доступны проверки исходного чертежа. Самостоятельные математические модули и их тесты сохраняют запуск через `python -S`.

```sh
npm run --silent geometry-plan -- --describe
npm run --silent geometry-plan -- docs/architecture/examples/geometry-request.json --output /tmp/case-geometry.json
npm run --silent geometry-plan -- - < docs/architecture/examples/geometry-request.json
npm run --silent geometry-plan -- docs/architecture/examples/geometry-request-partial.json --diagnostics-only
npm run geometry-plan:check
npm run --silent geometry-plan:scenarios -- --jobs 4
npm run build
node scripts/check-geometry-plan.mjs /tmp/case-geometry.json
```

Прямой запуск из корня использует `PYTHONPATH=cad-engine .venv/bin/python -m geometry_plan` с теми же аргументами. `--output` атомарно записывает результат по явно выбранному пути. Без аргумента результат поступает в stdout. Код 0 означает корректный JSON-результат, в том числе при инженерном отказе. Код 2 сопровождает ошибку запроса, код 3 — техническую ошибку. Сообщение об ошибке записывается в stderr.

[Номинальный запрос](../architecture/examples/geometry-request.json), [пробный запрос с ошибкой геометрии](../architecture/examples/geometry-request-partial.json), [результат диагностики](../architecture/examples/geometry-diagnostic-result.json).

## Case Studio Web

Frontend использует Node.js 24, npm 11 и общий lockfile. Из корня выполните:

```sh
npm ci
npm run dev:web
npm run build:web
npm run test:web
npm run check
```

Vite по умолчанию слушает `127.0.0.1:5173`. Рабочая область открывается через `/` или напрямую через `/workspace/case-body`. Сборка записывается в `apps/web/dist/`. Отдельный Python-процесс при запуске frontend не требуется. Приложение читает архивный GeometryPlan из локальной сборки.

При необходимости пересоздания снимка выполните `npm run fixture:web` в среде с установленными требованиями Python и проверенным чертежом Apple. Для проверки SHA-256 используйте `node scripts/check-geometry-plan.mjs apps/web/src/services/fixtures/iphone16-v64.json` после `npm run build`.

[Архитектура frontend](../architecture/frontend-architecture.md), [интерфейс сервиса](../architecture/frontend-calculation-service.md).
