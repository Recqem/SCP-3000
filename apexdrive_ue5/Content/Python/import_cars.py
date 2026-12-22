"""Импорт готовых моделей: SourceArt/cars/<id>/*.fbx и текстуры -> /Game/Cars/<id>/SM_<id>_Body с Nanite.

Требования к модели — в Content/README.md. Код подхватит её вместо заготовки без перекомпиляции.
"""
import os
import unreal

ROOT = os.path.join(unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir()), "SourceArt", "cars")
TOOLS = unreal.AssetToolsHelpers.get_asset_tools()


def run(filename, folder, name, options=None):
    task = unreal.AssetImportTask()
    task.set_editor_property("filename", filename)
    task.set_editor_property("destination_path", folder)
    task.set_editor_property("destination_name", name)
    task.set_editor_property("automated", True)
    task.set_editor_property("replace_existing", True)
    task.set_editor_property("save", True)
    if options:
        task.set_editor_property("options", options)
    TOOLS.import_asset_tasks([task])
    asset = unreal.load_asset(f"{folder}/{name}")
    if not asset:
        raise RuntimeError(f"import failed: {filename}")
    return asset


def main():
    if not os.path.isdir(ROOT):
        unreal.log_warning(f"No source art: {ROOT}")
        return
    for car in sorted(os.listdir(ROOT)):
        source, folder = os.path.join(ROOT, car), f"/Game/Cars/{car}"
        if not os.path.isdir(source):
            continue
        for entry in sorted(os.listdir(source)):
            stem, ext = os.path.splitext(entry)
            path = os.path.join(source, entry)
            if ext.lower() == ".fbx":
                options = unreal.FbxImportUI()
                options.set_editor_property("import_mesh", True)
                options.set_editor_property("import_as_skeletal", False)
                options.set_editor_property("import_materials", True)
                options.static_mesh_import_data.set_editor_property("combine_meshes", True)
                mesh = run(path, folder, f"SM_{car}_Body", options)
                nanite = mesh.get_editor_property("nanite_settings")
                nanite.set_editor_property("enabled", True)
                mesh.set_editor_property("nanite_settings", nanite)
                unreal.EditorAssetLibrary.save_loaded_asset(mesh)
            elif ext.lower() in (".png", ".tga", ".exr", ".jpg"):
                texture = run(path, folder, f"T_{car}_{stem}")
                texture.set_editor_property("lod_group", unreal.TextureGroup.TEXTUREGROUP_VEHICLE)
                texture.set_editor_property("max_texture_size", 8192)
                if stem.lower().endswith(("normal", "_n")):
                    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_NORMALMAP)
                    texture.set_editor_property("srgb", False)
                elif stem.lower().endswith(("orm", "roughness", "metallic", "ao")):
                    texture.set_editor_property("compression_settings", unreal.TextureCompressionSettings.TC_MASKS)
                    texture.set_editor_property("srgb", False)
                unreal.EditorAssetLibrary.save_loaded_asset(texture)
        unreal.log(f"Imported {car}")


main()
