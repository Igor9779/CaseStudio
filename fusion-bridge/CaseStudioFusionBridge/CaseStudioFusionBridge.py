"""Manual Fusion entry point. Embedded Python only needs the standard library."""

import json
from pathlib import Path
import subprocess

MAX_PACKAGE = 8 * 1024 * 1024


def check_file(package_path):
    folder = Path(__file__).resolve().parent
    interpreter = folder.parents[1] / ".venv/bin/python"
    if not interpreter.is_file():
        raise ValueError("Prepare the project .venv as described in the Case Studio manual.")
    source = Path(package_path)
    if not source.is_file():
        raise ValueError("Select a regular Case Studio Build Package file.")
    with source.open("rb") as stream:
        data = stream.read(MAX_PACKAGE + 1)
    if len(data) > MAX_PACKAGE:
        raise ValueError("Build Package exceeds 8 MiB.")
    result = subprocess.run(
        [str(interpreter), "-I", "-B", str(folder / "preflight_cli.py"), "-"],
        cwd=str(folder), input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        shell=False, check=False, timeout=20,
    )
    if result.returncode:
        try:
            detail = json.loads(result.stderr)["error"]["detail"]
        except (ValueError, KeyError, TypeError):
            detail = "The offline verifier could not run. Check the project .venv."
        raise ValueError(detail)
    report = json.loads(result.stdout)
    return report, result.stdout


def run(context):
    import adsk.core

    ui = adsk.core.Application.get().userInterface
    try:
        choose = ui.createFileDialog()
        choose.title = "Select Case Studio Build Package"
        choose.filter = "Case Studio Build Package (*.json)"
        if choose.showOpen() != adsk.core.DialogResults.DialogOK:
            return
        report, content = check_file(choose.filename)
        save = ui.createFileDialog()
        save.title = "Save Case Studio preflight report"
        save.filter = "JSON files (*.json)"
        save.initialFilename = report["result"]["requestId"] + ".preflight.json"
        if save.showSave() != adsk.core.DialogResults.DialogOK:
            ui.messageBox("Preflight passed. Native build: notRun. Report was not saved.")
            return
        destination = Path(save.filename)
        if destination.suffix.lower() != ".json":
            destination = destination.with_suffix(".json")
        with destination.open("xb") as stream:
            stream.write(content)
        ui.messageBox(
            "Preflight passed. " + str(len(report["operations"])) +
            " declarative operations checked. Native build: notRun.\n\nReport saved to:\n" +
            str(destination)
        )
    except FileExistsError:
        ui.messageBox("Choose a new report filename. Existing files were preserved.")
    except subprocess.TimeoutExpired:
        ui.messageBox("The offline verifier exceeded 20 seconds. Native build: notRun.")
    except (OSError, ValueError, KeyError) as error:
        ui.messageBox("Preflight could not finish. Native build: notRun.\n\n" + str(error))
