"""Импорт окружения: SourceArt/env/*.fbx -> /Game/Env, SourceArt/env/textures -> /Game/Env/Textures.

Файлы делает SourceArt/blender/env/build_env.py. Порядок тот же, что у машин: этот скрипт, create_materials.py, снова этот с ключом -slots.
"""
import os
import sys

import unreal

ROOT = os.environ.get("APEX_ROOT") or unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path[:0] = [os.path.join(ROOT, "Content", "Python"), os.path.join(ROOT, "SourceArt", "blender")]
from env.envmats import ENV, SCANS  # noqa: E402
from import_cars import LIB, files, run  # noqa: E402

ART = os.path.join(ROOT, "SourceArt", "env")
LEAFY = {k for k, e in ENV.items() if e["kind"] in ("leaf", "turf")} | {k for k, e in SCANS.items() if e["kind"] == "mask"}


def import_mesh(path, name):
    options = unreal.FbxImportUI()
    for key, value in dict(automated_import_should_detect_type=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_STATIC_MESH, import_mesh=True, import_as_skeletal=False, import_materials=False, import_textures=False).items():
        options.set_editor_property(key, value)
    data = options.static_mesh_import_data
    for key, value in dict(combine_meshes=True, auto_generate_collision=False, one_convex_hull_per_ucx=True, generate_lightmap_u_vs=False, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS,
                           vertex_color_import_option=unreal.VertexColorImportOption.REPLACE).items():  # по цвету вершин качается листва
        data.set_editor_property(key, value)
    mesh = run(path, "/Game/Env", name, options, unreal.FbxFactory())
    slots = {str(s.get_editor_property("imported_material_slot_name")) for s in mesh.get_editor_property("static_materials")}
    nanite = mesh.get_editor_property("nanite_settings")
    nanite.set_editor_property("enabled", True)
    nanite.set_editor_property("preserve_area", bool(slots & LEAFY))  # иначе вдали кроны редеют
    nanite.set_editor_property("fallback_percent_triangles", 0.06 if slots & LEAFY else 0.25)
    mesh.set_editor_property("nanite_settings", nanite)
    box = mesh.get_bounding_box()
    size = box.max.z - box.min.z
    if name.startswith("SM_Tree") and not 800 < size < 1900:
        raise RuntimeError(f"{name}: {size:.1f} cm tall, wrong units or axes")
    LIB.save_loaded_asset(mesh)


def import_texture(path, stem):
    texture = run(path, "/Game/Env/Textures", stem)
    texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_WORLD)
    if stem.endswith("_N"):
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
        texture.set_editor_property("srgb", False)
    elif stem.endswith("_ORM") or stem == "T_RoadMask_C":
        texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
        texture.set_editor_property("srgb", False)
    LIB.save_loaded_asset(texture)


def assign():
    for path in LIB.list_assets("/Game/Env", recursive=False):
        mesh = unreal.load_asset(path)
        if not isinstance(mesh, unreal.StaticMesh):
            continue
        for index, slot in enumerate(mesh.get_editor_property("static_materials")):
            name = str(slot.get_editor_property("imported_material_slot_name"))
            car = {"Paint": "M_ApexPaint", "Road": "M_ApexRoad", "Ground": "M_ApexGround"}.get(name, f"M_Car_{name}")  # машины трафика носят материалы машин
            material = "/Game/Materials/" + (f"M_Env_{name}" if name in ENV or name in SCANS else car)
            if not LIB.does_asset_exist(material):
                raise RuntimeError(f"{path}: no material for slot {name}")
            mesh.set_material(index, unreal.load_asset(material))
        LIB.save_loaded_asset(mesh)


def main():
    meshes = files(ART, ".fbx")
    if not meshes:
        unreal.log_warning(f"No environment models in {ART}: the game will use simple shapes")
        return
    if "-slots" in sys.argv:
        assign()
        return
    for name in files(os.path.join(ART, "textures"), (".png", ".jpg")):
        import_texture(os.path.join(ART, "textures", name), os.path.splitext(name)[0])
    for name in meshes:
        import_mesh(os.path.join(ART, name), os.path.splitext(name)[0])
        unreal.log(f"Imported {name}")


if __name__ == "__main__":
    main()
