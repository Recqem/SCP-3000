# Модели машин

30 машин строятся скриптами. Готовые файлы весят около 2,5 ГБ, поэтому в git лежат только скрипты.

Нужен Python 3.13 и `pip install bpy numpy scipy pillow` (или Blender 5.3 с `scipy`). Из папки `SourceArt/blender`:

    python textures.py ../textures                  # карты 4K, около минуты
    python build.py m5f90 --export ../cars          # FBX по узлам
    python check_export.py ../cars/m5f90            # читает FBX обратно и сверяет
    python build.py m5f90 --render front,cockpit    # посмотреть в Blender
    python build.py m5f90 --rig row.txt             # строка для CarRig.inl

Машина — файл в `blender/cars`, имя файла и есть `<id>`. `m5f90`, `rs6c8` и `e63s` описаны кодом, остальные — таблицей чисел для `kit.py`: линии кузова, контуры фар, решёток и окон, мотор и стиль салона из `styles.py`. Если деталь салона или мотора проткнула кузов, сборка печатает строку `OUTSIDE`. Одна машина собирается около минуты. `lp610` и `viper` нужны только для картинок загрузки: в каталоге игры их нет, в `SourceArt/cars` не кладите.

С `--open` двери, капот и багажник открыты. Чтобы на рендере были текстуры, задайте `APEX_TEXTURES=../textures`.

Дальше `Scripts/Build.ps1` сам импортирует всё из `SourceArt/cars` и `SourceArt/textures`.

## Окружение

    python env/leafmap.py <leaves_diff> <leaves_nor_gl> ../env/made  # атлас листьев из скана island_tree_01
    python env/masks.py ../env/made                         # трещины и заплаты дороги
    python env/textures_env.py ../env/textures ../env/made  # сканы Poly Haven и свои карты
    python env/build_env.py ../env/made <сканы> ../env      # FBX деревьев, домов, камней и остального
    python env/traffic.py ../cars/m5f90 ../env              # машина трафика
    python env/check_env.py ../env                          # читает FBX обратно и сверяет

`<сканы>` — папка с моделями Poly Haven в glTF 1K, по папке на модель. Нужны `shrub_02`, `fern_02`, `grass_medium_02`, `rock_moss_set_01`, `rock_moss_set_02`, `dead_tree_trunk`, `tree_stump_01`.

Посмотреть кусок карты в Blender: `Tests/dump_slice link_c 570 110 slice.json`, затем `env/scene.py`. `env/slice_fbx.py` делает из того же куска дорогу для карты `ApexAutumnRoad`.

Сканы и текстуры Poly Haven — лицензия CC0, упоминать авторов не обязательно: polyhaven.com. Деревья, трава, дома, стены и атлас листьев сделаны здесь.

## Импорт в любой проект UE5

    Scripts/pack_import.sh SourceArt/cars SourceArt/textures ApexDrive_UE5_Import.zip SourceArt/env SourceArt/env/textures

Собирает архив с отдельным проектом без C++ (`unreal/`): `IMPORT.bat` импортирует модели, создаёт материалы, чертежи `BP_<id>` и карту. FBX записаны в сантиметрах, место каждой детали — в `placement.json`. Подробности в `unreal/README.txt`.

Геометрия и текстуры машин посчитаны здесь, чужих моделей и изображений в них нет. Эмблемы и названия марок принадлежат их владельцам: для публичного релиза нужна лицензия.
