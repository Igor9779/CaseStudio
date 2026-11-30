# Восстановление OPEN_CUTOUTS — 1.1.0

Восстановлен исторический набор с отдельными U-вырезами Action, Volume Up, Volume Down, Side Button и USB-C. Основной генератор и specs побайтно скопированы из найденной резервной копии. Архитектура не улучшалась и не рефакторилась.

## Источники и точность

Git отсутствует: `git status`, `git log` и `git reflog` подтвердили, что папка не является репозиторием. Commit восстановления отсутствует.

- `/private/tmp/iphone16-before-merged-cutouts/` — точные копии `FusionIPhone16Case.py` (66889 байт), `specs.py` (7885 байт), `test_open_cutouts.py` (12173 байт), `README_RU.md` (23397 байт), сохранённые до 1.2.0.
- `/private/tmp/iphone16-before-offset-121/sketch_coordinates.py` — исходный вспомогательный модуль 2278 байт, идентичный копии в `iPhone16Case_TPU_V1.zip`.
- Архив `iPhone16Case_TPU_V1.zip` версии 1.0.3 — исходные неизменённые `test_sketch_constraints.py`, `verify_geometry.py`, `drawing_data.json` и точные базовые байты двух тестовых модулей и manifest.
- Сохранённая история этой же рабочей сессии `rollout-2026-11-09T13-22-41-01a1c00b-cee8-7060-85d4-7aeb4d7a2018.jsonl` содержит дословные правки 1.1.0: строки 63 (два тестовых модуля), 90 (manifest и полный первоначальный OPEN_CUTOUTS_RU.md), 97 (окончательная правка документа). Именно эти исторические hunks применены к архивным байтам; новых правок по описанию не придумывалось.

Получены размеры `test_parameter_sweep.py` 8923, `test_recompute_pipeline.py` 6936, manifest 372 и OPEN_CUTOUTS_RU.md 11451 байт — все совпали с исторической записью каталога на строке 107. Запись 113 подтверждает исторические `Ran 31 tests ... OK`. Документ OPEN_CUTOUTS возвращён к исходному тексту, без поздней ссылки на 1.2.0.

Это восстановление из копий и записанных точных исторических изменений, а не реконструкция геометрии по словесным требованиям. Полная цепочка происхождения, SHA-256 базовых архивных файлов и исторических patches сохранена в [target_provenance.json](../backups/before-OPEN_CUTOUTS-restore-20261109-165012-710872/target_provenance.json). Выдержки истории находятся в `source_evidence` той же резервной папки. `target_original` хранит установленный эталон, с которым сверены рабочие файлы.

## Резервная копия до замены

[before-OPEN_CUTOUTS-restore-20261109-165012-710872](../backups/before-OPEN_CUTOUTS-restore-20261109-165012-710872) создана до восстановления. Сохранены 103 файла, включая текущие исходники 1.2.2, тесты, README, экспериментальный проект, отчёты, архив и все учтённые exports/диагностику; SHA-256 и размеры находятся в `before_sha256.json`. Исключены только окружение `.venv`, старые backups, Git, производные `__pycache__` и `.DS_Store`. Использованные временные оригиналы дополнительно сохранены в резервной папке, поэтому их исчезновение из `/private/tmp` не лишит проект источника восстановления.

## Заменённые файлы

- `FusionIPhone16Case/FusionIPhone16Case.py`
- `FusionIPhone16Case/specs.py`
- `tests/test_open_cutouts.py`
- `README_RU.md`
- `FusionIPhone16Case/sketch_coordinates.py`
- `tests/test_sketch_constraints.py`
- `tests/test_parameter_sweep.py`
- `tests/test_recompute_pipeline.py`
- `FusionIPhone16Case/FusionIPhone16Case.manifest`
- `analysis/OPEN_CUTOUTS_RU.md`

`tests/verify_geometry.py` и `FusionIPhone16Case/drawing_data.json` уже были идентичны эталонам; замена не понадобилась. В каталоге эталонов 12 файлов, из них изменено 10.

