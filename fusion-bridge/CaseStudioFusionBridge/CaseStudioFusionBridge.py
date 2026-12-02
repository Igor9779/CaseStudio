"""Manual Fusion entry point. Embedded Python only needs the standard library."""

from importlib import import_module, util
import json
from pathlib import Path
import subprocess
import sys

MAX_PACKAGE = 8 * 1024 * 1024
MAX_REPORT = 64 * 1024
HERE = Path(__file__).resolve().parent


def read_file(package_path):
    source = Path(package_path)
    if not source.is_file():
        raise ValueError("Select a regular Case Studio Build Package file.")
    with source.open("rb") as stream:
        data = stream.read(MAX_PACKAGE + 1)
    if len(data) > MAX_PACKAGE:
        raise ValueError("Build Package exceeds 8 MiB.")
    return data


def verify(data, *options):
    interpreter = HERE.parents[1] / ".venv/bin/python"
    if not interpreter.is_file():
        raise ValueError("Prepare the project .venv as described in the Case Studio manual.")
    result = subprocess.run(
        [str(interpreter), "-I", "-B", str(HERE / "preflight_cli.py"), "-", *options],
        cwd=str(HERE), input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        shell=False, check=False, timeout=20,
    )
    if result.returncode:
        try:
            detail = json.loads(result.stderr)["error"]["detail"]
        except (ValueError, KeyError, TypeError):
            detail = "The offline verifier could not run. Check the project .venv."
        raise ValueError(detail)
    return json.loads(result.stdout), result.stdout


def check_file(package_path):
    return verify(read_file(package_path))


def load_native_modules():
    name = "_case_studio_fusion_bridge"
    if name not in sys.modules:
        spec = util.spec_from_file_location(name, HERE / "bridge/__init__.py",
                                            submodule_search_locations=[str(HERE / "bridge")])
        module = util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return import_module(name + ".native_executor"), import_module(name + ".fusion_runtime")


def save_report(core, ui, report, content, suffix, summary):
    save = ui.createFileDialog()
    save.title = "Save Case Studio " + suffix + " report"
    save.filter = "JSON files (*.json)"
    save.initialFilename = report["result"]["requestId"] + "." + suffix + ".json"
    if save.showSave() != core.DialogResults.DialogOK:
        ui.messageBox(summary + "\n\nReport was not saved.")
        return
    destination = Path(save.filename)
    if destination.suffix.lower() != ".json":
        destination = destination.with_suffix(".json")
    try:
        with destination.open("xb") as stream:
            stream.write(content)
    except FileExistsError:
        ui.messageBox("Choose a new report filename. Existing files were preserved.")
        return save_report(core, ui, report, content, suffix, summary)
    ui.messageBox(summary + "\n\nReport saved to:\n" + str(destination))


def ask_native(core, ui, data, report):
    buttons = core.MessageBoxButtonTypes
    icon = core.MessageBoxIconTypes
    choice = ui.messageBox(
        f"Preflight passed. {len(report['operations'])} declarative operations checked.\n\n"
        "Yes: review Native Body Prototype.\nNo: save only the preflight report.\nCancel: exit.",
        "Case Studio · Build mode", buttons.YesNoCancelButtonType, icon.QuestionIconType,
    )
    if choice != core.DialogResults.DialogYes:
        return choice, None
    try:
        prepared, _ = verify(data, "--native-preparation")
    except (OSError, ValueError, subprocess.TimeoutExpired) as error:
        ui.messageBox("Native preparation stopped. Native build: notRun.\n\n" + str(error))
        return core.DialogResults.DialogNo, None
    if prepared["preflight"]["manifestSha256"] != report["manifestSha256"]:
        raise ValueError("Native preparation returned a different Build Package.")
    spec = prepared["native"]
    findings = "\n".join(f"{row['id']} · {row['status']}" for row in spec["findings"][:14])
    extra = len(spec["findings"]) - 14
    if extra > 0:
        findings += f"\n+ {extra} additional findings in the original plan."
    confirmation = ui.messageBox(
        f"Create a new unsaved Fusion document for the experimental TPU base body?\n\n"
        f"Selected package includes TPU_Case. Only the base-body operations will run.\n"
        f"Engineering: {spec['engineering']}. Production: blocked.\n\n{findings}\n\n"
        "Physical fit, RF, full optics and Apple conformity require separate verification.",
        "Case Studio · Native Body Prototype", buttons.YesNoButtonType, icon.WarningIconType,
    )
    return (choice, spec) if confirmation == core.DialogResults.DialogYes else (core.DialogResults.DialogNo, None)


def run(context):
    import adsk.core as core
    import adsk.fusion as fusion

    app = core.Application.get()
    ui = app.userInterface
    try:
        choose = ui.createFileDialog()
        choose.title = "Select Case Studio Build Package"
        choose.filter = "Case Studio Build Package (*.json)"
        if choose.showOpen() != core.DialogResults.DialogOK:
            return
        data = read_file(choose.filename)
        preflight, content = verify(data)
        decision, spec = ask_native(core, ui, data, preflight)
        if decision == core.DialogResults.DialogCancel:
            return
        if spec is None:
            save_report(core, ui, preflight, content, "preflight",
                        f"Preflight passed. {len(preflight['operations'])} declarative operations checked. Native build: notRun.")
            return
        executor, runtime = load_native_modules()
        report = executor.execute_native(preflight, spec, runtime.FusionRuntime(app, core, fusion))
        content = (json.dumps(report, ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n").encode("utf-8")
        if len(content) > MAX_REPORT:
            raise ValueError("Native Body Prototype report exceeds 64 KiB.")
        summary = (f"Native Body Prototype: {report['nativeBuild']}. Native BRep: {report['nativeBRep']}.\n"
                   f"Production: blocked. Stage: {report['stage']}.")
        if report["result"]["errors"]:
            summary += "\n" + report["result"]["errors"][0]["message"]
        save_report(core, ui, report, content, "native-body", summary)
    except subprocess.TimeoutExpired:
        ui.messageBox("The package verifier exceeded 20 seconds.")
    except (OSError, ValueError, KeyError, RuntimeError, ImportError) as error:
        ui.messageBox("Case Studio Bridge could not finish.\n\n" + str(error))
