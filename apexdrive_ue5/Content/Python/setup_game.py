"""Подготовка контента игры за один запуск: модели машин и окружения, материалы, назначение материалов.

Запускают START_GAME.bat и Scripts/Build.ps1. Итог пишет в Setup_Report.txt рядом с ApexDrive.uproject.
Без моделей в SourceArt создаёт только материалы: игра работает на упрощённых машинах.
"""
import os
import runpy
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(HERE))
ART = os.path.join(os.environ.get("APEX_ROOT") or PROJECT, "SourceArt")
lines = []


def log(text):
    lines.append(text)
    unreal.log(text)


def script(name, *args):
    keep = sys.argv
    sys.argv = [name, *args]
    try:
        runpy.run_path(os.path.join(HERE, name), run_name="__main__")
    finally:
        sys.argv = keep


def has_fbx(folder):
    return any(f.lower().endswith(".fbx") for _, _, names in os.walk(folder, followlinks=True) for f in names)


def main():
    os.environ["APEX_ONLY_NEW"] = "1"  # прерванный импорт продолжается с того же места
    cars, env = has_fbx(os.path.join(ART, "cars")), has_fbx(os.path.join(ART, "env"))
    steps = [("Car models and textures", "import_cars.py")] if cars else []
    steps += [("Environment models and textures", "import_env.py")] if env else []
    steps += [("Materials", "create_materials.py")]
    steps += [("Materials on cars", "import_cars.py", "-slots")] if cars else []
    steps += [("Materials on environment", "import_env.py", "-slots")] if env else []
    log(f"Engine {unreal.SystemLibrary.get_engine_version()}, car models: {cars}, environment: {env}")
    result = "RESULT: OK"
    name = ""
    try:
        for name, *call in steps:
            script(*call)
            log(f"done: {name}")
    except Exception:
        log(f"FAILED: {name}")
        log(traceback.format_exc())
        result = "RESULT: FAILED"
    finally:
        os.environ.pop("APEX_ONLY_NEW", None)
    log(result)
    with open(os.path.join(PROJECT, "Setup_Report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


main()
