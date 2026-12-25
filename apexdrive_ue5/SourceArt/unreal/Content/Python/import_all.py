"""Полный импорт: текстуры и модели, материалы, их назначение, чертежи BP_<id> и карта ApexShowroom.

Запускается из IMPORT.bat или в любом проекте: Tools > Execute Python Script. Итог пишет в Import_Report.txt рядом с IMPORT.bat.
"""
import json
import os
import runpy
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CARS = os.path.join(ROOT, "SourceArt", "cars")
# краска для просмотра; в игре цвет выбирает игрок
PAINT = {"m5f90": (.012, .055, .20), "rs6c8": (.13, .14, .15), "e63s": (.42, .43, .45)}
LIB = unreal.EditorAssetLibrary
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


def fresh(folder, name, cls, factory):
    if LIB.does_asset_exist(f"{folder}/{name}"):
        LIB.delete_asset(f"{folder}/{name}")
    asset = unreal.AssetToolsHelpers.get_asset_tools().create_asset(name, folder, cls, factory)
    if not asset:
        raise RuntimeError(f"cannot create {folder}/{name}")
    return asset


def paint(car):
    asset = fresh(f"/Game/Cars/{car}", f"MI_{car}_Paint", unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew())
    edit = unreal.MaterialEditingLibrary
    edit.set_material_instance_parent(asset, unreal.load_asset("/Game/Materials/M_ApexPaint"))
    edit.set_material_instance_vector_parameter_value(asset, "Color", unreal.LinearColor(*PAINT.get(car, (.3, .02, .02)), 1))
    edit.set_material_instance_scalar_parameter_value(asset, "Imported", 1.0)
    LIB.save_loaded_asset(asset)
    return asset


def blueprint(car):
    """Чертёж BP_<id>: каждый узел — отдельный компонент на своей оси, поэтому двери и капот можно вращать."""
    with open(os.path.join(CARS, car, "placement.json")) as f:
        placement = json.load(f)
    colour = paint(car)
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.Actor)
    bp = fresh(f"/Game/Cars/{car}", f"BP_{car}", unreal.Blueprint, factory)
    data = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem)
    lib = unreal.SubobjectDataBlueprintFunctionLibrary
    root = data.k2_gather_subobject_data_for_blueprint(bp)[0]
    for node, at in placement.items():
        mesh = unreal.load_asset(f"/Game/Cars/{car}/SM_{car}_{node}")
        if not mesh:
            raise RuntimeError(f"{car}: no mesh for {node}")
        handle, why = data.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.StaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle):
            raise RuntimeError(f"{car}: component {node} was not added: {why}")
        data.rename_subobject(handle, unreal.Text(node))
        part = lib.get_object(data.k2_find_subobject_data_from_handle(handle))
        part.set_editor_property("static_mesh", mesh)
        part.set_editor_property("relative_location", unreal.Vector(*at))
        part.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
        slot = mesh.get_material_index("Paint")
        if slot >= 0:
            part.set_editor_property("override_materials", [colour if i == slot else None for i in range(slot + 1)])
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    LIB.save_loaded_asset(bp)


def showroom(cars):
    level = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem)
    actors = unreal.get_editor_subsystem(unreal.EditorActorSubsystem)
    path = "/Game/Cars/ApexShowroom"
    if LIB.does_asset_exist(path):
        log("Showroom map already exists, left as is")
        return
    if not level.new_level(path):
        raise RuntimeError("cannot create the showroom map")
    zero = unreal.Rotator(0, 0, 0)
    floor = actors.spawn_actor_from_object(unreal.load_asset("/Engine/BasicShapes/Plane"), unreal.Vector(0, 0, 0), zero)
    floor.set_actor_scale3d(unreal.Vector(100, 100, 1))
    sun = actors.spawn_actor_from_class(unreal.DirectionalLight, unreal.Vector(0, 0, 500), unreal.Rotator(roll=0, pitch=-42, yaw=150))
    sun.get_component_by_class(unreal.DirectionalLightComponent).set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    actors.spawn_actor_from_class(unreal.SkyAtmosphere, unreal.Vector(0, 0, 0), zero)
    sky = actors.spawn_actor_from_class(unreal.SkyLight, unreal.Vector(0, 0, 300), zero).get_component_by_class(unreal.SkyLightComponent)
    sky.set_editor_property("mobility", unreal.ComponentMobility.MOVABLE)
    sky.set_editor_property("real_time_capture", True)
    for i, car in enumerate(cars):
        where = unreal.Vector(0, (i - (len(cars) - 1) / 2) * 320, 0)
        actor = actors.spawn_actor_from_class(LIB.load_blueprint_class(f"/Game/Cars/{car}/BP_{car}"), where, zero)
        actor.set_actor_label(car)
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(unreal.Vector(900, -650, 260), unreal.Rotator(roll=0, pitch=-10, yaw=144))
    if not level.save_current_level():
        raise RuntimeError("the showroom map was not saved")


def main():
    os.environ["APEX_ROOT"] = ROOT
    cars = sorted(c for c in os.listdir(CARS) if os.path.isfile(os.path.join(CARS, c, "placement.json")))
    steps = [("Models and textures", lambda: script("import_cars.py")), ("Materials", lambda: script("create_materials.py")),
             ("Materials on models", lambda: script("import_cars.py", "-slots")), ("Blueprints", lambda: [blueprint(c) for c in cars]),
             ("Showroom map", lambda: showroom(cars))]
    result = "RESULT: OK"
    log(f"Engine {unreal.SystemLibrary.get_engine_version()}, cars: {', '.join(cars)}")
    try:
        for name, step in steps:
            step()
            log(f"done: {name}")
    except Exception:
        log(f"FAILED: {name}")
        log(traceback.format_exc())
        result = "RESULT: FAILED"
    finally:
        os.environ.pop("APEX_ROOT", None)
    log(result)
    with open(os.path.join(ROOT, "Import_Report.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


main()
