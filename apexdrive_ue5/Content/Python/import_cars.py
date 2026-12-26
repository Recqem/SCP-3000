"""Импорт моделей: SourceArt/cars/<id>/<Узел>.fbx -> /Game/Cars/<id>/SM_<id>_<Узел>, SourceArt/textures -> /Game/Cars/Textures.

FBX и текстуры делают SourceArt/blender/build.py и textures.py. Порядок: этот скрипт, затем create_materials.py
(ему нужны текстуры), затем снова этот с ключом -slots, чтобы назначить материалы. Build.ps1 делает всё сам.
"""
import os
import sys

import unreal

# APEX_ROOT задаёт import_all.py: там скрипты могут лежать вне открытого проекта
ROOT = os.environ.get("APEX_ROOT") or unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
ART = os.path.join(ROOT, "SourceArt")
sys.path.insert(0, os.path.join(ART, "blender"))
from mats import CLEAR  # noqa: E402

TOOLS = unreal.AssetToolsHelpers.get_asset_tools()
LIB = unreal.EditorAssetLibrary
MESHES = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
# доля треугольников и размер на экране; для Nanite это запасные уровни (трассировка, слабое железо)
LODS = ((1.0, 1.0), (0.45, 0.45), (0.15, 0.2), (0.04, 0.07))


def run(filename, folder, name, options=None, factory=None):
    task = unreal.AssetImportTask()
    for key, value in dict(filename=filename, destination_path=folder, destination_name=name, automated=True, replace_existing=True, save=True).items():
        task.set_editor_property(key, value)
    if options:
        task.set_editor_property("options", options)
    if factory:
        task.set_editor_property("factory", factory)
    TOOLS.import_asset_tasks([task])
    asset = unreal.load_asset(f"{folder}/{name}")
    if not asset:
        raise RuntimeError(f"import failed: {filename}")
    return asset


def import_mesh(path, car, node):
    options = unreal.FbxImportUI()
    options.set_editor_property("automated_import_should_detect_type", False)
    options.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH)
    options.set_editor_property("import_mesh", True)
    options.set_editor_property("import_as_skeletal", False)
    options.set_editor_property("import_materials", False)
    options.set_editor_property("import_textures", False)
    data = options.static_mesh_import_data
    data.set_editor_property("combine_meshes", True)
    data.set_editor_property("auto_generate_collision", False)
    data.set_editor_property("generate_lightmap_u_vs", False)
    data.set_editor_property("normal_import_method", unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS)
    mesh = run(path, f"/Game/Cars/{car}", f"SM_{car}_{node}", options, unreal.FbxFactory())  # фабрика явно: Interchange понимает эти настройки иначе
    if node == "Body":
        box = mesh.get_bounding_box()
        length = box.max.x - box.min.x
        if not 380 < length < 560:
            raise RuntimeError(f"{car}: body is {length:.1f} cm long, wrong units or axes")
    reduction = unreal.StaticMeshReductionOptions()
    reduction.set_editor_property("auto_compute_lod_screen_size", False)
    reduction.set_editor_property("reduction_settings", [unreal.StaticMeshReductionSettings(percent_triangles=p, screen_size=s) for p, s in LODS])
    MESHES.set_lods(mesh, reduction)
    if not node.endswith("_Glass"):  # прозрачное Nanite не рисует
        nanite = mesh.get_editor_property("nanite_settings")
        nanite.set_editor_property("enabled", True)
        mesh.set_editor_property("nanite_settings", nanite)
    LIB.save_loaded_asset(mesh)


def import_texture(path, stem):
    texture = run(path, "/Game/Cars/Textures", stem)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_VEHICLE)
    texture.set_editor_property("max_texture_size", 4096)
    texture.set_editor_property("never_stream", False)
    if stem.endswith("_N"):
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        texture.set_editor_property("srgb", False)
    elif stem.endswith("_ORM"):
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property("srgb", False)
    LIB.save_loaded_asset(texture)


def assign(car):
    """Слот -> /Game/Materials/M_Car_<слот>. Краску игра ставит сама, но для редактора нужна и она."""
    for path in LIB.list_assets(f"/Game/Cars/{car}", recursive=False):
        mesh = unreal.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh):
            continue
        for index, slot in enumerate(mesh.get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name"))
            material = "/Game/Materials/" + ("M_ApexPaint" if name == "Paint" else f"M_Car_{name}")
            if not LIB.does_asset_exist(material):
                raise RuntimeError(f"{path}: no material for slot {name}")
            if (name in CLEAR) != str(mesh.get_name()).endswith("_Glass"):
                raise RuntimeError(f"{path}: transparent slot {name} is in a Nanite mesh")
            mesh.set_material(index, unreal.load_asset(material))
        LIB.save_loaded_asset(mesh)


def files(folder, ext):
    return sorted(f for f in os.listdir(folder) if f.lower().endswith(ext)) if os.path.isdir(folder) else []


def main():
    cars_dir = os.path.join(ART, "cars")
    cars = sorted(c for c in os.listdir(cars_dir) if files(os.path.join(cars_dir, c), ".fbx")) if os.path.isdir(cars_dir) else []
    if not cars:
        unreal.log_warning(f"No car models in {cars_dir}: the game will use procedural bodies")
    if "-slots" in sys.argv:
        for car in cars:
            assign(car)
        return
    for name in files(os.path.join(ART, "textures"), ".png"):
        import_texture(os.path.join(ART, "textures", name), os.path.splitext(name)[0])
    for car in cars:
        if os.environ.get("APEX_ONLY_NEW") and all(LIB.does_asset_exist(f"/Game/Cars/{car}/SM_{car}_{os.path.splitext(n)[0]}") for n in files(os.path.join(cars_dir, car), ".fbx")):
            continue
        for name in files(os.path.join(cars_dir, car), ".fbx"):
            import_mesh(os.path.join(cars_dir, car, name), car, os.path.splitext(name)[0])
        unreal.log(f"Imported {car}")


if __name__ == "__main__":
    main()
