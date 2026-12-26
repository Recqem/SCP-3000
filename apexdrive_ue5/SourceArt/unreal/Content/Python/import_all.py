"""Полный импорт: машины, окружение, материалы, чертежи BP_<id>, карты ApexShowroom и ApexAutumnRoad.

Запускается из IMPORT.bat или в любом проекте: Tools > Execute Python Script. Итог пишет в Import_Report.txt рядом с IMPORT.bat.
"""
import json
import math
import os
import runpy
import sys
import traceback

import unreal

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CARS = os.path.join(ROOT, "SourceArt", "cars")
SLICE = os.path.join(ROOT, "SourceArt", "env", "slice.json")
# краска для просмотра; в игре цвет выбирает игрок
PAINT = {"m5f90": (.012, .055, .20), "rs6c8": (.13, .14, .15), "e63s": (.42, .43, .45),
         "amgone": (.45, .46, .48), "c63s": (.42, .43, .45), "cls63": (.10, .11, .12), "g63": (.012, .013, .014),
         "gt63s": (.05, .055, .06), "gtbs": (.62, .13, .01), "m2g87": (.03, .19, .40), "m3e46": (.33, .35, .38),
         "m3e92": (.35, .03, .02), "m3g80": (.02, .19, .10), "m4g82": (.62, .55, .02), "m5e60": (.10, .115, .13),
         "m5g90": (.03, .05, .16), "m8f92": (.02, .10, .30), "r8gt": (.40, .41, .43), "r8v10": (.62, .42, .01),
         "rs3": (.03, .30, .06), "rs4b9": (.42, .02, .03), "rs5f5": (.05, .16, .10), "rs7c8": (.03, .035, .05),
         "rsetron": (.12, .14, .15), "rsq8": (.40, .17, .02), "s223": (.02, .025, .035), "sl63": (.02, .06, .16),
         "sls": (.42, .015, .015), "ttrs": (.02, .20, .42), "x5m": (.42, .03, .02)}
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


# Вид картинки. Те же числа, что в AApexWorld::SetLook: слабые смаз и свечение, почти нейтральный цвет.
LOOK = dict(auto_exposure_min_brightness=-1.0, auto_exposure_max_brightness=15.0, motion_blur_amount=.28, motion_blur_max=3.0, bloom_intensity=.35, lens_flare_intensity=.15, vignette_intensity=.18,
            scene_fringe_intensity=0.0, color_saturation=unreal.Vector4(1, 1, 1, .96), color_contrast=unreal.Vector4(1, 1, 1, 1.04), ambient_occlusion_intensity=.6, lumen_scene_detail=2.0,
            lumen_final_gather_quality=1.5, lumen_reflection_quality=1.5, lumen_skylight_leaking=.02)


def lighting(actors, sun_pitch, sun_yaw):
    zero = unreal.Rotator(0, 0, 0)

    def put(cls, component, at=(0, 0, 0), turn=zero, **props):
        part = actors.spawn_actor_from_class(cls, unreal.Vector(*at), turn).get_component_by_class(component)
        for key, value in props.items():
            part.set_editor_property(key, value)
        return part
    movable = unreal.ComponentMobility.MOVABLE
    put(unreal.DirectionalLight, unreal.DirectionalLightComponent, (0, 0, 500), unreal.Rotator(roll=0, pitch=sun_pitch, yaw=sun_yaw), mobility=movable, intensity=70000.0, light_source_angle=.54,
        atmosphere_sun_light=True, contact_shadow_length=.03, cast_cloud_shadows=True, cloud_shadow_strength=.6, volumetric_scattering_intensity=1.6)
    put(unreal.SkyAtmosphere, unreal.SkyAtmosphereComponent)
    put(unreal.SkyLight, unreal.SkyLightComponent, (0, 0, 300), mobility=movable, real_time_capture=True)
    clouds = put(unreal.VolumetricCloud, unreal.VolumetricCloudComponent)
    cloud = unreal.load_asset("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst")
    if cloud:
        clouds.set_editor_property("material", cloud)
    put(unreal.ExponentialHeightFog, unreal.ExponentialHeightFogComponent, fog_density=.007, fog_height_falloff=.12, enable_volumetric_fog=True, volumetric_fog_scattering_distribution=.55, volumetric_fog_distance=12000.0)
    volume = actors.spawn_actor_from_class(unreal.PostProcessVolume, unreal.Vector(0, 0, 0), zero)
    volume.set_editor_property("unbound", True)
    settings = volume.get_editor_property("settings")
    for key, value in LOOK.items():
        settings.set_editor_property("override_" + key, True)
        settings.set_editor_property(key, value)
    volume.set_editor_property("settings", settings)


def new_map(path):
    """Пустая карта или None, если она уже есть: чужую расстановку не затираем."""
    if LIB.does_asset_exist(path):
        log(f"{path} already exists, left as is")
        return None
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).new_level(path):
        raise RuntimeError(f"cannot create {path}")
    return unreal.get_editor_subsystem(unreal.EditorActorSubsystem)


def save_map(path, eye, turn):
    unreal.get_editor_subsystem(unreal.UnrealEditorSubsystem).set_level_viewport_camera_info(eye, turn)
    if not unreal.get_editor_subsystem(unreal.LevelEditorSubsystem).save_current_level():
        raise RuntimeError(f"{path} was not saved")


