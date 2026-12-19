# SCP-3000 — модели

Свой дизайн по описанию из статьи SCP-3000: гигантская мурена, голова около 2,5 м, тело до 10 м в диаметре. По форме ориентир — настоящие гигантские мурены. Кожа болотно-зелёная, как у зелёной мурены. Глаза белые, в активной форме светятся. Единицы — метры, ось +Y вверх, морда смотрит в +Z (в Godot это «перед» модели, `Vector3.MODEL_FRONT`).

Модели доведены в Blender 5.3.1: рельеф кожи (поры, морщины, складки) запечён в карту нормалей, мягкие тени — в цвет. Исходник — `source/scp3000.blend`, все текстуры упакованы внутрь.

![Голова в воде, рендер Cycles](../../../docs/previews/scp3000_head.jpg)
![Активная форма: глаза светятся](../../../docs/previews/scp3000_head_active.jpg)
![Виток на дне, рендер Cycles](../../../docs/previews/scp3000_coil.jpg)
![Тело целиком](../../../docs/previews/scp3000_body_coil.jpg)

## Файлы

| Файл | Что внутри | Треугольники |
|---|---|---|
| `scp3000_head.glb` | Голова: узлы `Skull`, `Jaw`, `Eyes`. Цвет и карта нормалей по 1024 px | ~5,8 тыс. |
| `scp3000_body.glb` | Тело на 100 м за головой, скелет из 21 кости (`Bone_00`…`Bone_20`, шаг 5 м). Текстура 512×2048, повторяется вдоль тела | ~3,8 тыс. |
| `scp3000_coil.glb` | Виток тела для каньона: дуга 150° радиусом 22 м, концы уходят в грунт. Ил, бактериальные маты, выходы Y-909. Цвет и карта нормалей | ~1,8 тыс. |

Бюджеты — из `CLAUDE.md`. LOD Godot строит сам при импорте.

## В Godot 4.8

Файлы импортируются как есть. Перетащите `.glb` в сцену.

**Челюсть.** Узел `Jaw` вращается вокруг своей оси X: шарнир уже стоит в углу пасти. По умолчанию пасть приоткрыта на 0,3 рад. Мурены всё время медленно открывают и закрывают пасть, это хорошо пугает:

```gdscript
@onready var jaw: Node3D = $scp3000_head/SCP3000_Head/Jaw

func _process(_delta: float) -> void:
	var t := Time.get_ticks_msec() / 1000.0
	jaw.rotation.x = 0.12 + 0.2 * (0.5 + 0.5 * sin(t * 1.1))
```

Путь к узлу зависит от того, как модель вставлена в сцену; проверьте его в дереве сцены.

**Глаза.** У `Eyes` отдельный материал `SCP3000_Eye`: белый, влажный и слабо светится сам, поэтому глаза видно даже в полной темноте. В активной форме свечение усиливается, а у глаз загораются два источника света, которые подсвечивают морду. Глаза стоят в точках (±0,45; 0,40; 1,80) от начала модели:

```gdscript
@onready var eyes: MeshInstance3D = $scp3000_head.find_child("Eyes")
var glows: Array[OmniLight3D] = []

func _ready() -> void:
	# свой экземпляр материала, чтобы не менять глаза у других копий
	eyes.set_surface_override_material(0, eyes.get_active_material(0).duplicate())
	for side in [1.0, -1.0]:
		var glow := OmniLight3D.new()
		glow.light_color = Color(0.92, 0.96, 1.0)
		glow.omni_range = 2.5
		glow.light_energy = 0.0
		glow.position = Vector3(0.65 * side, 0.42, 1.85)  # у глаза, снаружи
		$scp3000_head.add_child(glow)
		glows.append(glow)

func set_active(active: bool) -> void:
	var mat := eyes.get_surface_override_material(0) as StandardMaterial3D
	mat.emission = Color.WHITE
	var tw := create_tween().set_parallel()
	tw.tween_property(mat, "emission_energy_multiplier", 8.0 if active else 0.3, 0.6)
	for glow in glows:
		tw.tween_property(glow, "light_energy", 2.0 if active else 0.0, 0.6)
```

**Тело.** `Skeleton3D` с костями через 5 м. Первая кость стоит у шеи, голову ставьте так, чтобы шея совпала с `Bone_00`. Изгиб — поворотами костей (`set_bone_pose_rotation`), например «змейкой» за головой: каждая кость повторяет путь предыдущей. Как именно существо движется — решают механики.

## В Blender

Откройте `source/scp3000.blend` (Blender 5.3 и новее). В материалах кожи остались выключенные узлы процедурного рельефа (помечены `scp_proc`): их можно подправить и запечь карту нормалей заново.

После правок экспортируйте объекты в `.glb` (File → Export → glTF 2.0, включите Tangents), тогда Godot подхватит изменения. Папка `source/` помечена `.gdignore`: Godot не пытается импортировать `.blend`.

## Как пересобрать

Два шага: форма и цвет собираются кодом, затем Blender добавляет рельеф и экспортирует итоговые файлы.

```
python3 tools/model_gen/scp3000_models.py
blender -b --factory-startup --python tools/model_gen/blender_finish.py
```

Первый шаг — Python 3 с numpy, scipy и Pillow. Форма головы задаётся профилями в начале файла (`fT`, `fW`, `fB` — высота, ширина и низ вдоль оси), рисунок кожи — функциями `skin_color` и `body_skin`. Второй шаг запекает рельеф и сохраняет `source/scp3000.blend`.

Рендер для проверки (Cycles, с мутной водой):

```
blender -b --python tools/model_gen/blender_render.py -- head head.png --volume
blender -b --python tools/model_gen/blender_render.py -- head head_active.png --volume --active
blender -b --python tools/model_gen/blender_render.py -- coil coil.png --volume
```

## Лицензия

Существо основано на статье «SCP-3000 — Anantashesha» (авторы A Random Day, djkaktus и Joreth, https://scp-wiki.wikidot.com/scp-3000), лицензия CC BY-SA 3.0. Авторов статьи нужно указать в титрах игры.