Поздние `tests/test_outline_topology.py`, `test_control_constraint_ownership.py`, `test_spline_experiment.py` перенесены в `backups/before-OPEN_CUTOUTS-restore-20261109-165012-710872/later_tests/`. Эти тесты относятся к отсутствующей в 1.1.0 архитектуре и мешали бы запуску исторического набора. Их байты сохранены; полный прежний согласованный набор с кодом 1.2.2 также находится в `before/`. Тестовые файлы 1.1.0 возвращены к оригиналам, проверки не переписывались ради результата 31.

## Отменённые поздние изменения

- Общий проём Action/Volume 38 мм заменён исходными тремя отдельными U-вырезами.
- Общий нижний проём 39,59 мм заменён отдельным USB-C U-вырезом и двумя исходными акустическими капсулами.
- Вернулась исходная схема координатных опор; прямые driving-размеры native spline controls, generic seeds и этапы подготовки 176 размеров отсутствуют.
- Возвращена исходная последовательность построения Bézier и Offset без добавленных в 1.2.x топологических предэкспериментальных проверок и принудительного флага topology matching.
- Удалены из активного генератора связанные experimental bindings/диагностика и тринадцатая проба `bottomOpeningMargin`; сохранены оригинальные `verify()`, `sweep()` и диагностика 1.1.0.

Корпус, камера, полость, зазоры, заводские оси, отдельный Side Button, Camera Control и четыре экспорта соответствуют оригиналу 1.1.0. Допуски координат 0,00001 мм и габаритов 0,03 мм сохранены.

## Проверки после восстановления

Команды:

```sh
.venv/bin/python -m unittest discover -s tests -p 'test_*.py' -v
.venv/bin/python tests/verify_geometry.py
```

- **31 тест: 0 ошибок, 0 отказов, 0 пропусков**, 23.757 с. Состав совпал с историческим: 11 U-вырезы, 8 sweep, 7 пересчёт/ссылки, 5 координатные ограничения.
- Все 10 активных Python-файлов генератора, тестов и исходных инструментов разобраны с `ast.parse(..., feature_version=(3, 9))`. Это проверка синтаксиса Python 3.9; тесты выполнялись установленным Python из `.venv`, не отдельным интерпретатором 3.9.
- Математическая проверка PDF/профиля прошла. Максимальное отсчётное отклонение — 0,013669154 мм. Расчётные габариты — 75,23 × 151,24 × 10,51 мм.
- Проверены пять отдельных U-проёмов, радиус 1,00 мм, minCutoutWeb 0,60 мм, минимальное расстояние между проёмами 2,40 мм и нижняя перемычка USB-C 0,70 мм.
- Исходная проверка открытого прохода через стенку и бортик, задней панели, локальных перемычек и Camera Control формирует 23 контрольных объёма. Их наличие и границы проверены офлайн; реальное Boolean-пересечение в Fusion здесь не выполнялось.
- `verify()` присутствует; `sweep()` содержит ровно 12 исходных проб. `RUN_PARAMETER_SWEEP=True`, `EXPORT_ON_SUCCESS=True`.
- В исходном коде сохранены `createFusionArchiveExportOptions`, `createSTEPExportOptions`, `createC3MFExportOptions`, `createSTLExportOptions`.
- Все 12 файлов совпали побайтно и по SHA-256 с `target_original`; основные два файла также непосредственно с резервными оригиналами из `/private/tmp`.

| U-вырез | Ширина у передней кромки, мм | Нижняя Z, мм |
|---|---:|---:|
| Action | 7.500 | 2.270 |
| Volume up | 11.800 | 2.270 |
| Volume down | 11.800 | 2.270 |
| Side button | 18.300 | 2.270 |
| USB-C | 15.050 | 0.300 |

Полные результаты и аналитические параметры: [RESTORE_OPEN_CUTOUTS_validation.json](RESTORE_OPEN_CUTOUTS_validation.json).

## SHA-256 восстановленного набора