def showroom(cars):
    path = "/Game/Cars/ApexShowroom"
    actors = new_map(path)
    if not actors:
        return
    zero = unreal.Rotator(0, 0, 0)
    floor = actors.spawn_actor_from_object(unreal.load_asset("/Engine/BasicShapes/Plane"), unreal.Vector(0, 0, 0), zero)
    floor.set_actor_scale3d(unreal.Vector(100, 100, 1))
    lighting(actors, -42, 150)
    for i, car in enumerate(cars):
        row, wide = i // 10, min(10, len(cars))  # ряды по десять
        where = unreal.Vector(-row * 750, (i % 10 - (wide - 1) / 2) * 320, 0)
        actor = actors.spawn_actor_from_class(LIB.load_blueprint_class(f"/Game/Cars/{car}/BP_{car}"), where, zero)
        actor.set_actor_label(car)
    save_map(path, unreal.Vector(900, -650, 260), unreal.Rotator(roll=0, pitch=-10, yaw=144))


def scenery(items):
    """BP_AutumnRoad: по компоненту с инстансами на каждую модель, расстановка из ядра игры."""
    factory = unreal.BlueprintFactory()
    factory.set_editor_property("parent_class", unreal.Actor)
    bp = fresh("/Game/Env", "BP_AutumnRoad", unreal.Blueprint, factory)
    data, lib = unreal.get_engine_subsystem(unreal.SubobjectDataSubsystem), unreal.SubobjectDataBlueprintFunctionLibrary
    root = data.k2_gather_subobject_data_for_blueprint(bp)[0]
    for name, rows in items.items():
        mesh = unreal.load_asset(f"/Game/Env/SM_{name}")
        if not mesh:
            raise RuntimeError(f"no environment mesh SM_{name}")
        handle, why = data.add_new_subobject(unreal.AddNewSubobjectParams(parent_handle=root, new_class=unreal.HierarchicalInstancedStaticMeshComponent, blueprint_context=bp))
        if not lib.is_handle_valid(handle):
            raise RuntimeError(f"component {name} was not added: {why}")
        data.rename_subobject(handle, unreal.Text(name))
        part = lib.get_object(data.k2_find_subobject_data_from_handle(handle))
        part.set_editor_property("static_mesh", mesh)
        places = [unreal.Transform(location=unreal.Vector(*r[:3]), rotation=unreal.Rotator(roll=0, pitch=r[4], yaw=r[3]), scale=unreal.Vector(*r[5:8])) for r in rows]
        part.add_instances(places, False)
    unreal.BlueprintEditorLibrary.compile_blueprint(bp)
    LIB.save_loaded_asset(bp)


def autumn_road(cars):
    with open(SLICE) as f:
        data = json.load(f)
    path = "/Game/Env/ApexAutumnRoad"
    if LIB.does_asset_exist(path):
        log(f"{path} already exists, left as is")
        return
    scenery(data["items"])
    actors = new_map(path)
    zero = unreal.Rotator(0, 0, 0)
    for part in ("Road", "Verge", "Terrain"):
        actors.spawn_actor_from_object(unreal.load_asset(f"/Game/Env/SM_Slice_{part}"), unreal.Vector(0, 0, 0), zero)
    actors.spawn_actor_from_class(LIB.load_blueprint_class("/Game/Env/BP_AutumnRoad"), unreal.Vector(0, 0, 0), zero)

    def spot(metres, side, lift=0):
        x, y, z, yaw = data["path"][60 + metres // 2]
        a = math.radians(yaw)
        return unreal.Vector(x - math.sin(a) * side * 100, y + math.cos(a) * side * 100, z + lift), yaw
    for i, car in enumerate(cars[:8]):  # больше на кусок дороги не нужно, остальные стоят в ApexShowroom
        where, yaw = spot(i * 14, 1.7 if i % 2 == 0 else -1.7)
        actor = actors.spawn_actor_from_class(LIB.load_blueprint_class(f"/Game/Cars/{car}/BP_{car}"), where, unreal.Rotator(roll=0, pitch=0, yaw=yaw))
        actor.set_actor_label(car)
    eye, yaw = spot(-10, -1.4, 130)
    lighting(actors, -20, yaw + 200)  # низкое солнце навстречу камере: листва просвечивает
    save_map(path, eye, unreal.Rotator(roll=0, pitch=1, yaw=yaw + 6))


def main():
    os.environ["APEX_ROOT"] = ROOT
    cars = sorted(c for c in os.listdir(CARS) if os.path.isfile(os.path.join(CARS, c, "placement.json")))
    env = os.path.isfile(SLICE)  # архив без окружения тоже годится
    steps = [("Car models and textures", lambda: script("import_cars.py"))]
    steps += [("Environment models and textures", lambda: script("import_env.py"))] if env else []
    steps += [("Materials", lambda: script("create_materials.py")), ("Materials on cars", lambda: script("import_cars.py", "-slots"))]
    steps += [("Materials on environment", lambda: script("import_env.py", "-slots"))] if env else []
    steps += [("Blueprints", lambda: [blueprint(c) for c in cars]), ("Showroom map", lambda: showroom(cars))]
    steps += [("Autumn road map", lambda: autumn_road(cars))] if env else []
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
