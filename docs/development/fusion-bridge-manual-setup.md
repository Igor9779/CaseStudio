# Ручной запуск CaseStudioFusionBridge на macOS

Рабочая папка скрипта

```text
/Users/igorbondarenko/Desktop/fuison-iphone-case/fusion-bridge/CaseStudioFusionBridge/
```

Fusion связывается с папкой внутри checkout. Скрипт использует стандартную библиотеку встроенного Python и запускает отдельный проектный `.venv/bin/python` с фиксированным путём CLI. Офлайн-путь проверен с CPython 3.14. Встроенная среда Fusion не требует установки пакетов.

## Подготовка

При отсутствии проектного окружения выполните из корня проекта

```sh
python3.14 -m venv .venv
.venv/bin/python -m pip install -r cad-engine/requirements-contracts.txt
```

Запустите `npm run dev`. Выполните Calculate для нужного черновика. На вкладке **Export** выберите физические компоненты, отметьте подтверждение experimental preflight и нажмите **Prepare Fusion Build**, затем **Download Build Package**. Сервер хранит соответствующее задание до 15 минут.

## Действия в Fusion

1. Самостоятельно откройте Autodesk Fusion.
2. Откройте **Utilities → Add-Ins → Scripts and Add-Ins**, затем вкладку **Scripts**.
3. Нажмите **+**, выберите **Script or add-in from device** и укажите папку `fusion-bridge/CaseStudioFusionBridge` целиком. В ней находятся одноимённые `.py` и `.manifest`.
4. В **My Scripts** выберите **CaseStudioFusionBridge** и нажмите **Run**.
5. Выберите скачанный `*.build.json`. После проверки укажите новое имя для отчёта `*.preflight.json`.
6. После сообщения **Preflight passed · Native build: notRun** вернитесь в Case Studio и загрузите отчёт через **Import BuildResult** у того же пакета.

В некоторых версиях кнопка **+** находится возле группы **My Scripts**. [Создание и подключение скрипта](https://help.autodesk.com/cloudhelp/ENU/Fusion-360-API/files/WritingDebugging_UM.htm) · [Управление скриптами](https://help.autodesk.com/cloudhelp/ENU/Fusion-Model/files/SLD-MANAGE-SCRIPTS-ADD-INS.htm)

Первый запуск использует файловые диалоги, проверяет пакет, версии, хеши и граф, затем сохраняет JSON-отчёт. Документ, тела и эскизы не создаются. Диалоги Fusion остаются предметом первого ручного подтверждения.

## Независимый запуск того же preflight

```sh
.venv/bin/python -I -B fusion-bridge/CaseStudioFusionBridge/preflight_cli.py \
  ~/Downloads/case-studio-build-example.build.json \
  --output ~/Downloads/case-studio-example.preflight.json
```

Подставьте реальные имена файлов. Без `--output` JSON поступает в stdout. Существующий отчёт защищён от перезаписи. Код 2 соответствует отклонённому пакету, код 3 — чтению, зависимостям или записи.
