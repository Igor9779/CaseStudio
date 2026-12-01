# Интерфейс расчётного сервиса

`CalculationService.loadReferenceLibrary()` возвращает проверенные `PhoneProfile`, универсальный `CaseTemplate`, оба `ParameterCatalog`, `CaseConfiguration` и готовый `GeometryCalculationRequest`. `requestGeometryPlan(request)` возвращает `{ ok: true, plan }` или `{ ok: false, issue }` с кодом и ключом сообщения. Локальный HTTP-провайдер использует эти же контракты и дополняет их health, созданием задания, polling, отменой и загрузкой результата.

Отдельный провайдер `reference-fixture` проверяет вход через Ajv и сравнивает его каноническое представление с точным архивным запросом. Любое изменение стратегии, настроек, политики или целей возвращает `unsupported` до чтения файла. Неверный контракт возвращает `invalidRequest`. Для доступной конфигурации провайдер загружает один статический JSON, валидирует выходную схему и сверяет привязку к профилю, шаблону, каталогам, политикам и архиву. Панель состояния указывает Fixture mode, а расчётный сервис и Fusion показаны как disconnected.

Fixture генерирует корневая команда:

```sh
npm run fixture:web
npm run build
node scripts/check-geometry-plan.mjs apps/web/src/services/fixtures/iphone16-v64.json
```

Генератор читает `referenceRequest` из существующей Python CLI `--describe`, отправляет его через stdin, проверяет доступность исходного чертежа и сохраняет один компактный JSON. Для пересоздания нужен проверенный PDF и переменная, указанная в инструкции подготовки чертежа. Для обычного запуска приложения достаточно файла из репозитория. SHA-256 результата `30df2ccac92a441b8600b80ba30799324dc397995266f56e7721ed6258e96770`.

Keepout 2 отображается как Fail с сообщением об архивном исключении. Статусы Inconclusive остаются из фактических `evidence.status`. Export предоставляет исходный JSON, а форматы F3D, STEP, STL и 3MF показаны как цели будущего исполнителя.

[Интерфейс TypeScript](../../apps/web/src/services/calculation.ts), [подготовка fixture](../../scripts/generate-web-fixture.mjs), [контракт Phase 2C.4](frontend-integration-contract.md).

## Локальный провайдер Phase 4.1

`npm run dev` выбирает HTTP-провайдер. Эталон продолжает быть доступен для чтения, а инженерный запрос отправляется через локальный API. Сетевые ошибки и несовместимые версии отображаются явно. Ответ для другой ревизии остаётся помеченным как устаревший. На стороне браузера проверяются схема и SHA-256 привязанного результата. [HTTP API](local-calculation-api.md) · [отображение](live-geometry-integration.md)
