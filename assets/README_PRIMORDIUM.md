# PRIMORDIUM_ASSETS_V1 — инструкция по интеграции (Godot 4)

Скопировать папку `assets/` в корень проекта (`res://assets/`): сцены `.tscn` ссылаются на эти пути. GLB, метры, Y вверх, вперёд = **−Z**.
Проверено в Godot 4.6.1 (импорт и рендер OpenGL Compatibility, программная отрисовка). **На реальном OPPO A38 не проверялось.**

Быстрый просмотр: `environments/mine/demo_mine_tunnel_pc.tscn` и `demo_mine_tunnel_android.tscn` (туннель, пропы, монстр, руки на камере).

## Что подключать
- Везде брать `.tscn`, а не `.glb`: в сцене уже настроены LOD (`scripts/lod_group.gd`). `pc` — текстуры 2048, `android` — 1024.
- Для 3D-текстур в импорте включить **VRAM Compressed** (Android: ETC2/ASTC, в Project Settings → Rendering → Textures). Без сжатия демо-сцена занимает 635 МБ (PC) и 163 МБ (Android) видеопамяти.
- На Android держать 1–2 источника света без теней рядом с игроком. Демо Android: около 102 тыс. треугольников и 172 вызова отрисовки в кадре.
- Демо ПК: тени дают только фонарь игрока и первая лампа, до 840 тыс. треугольников и 1450 вызовов отрисовки в кадре. Каждая лампа с тенями заметно добавляет нагрузку.

## Монстр: `monsters/amphibian_miner/amphibian_miner_{pc,android}.tscn`
CharacterBody3D, 95 костей. Клипы: Idle, Walk, Crawl, Run, Attack, Listen, Investigate, Scream, Bite, Climb, Stun. Смещения корня нет: двигать тело кодом. Скорость шага, моменты удара и крика — в `animations/amphibian_miner/clips.json`.

## Руки: `player/arms/player_arms_{pc,android}.tscn`
Дочерним узлом к `Camera3D`, трансформация нулевая, `near` камеры ≈ 0.03, FOV около 75. Скрипт `scripts/player_arms.gd`: `play("Grab")`, свойства `lod` (0–2) и `flashlight_in_hand`.

| Клип | Назначение |
|---|---|
| Idle / IdleEmpty | покой с фонарём / без фонаря (цикл) |
| Walk, Run | покачивание при ходьбе и беге (цикл) |
| Grab | схватить: касание 0.54 с |
| PickUp | подобрать предмет: касание 0.74 с |
| OpenDoor | взять ручку 0.52, нажать 0.60–0.80, тянуть 0.88–1.45, отпустить 1.50 |
| TurnValveEnter → TurnValve → TurnValveExit | вентиль двумя руками; цикл TurnValve = 70° за 1.4 с, колесо крутить с 0.14 по 0.84 с |
| FlashlightToggle / Draw / Stow | щелчок 0.10 с / достать / убрать |
| CheckWatch | посмотреть на часы, читаемо 0.45–1.7 с |

- Взятый предмет крепить к `ItemSocket/Item`. Свет фонаря — `FlashlightSocket/Flashlight/Beam`.
- TurnValve рассчитан на `valve_wheel` (радиус обода 0.13 м): центр обода в пространстве камеры (0, −0.135, −0.515), ось колеса смотрит на камеру.
- Стрелки часов: узлы `HandHour`, `HandMinute`, `HandSecond`, по часовой = отрицательный поворот вокруг локальной Y. При нуле — 12:00.
- Тайминги: `animations/player_arms/clips.json`.

## Подвижные части
Каждая деталь — отдельный узел с точкой вращения на оси. `environments/mine/props_manifest.json` хранит для каждой: путь узла внутри `Model/`, локальную ось `axis`, пределы `limits_deg`, для кнопок `press_axis` и ход `travel_m`. Поворот задавать как `node.basis = rest_basis * Basis(axis, angle)`, где `rest_basis` — исходный `basis` узла.
```gdscript
var leaf: Node3D = $DoorBlast/Model/DoorBlast/Leaf
var rest := leaf.basis
leaf.basis = rest * Basis(Vector3.UP, deg_to_rad(90)) # ось и предел взять из манифеста
```
Коллизии — выпуклые блоки `StaticBody3D`, вложены в подвижные узлы и движутся вместе с ними. Для лифта и вагонетки, которые возят игрока, заменить на `AnimatableBody3D`.
Лампы: `light_offset` в манифесте; свечение включать на материале узла `Bulb` / `Tube1` / `Tube2`.

## Карахыт
Физической модели намеренно нет.

