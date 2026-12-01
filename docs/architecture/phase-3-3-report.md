# Phase 3.3 — Configuration Draft & Schema-driven Editing

Черновик конфигурации доступен в существующем рабочем пространстве Case Studio на вкладках Parameters. Редактор поддерживает **60** инженерных идентификаторов, включая **8** со статусом ограниченной математической поддержки. Из **222** параметров инженерного индекса **162** недоступны для прямого редактирования. У составного ручного открытия и асимметричного контура есть несколько полей на один идентификатор.

## Что доступно пользователю

- **Create draft** создаёт локальный черновик для закреплённых iPhone 16 и universal-leather-case. **Engineering Draft Mode** открывает разрешённые входы на вкладках Parameters.
- Толщины стенки TPU, задней панели, кожи и подкладки доступны в Basic. Для габаритов отверстия в Camera System нужно выбрать Expert и переключить **Opening sizing mode** в Manual. **Groove depth override** находится в том же разделе.
- Поддержаны Number, Integer, Boolean и Enum. Производные величины доступны в read-only браузере и инспекторе. Для действующего профиля разрешённых строковых входов нет.
- **Changes** и **Only modified** показывают введённые значения, исходные значения и связи из эталонного плана. История хранит до 40 завершённых снимков overrides. Доступны сброс поля, раздела и черновика, Undo и Redo.
- Импорт, восстановление и экспорт используют закреплённый `GeometryCalculationRequest` 1.0.0. Публичный каталог остаётся `readOnly`. В запросе присутствуют только доступные инженерные входы. Архивное исключение Keepout 2 отсутствует в черновике и в экспортируемом запросе.

Полный список, включая толщины и зазоры, функциональные вырезы, камеру, рамку, MagSafe и материалы, опубликован отдельно. [Состав редактора](schema-driven-parameter-editor.md) · [политика разрешений](frontend-editing-policy.md) · [формат запроса](configuration-draft-editor.md) · [история](configuration-change-tracking.md)

## Проверка

- **391 тест** прошёл, в том числе 381 существующий и 10 новых. Из них **50** тестов frontend, включая редактор на штатной вкладке и проверку запроса Python, и **118** legacy-тестов.
- Пройдены `reference:check`, `body:check`, `camera:check`, `frame:check`, `engineering:check`, `geometry-plan:check`, `contracts:check`, `typecheck`, ESLint, Prettier, `build:web` и `test:web`. `contracts:check` проверяет воспроизводимость типов и каталога. Тест frontend сверяет метаданные с исходным Python-манифестом и проверяет, что CLI принимает корректный по контракту запрос с заведомо недостаточной толщиной TPU и возвращает `calculation: failed`. В конфигурации Vitest уменьшена параллельность DOM-наборов, чтобы запуск Python и тесты интерфейса укладывались в своих ограничениях времени. Существующая проверка URL дожидается завершения навигации.
- В Chrome проверена production-сборка на 1440, 1280, 1024, 768 и 390 px. Проверены создание, режим редактирования, толщина TPU и кожи, размеры отверстия, глубина паза, отключение рамки, подкладки и MagSafe, ссылки на зависимости, ошибочный ввод, сброс, Undo/Redo и клавиатурные сочетания, импорт, экспорт, восстановление после перезагрузки, маркировка stale и обе темы. Итоговая ширина документа совпала с шириной каждого viewport. Ошибок в консоли и необработанных ошибок страницы не обнаружено.
- Экспорт из Chrome проверен действующим офлайн CLI. Запрос с изменёнными стенкой TPU и толщиной кожи, ручным отверстием, глубиной паза 0,35 мм и отключённой подкладкой дал `calculation: complete`, `geometry: pass`, `engineering: blocked`, `production: blocked`, `archivedBinding: null`. Это проверка одного экспериментального запроса. Отчёт содержит инженерные блокировки.
- Production-сборка весит **1 808,59 КБ**, **351,47 КБ gzip** за HTML, CSS, JavaScript и архивный JSON. Главный JavaScript-файл весит **392,08 КБ**, **122,64 КБ gzip**.

Скриншоты и пример запроса сохранены на диске в `/private/tmp/case-studio-33-screenshots/`.

| Файл | Сценарий |
| --- | --- |
| `01-body-1440.png` | Редактор корпуса |
| `02-camera-1280.png` | Ручные габариты отверстия и глубина паза |
| `03-materials-dark-1024.png` | Материалы в тёмной теме |
| `04-changes-768.png` | Список изменений |
| `05-invalid-390.png` | Ошибка ввода на узком экране |
| `example-calculation-request.json` | Запрос из Chrome, принятый CLI |

## Файлы

| Область | Созданные файлы |
| --- | --- |
| Интерфейс | `apps/web/src/components/engineering/DraftSection.tsx`, `apps/web/src/components/engineering/DraftToolbar.tsx`, `apps/web/src/styles/draft.css` |
| Правила и состояние | `apps/web/src/domain/configuration-draft.ts`, `apps/web/src/domain/draft-fields.ts`, `apps/web/src/stores/engineering-draft.ts` |
| Метаданные | `apps/web/src/services/fixtures/draft-metadata.json`, `scripts/generate-draft-metadata.py` |
| Тесты | `apps/web/src/test/configuration-draft.test.ts`, `apps/web/src/test/draft-workspace.test.tsx` |
| Документация | Этот отчёт, `configuration-draft-editor.md`, `frontend-editing-policy.md`, `schema-driven-parameter-editor.md`, `configuration-change-tracking.md` |

Изменены `ParameterBrowser.tsx`, `elements.tsx`, `AppShell.tsx`, `stores/configuration.ts`, `styles/app.css`, `apps/web/vite.config.ts`, `test/engineering-workspace.test.tsx`, `packages/shared/src/index.ts`, корневой `README.md`, `schema-driven-ui.md` и `migration-roadmap.md`. Исходные данные, архивный GeometryPlan, математические модули и генераторы V5.1/V6.4 сохраняют исходное содержимое.

## Ограничения и следующий этап

Рабочее пространство запускается с fixture-провайдером. Кнопка **Calculate** отключена. Для её подключения требуется локальный адаптер `CalculationService`, который передаёт валидированный запрос в Python, отслеживает состояние выполнения, принимает и валидирует фактический GeometryPlan, сверяет его связь с запросом и обновляет только соответствующий черновик. Частичный план и ошибки должны отображаться по действующим контрактам. Для нативной Fusion CAD, физической, оптической и RF-подтверждённой готовности действуют отдельные проверки.
