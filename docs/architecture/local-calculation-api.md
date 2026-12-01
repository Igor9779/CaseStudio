# Локальный API расчёта

`npm run dev` запускает Vite на `http://127.0.0.1:5174` и Express на `http://127.0.0.1:4317`. Браузер обращается к `/api` на своём origin через Vite proxy. Доступ к API ограничен loopback. Маршруты возвращают JSON и `Cache-Control: no-store`.

| Метод и маршрут | Ответ |
| --- | --- |
| `GET /api/health` | Версия транспорта, состояние HTTP и отдельное состояние Python. Для Python доступны `checking`, `ready` и `unavailable`. |
| `GET /api/capabilities` | Проверенный `GeometryLibraryManifest` с версиями схемы и движка. Возвращает 503 при недоступном движке. |
| `POST /api/calculations` | Принимает `GeometryCalculationRequest` 1.0.0. Возвращает 202, метаданные задания и `Location`. |
| `GET /api/calculations/:id` | Статус, время, SHA-256 запроса и результата, сведения об ошибке и измеренные длительности. |
| `GET /api/calculations/:id/result` | Исходные байты проверенного GeometryPlan. Возвращает 409 до появления результата и 404 после удаления записи. |
| `POST /api/calculations/:id/cancel` | Отмена. JSON-тело `{}`. Ответ 202 содержит последнее известное состояние задания. |

Ответ об ошибке содержит `error.code`, `error.detail` и при наличии `error.path`. HTTP 403 применяется к чужому Host/Origin, запрещённым входам и архивному режиму. HTTP 422 применяется к контрактным ошибкам и конфликтам применимости. HTTP 429 сообщает о заполнении очереди или исчерпании лимита запросов.

`POST` требует `Content-Type: application/json` и `X-Case-Studio: 1`. JSON ограничен 64 КиБ, сжатые тела отклоняются. Проверяются точные локальные Host и Origin, а также Fetch Metadata при наличии. CORS-заголовки для сторонних сайтов отсутствуют. Прямые локальные CLI-клиенты могут передавать запрос без Origin.

Сервер проверяет контракт Ajv и применяет общую с интерфейсом политику разрешений. Запрос использует закреплённые профиль, шаблон, каталог и политику. Публичные overrides, заводские размеры, ограничения и planned-стратегии отклоняются. Рабочий режим `engineering` принимает выходную цель `json/assembly` или пустой список целей. Python Resolver проверяет запрос повторно. [Политика](frontend-editing-policy.md) · [исполнитель Python](python-process-runner.md)

Для ручной проверки можно передать JSON из Case Studio.

```sh
curl -fsS http://127.0.0.1:4317/api/health
curl -fsS -H 'Content-Type: application/json' -H 'X-Case-Studio: 1' \
  --data-binary @case-studio-calculation-request.json \
  http://127.0.0.1:4317/api/calculations
```