[Файл контрольных сумм](RESTORE_OPEN_CUTOUTS_SHA256SUMS.txt). Проверка из корня проекта: `shasum -a 256 -c analysis/RESTORE_OPEN_CUTOUTS_SHA256SUMS.txt`.

| Файл | SHA-256 |
|---|---|
| `FusionIPhone16Case/FusionIPhone16Case.py` | `18fb6d1c11ab29a1c142c99cbc4cacc3b45125739957cd55efa240262a057f76` |
| `FusionIPhone16Case/specs.py` | `66325d54f01593259ecf8695bd1ba6c4452ab49f7aa99e7001fbb205050214b7` |
| `tests/test_open_cutouts.py` | `4eb75eecb2f2ab02dbfe2ac239a7392492688a47112f2006796e3e2a883d2f8c` |
| `README_RU.md` | `45efec49d36da2bd0eb978064ece256f4956e0e157e4009aabb8caa67ee6e1e7` |
| `FusionIPhone16Case/sketch_coordinates.py` | `680e6031c841141a5296ae7d6e5aa2a45afa72d5b693350169090170df7ba229` |
| `tests/test_sketch_constraints.py` | `7518442266067b60d32be195be77580fc400cc555077f38d46257691c5b948b3` |
| `tests/verify_geometry.py` | `c4066cbc2f7c5aa88c12b6f7206a30e23fc0028200dc4418e5b739f3585ecf94` |
| `FusionIPhone16Case/drawing_data.json` | `cd3a8293b4494d47087875fb1d7313c48635b27cd467532fbc95e6b92f132af1` |
| `tests/test_parameter_sweep.py` | `f67dbe4f50a33e77f04eeb43488797f18493812ee4df9359ba94aee5c842de90` |
| `tests/test_recompute_pipeline.py` | `30cb589e6376cc812ccb0d5aca3c93e8c9f6a8da0bd6122982393a9631d6b7ea` |
| `FusionIPhone16Case/FusionIPhone16Case.manifest` | `a186ab106e367bc3f473d79d4643530c4b79ea78613db5492227af501d398519` |
| `analysis/OPEN_CUTOUTS_RU.md` | `9e29faf3c931a4737bb86d8409cadbb588438e7b2f6a54a16fb2fd6172bc7324` |

## Сохранность экспериментов и нативный статус

`FusionSplineExperiment`, все прежние диагностические запуски `exports/`, поздние аналитические отчёты, исходный ZIP, инструменты эксперимента и другие не затронутые восстановлением файлы сохранены. Побайтовая проверка по `before_sha256.json` не нашла неожиданных изменений. Исторический OPEN_CUTOUTS_RU.md восстановлен; его поздняя редакция сохранена в `before/analysis/`.

**Нативный запуск после восстановления не проводился.** Наличие API-вызовов и успех адаптеров не подтверждают BRep, Offset, native sweep или экспорт. Сохранено известное историческое ограничение этой версии: журнал `exports/20261109-133737-454402/` показывает отказ на третьей пробе sweep (`phoneWidth=72.00 mm`). Восстановление возвращает тот же код вместе с этим ограничением; исправления поверх оригинала не вносились.

## Повторный запуск в Fusion

1. Откройте Autodesk Fusion и рабочее пространство **Design**.
2. Откройте **Utilities → Scripts and Add-Ins → Scripts**.
3. Добавьте папку `FusionIPhone16Case` из этого рабочего проекта и выберите **FusionIPhone16Case**, затем **Run**. Manifest восстановлен до версии **1.1.0**. Убедитесь, что выбран рабочий проект, а не копия из `backups` и не `FusionSplineExperiment`.
4. Скрипт создаёт новый документ и новую папку `exports/<дата-время>/`; исходные документы не редактирует. Дождитесь baseline и всех 12 trial/restore. F3D, STEP, 3MF и STL экспортируются только после успешных проверок.
5. При отказе используйте `FAILED.txt`, `diagnostics.jsonl`, `coordinate_failures.json` и `sweep_results.json` из новой папки запуска. Отказ не считается успешным построением.
