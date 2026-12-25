# Модели машин

Три машины строятся скриптами. Готовые файлы весят сотни мегабайт, поэтому в git лежат только скрипты.

Нужен Python 3.13 и `pip install bpy numpy scipy pillow` (или Blender 5.3 с `scipy`). Из папки `SourceArt/blender`:

    python textures.py ../textures                  # карты 4K, около минуты
    python build.py m5f90 --export ../cars          # FBX по узлам
    python check_export.py ../cars/m5f90            # читает FBX обратно и сверяет
    python build.py m5f90 --render front,cockpit    # посмотреть в Blender
    python build.py m5f90 --rig row.txt             # строка для CarRig.inl

Машины: `m5f90`, `rs6c8`, `e63s`. С `--open` двери, капот и багажник открыты. Чтобы на рендере были текстуры, задайте `APEX_TEXTURES=../textures`.

Дальше `Scripts/Build.ps1` сам импортирует всё из `SourceArt/cars` и `SourceArt/textures`.

## Импорт в любой проект UE5

    Scripts/pack_import.sh SourceArt/cars SourceArt/textures ApexDrive_UE5_Import.zip

Собирает архив с отдельным проектом без C++ (`unreal/`): `IMPORT.bat` импортирует модели, создаёт материалы, чертежи `BP_<id>` и карту. FBX записаны в сантиметрах, место каждой детали — в `placement.json`. Подробности в `unreal/README.txt`.

Геометрия и текстуры посчитаны здесь, чужих моделей и изображений в них нет. Эмблемы и названия марок принадлежат их владельцам: для публичного релиза нужна лицензия.