## Происхождение и лицензии
Модели, скелеты и анимации созданы специально для проекта. Чужие модели не использованы.
- Кожа монстра: детали взяты с фотографии живого скрытожаберника (*Cryptobranchus alleganiensis*), автор Evan M. Raskin, iNaturalist, **CC BY 4.0**. **Авторство обязательно указать в титрах игры** (готовый текст в `CREDITS.md`).
- Порода, дерево, ржавчина, краска: на основе фототекстур Poly Haven, CC0, указывать не обязательно.
- Остальные текстуры (сталь, резина, таблички, одежда и снаряжение монстра, руки) процедурные.

## Список моделей (размер X × Y × Z, м; треугольники LOD0 / LOD1 / LOD2)
| Файл | Размер | Треугольники | Подвижные узлы |
|---|---|---|---|
| `environments/mine/{pc,android}/rail_broken` | 1.15 × 0.51 × 1.99 | 1456 / 416 / 228 | — |
| `environments/mine/{pc,android}/rail_curve_30deg` | 1.46 × 0.21 × 2.18 | 4340 / 988 / 420 | — |
| `environments/mine/{pc,android}/rail_straight_2m` | 1.07 × 0.21 × 2.00 | 2096 / 272 / 120 | — |
| `environments/mine/{pc,android}/rock_large_a` | 1.30 × 0.91 × 1.07 | 5120 / 1280 / 320 | — |
| `environments/mine/{pc,android}/rock_large_b` | 1.06 × 1.26 × 1.34 | 5120 / 1280 / 320 | — |
| `environments/mine/{pc,android}/rock_medium_a` | 0.59 × 0.37 × 0.50 | 1280 / 320 / 80 | — |
| `environments/mine/{pc,android}/rock_medium_b` | 0.46 × 0.42 × 0.65 | 1280 / 320 / 80 | — |
| `environments/mine/{pc,android}/rock_rubble` | 1.90 × 0.74 × 1.67 | 8320 / 1200 / 160 | — |
| `environments/mine/{pc,android}/rock_small` | 0.24 × 0.14 × 0.20 | 320 / 80 / 20 | — |
| `environments/mine/{pc,android}/timber_broken` | 1.91 × 1.05 × 0.94 | 1516 / 860 / 124 | — |
| `environments/mine/{pc,android}/timber_frame` | 2.62 × 2.37 × 0.30 | 1644 / 872 / 222 | — |
| `environments/mine/{pc,android}/timber_lagging_1m` | 2.37 × 2.36 × 1.05 | 1056 / 1056 / 288 | — |
| `environments/mine/{pc,android}/timber_prop` | 0.42 × 2.29 × 0.26 | 640 / 384 / 86 | — |
| `environments/mine/{pc,android}/tunnel_collapse` | 2.77 × 2.93 × 2.40 | 31336 / 1788 / 862 | — |
| `environments/mine/{pc,android}/tunnel_segment_4m_a` | 3.52 × 2.82 × 4.00 | 4896 / 1520 / 380 | — |
| `environments/mine/{pc,android}/tunnel_segment_4m_b` | 3.53 × 2.81 × 4.00 | 4896 / 1520 / 380 | — |
| `props/{pc,android}/barrel` | 0.59 × 0.88 × 0.58 | 1136 / 680 / 360 | — |
| `props/{pc,android}/cable_bundle_3m` | 0.17 × 0.25 × 3.04 | 2572 / 1116 / 408 | — |
| `props/{pc,android}/cable_coil` | 0.97 × 0.11 × 0.69 | 3024 / 1248 / 370 | — |
| `props/{pc,android}/cable_torn_hanging` | 0.12 × 1.38 × 0.12 | 776 / 320 / 72 | — |
| `props/{pc,android}/chain_hanging_1_5m` | 0.11 × 1.73 × 0.09 | 7304 / 3680 / 1832 | ChainSegment1, ChainSegment2, ChainSegment3, Hook |
| `props/{pc,android}/chain_pile` | 0.50 × 0.13 × 0.44 | 15456 / 4680 / 900 | — |
| `props/{pc,android}/crate_explosives` | 0.68 × 0.29 × 0.43 | 1938 / 1002 / 342 | Lid |
| `props/{pc,android}/crate_large` | 0.81 × 0.79 × 0.82 | 3466 / 1674 / 410 | — |
| `props/{pc,android}/door_service` | 0.99 × 2.02 × 0.18 | 786 / 710 / 176 | Leaf, Handle |
| `props/{pc,android}/lamp_bulkhead_cage` | 0.34 × 0.22 × 0.18 | 2306 / 1198 / 704 | — |
| `props/{pc,android}/lamp_floor_work` | 0.47 × 0.43 × 0.40 | 1016 / 686 / 344 | Head |
| `props/{pc,android}/lamp_fluorescent` | 0.18 × 0.14 × 1.30 | 1104 / 880 / 168 | — |
| `props/{pc,android}/locker_double` | 0.82 × 1.93 × 0.53 | 1896 / 1720 / 400 | Door1, Door2 |
| `props/{pc,android}/loudspeaker` | 0.32 × 0.32 × 0.37 | 756 / 468 / 270 | — |
| `props/{pc,android}/pipe_broken_1m` | 0.21 × 0.21 × 1.06 | 2572 / 368 / 180 | — |
| `props/{pc,android}/pipe_elbow` | 0.37 × 0.21 × 0.37 | 5252 / 868 / 420 | — |
| `props/{pc,android}/pipe_straight_2m` | 0.21 × 0.21 × 2.02 | 4916 / 644 / 268 | — |
| `props/{pc,android}/pipe_tee` | 0.37 × 0.21 × 0.52 | 6712 / 740 / 386 | — |
| `props/{pc,android}/radio_receiver` | 0.48 × 0.80 × 0.23 | 1134 / 868 / 358 | KnobVolume, KnobTuning, TuningNeedle |
| `props/{pc,android}/radiometer` | 0.35 × 0.29 × 0.63 | 1472 / 855 / 363 | Needle, Selector |
| `props/{pc,android}/shelf_metal` | 1.08 × 1.90 × 0.48 | 696 / 696 / 248 | — |
| `props/{pc,android}/telephone_mine` | 0.34 × 0.66 × 0.20 | 3688 / 1342 / 422 | Dial, Crank |
| `machinery/{pc,android}/control_console` | 1.33 × 1.30 × 0.65 | 2268 / 1424 / 868 | LeverHoist, LeverBrake, ButtonSignal, ButtonDown, ButtonUp, ButtonEmergency |
| `machinery/{pc,android}/door_blast` | 1.36 × 2.22 × 0.41 | 6052 / 1896 / 760 | Leaf, Wheel, Dog1, Dog2, Dog3 |
| `machinery/{pc,android}/electrical_panel` | 0.71 × 1.65 × 0.33 | 4464 / 3186 / 868 | Breaker1, Breaker2, Breaker3, Door |
| `machinery/{pc,android}/gas_analyzer` | 0.30 × 0.74 × 0.14 | 1644 / 1054 / 629 | Needle1, Needle2, KnobZero, KnobRange |
| `machinery/{pc,android}/generator` | 0.70 × 1.33 × 2.30 | 8740 / 4522 / 1474 | Fan, Throttle, ButtonStart, ButtonStop |
| `machinery/{pc,android}/lift_cage` | 1.72 × 3.86 × 2.05 | 7250 / 5362 / 1892 | GateFront_L, GateFront_R, GateRear_L, GateRear_R, ControlLever |
| `machinery/{pc,android}/minecart` | 0.89 × 1.02 × 1.91 | 10712 / 4312 / 1786 | Axle_Front, Axle_Rear, Coupler_Front, Coupler_Rear |
| `machinery/{pc,android}/oscilloscope` | 0.26 × 0.40 × 0.49 | 2180 / 1153 / 603 | Knob1, Knob2, Knob3, Knob4, Knob5, Knob6, Knob7 |
| `machinery/{pc,android}/pump` | 0.58 × 0.68 × 1.28 | 9326 / 3310 / 1005 | Coupling, Needle |
| `machinery/{pc,android}/switchboard` | 1.62 × 2.45 × 0.62 | 3756 / 2808 / 1246 | KnifeSwitch1, KnifeSwitch2, ButtonStart, ButtonStop, Needle |
| `machinery/{pc,android}/valve_lever` | 0.20 × 0.27 × 0.43 | 4748 / 644 / 332 | Lever |
| `machinery/{pc,android}/valve_wheel` | 0.28 × 0.51 × 0.37 | 6470 / 1346 / 694 | Wheel |
| `machinery/{pc,android}/valve_wheel_large` | 0.51 × 0.93 × 0.55 | 8736 / 1497 / 783 | Wheel |
| `player/arms/{pc,android}/flashlight` | 0.08 × 0.23 × 0.13 | 7776 / 4068 / 598 | Switch |
| `player/arms/{pc,android}/wristwatch` | 0.05 × 0.14 × 0.13 | 3428 / 1183 / 658 | HandHour, HandMinute, HandSecond, Bezel |
