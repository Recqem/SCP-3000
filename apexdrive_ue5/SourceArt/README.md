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

Геометрия и текстуры посчитаны здесь, чужих моделей и изображений в них нет. Эмблемы и названия марок принадлежат их владельцам: для публичного релиза нужна лицензия.
