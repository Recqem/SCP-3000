"""Материалы окружения. Общий источник для Blender (env/preview.py) и Unreal (create_materials.py), поэтому без зависимостей.

слот: текстура T_<имя>_C/N/ORM, повторов на единицу развёртки, вид, оттенок (множитель цвета), прочее
"""
ENV = {
    "BarkOak": dict(tex="bark_brown_02", tile=1, kind="bark", tint=(.95, .88, .80)),
    "BarkBirch": dict(tex="bark_platanus", tile=1, kind="bark", tint=(1.25, 1.22, 1.15)),
    "Leaves": dict(tex="Leaves", tile=1, kind="leaf", tint=(1, 1, 1), rough=.55),
    "Turf": dict(color=(.125, .205, .035), dry=(.30, .23, .085), rough=.6, kind="turf"),
    "Stone": dict(tex="yellow_stone_wall", tile=1, kind="solid", tint=(.92, .86, .76)),
    "StoneDark": dict(tex="stacked_stone_wall", tile=1, kind="solid", tint=(1.55, 1.85, 2.1)),
    "Ashlar": dict(tex="rustic_stone_wall", tile=1, kind="solid", tint=(1.25, 1.12, .92)),
    "Slate": dict(tex="grey_roof_tiles_02", tile=1, kind="solid", tint=(.52, .50, .48)),
    "Plaster": dict(tex="white_plaster_02", tile=1, kind="solid", tint=(1.05, .98, .88)),
    "Wood": dict(tex="wood_planks_grey", tile=1, kind="solid", tint=(1.5, 1.38, 1.22)),
    "Trim": dict(color=(.62, .60, .55), rough=.55, kind="flat"),
    "Door": dict(color=(.035, .075, .06), rough=.35, kind="flat"),
    "Iron": dict(color=(.03, .03, .032), rough=.5, kind="flat"),
    "Pane": dict(color=(.015, .018, .02), rough=.04, kind="flat", glow=1),
    "Steel": dict(color=(.42, .43, .44), rough=.42, metal=.9, kind="flat"),
}
# сканы Poly Haven целиком: вид, части (меш игры -> узлы файла), оттенок, множитель размера
SCANS = {
    "shrub_02": dict(kind="mask", parts={"Bush_2": ["_c"], "Bush_3": ["_b"]}, tint=(1.05, .82, .42)),
    "fern_02": dict(kind="mask", parts={"Fern_0": ["_a"], "Fern_1": ["_b"], "Fern_2": ["_c"], "Fern_3": ["_d"]}, tint=(1.35, .80, .34)),
    "grass_medium_02": dict(kind="mask", parts={"Grass_3": ["_d"], "Grass_4": ["_e"]}, tint=(1.0, .95, .62)),
    "rock_moss_set_01": dict(kind="solid", parts={f"Rock_{i}": [f"rock0{i + 1}"] for i in range(6)}, tint=(1, 1, 1)),
    "rock_moss_set_02": dict(kind="solid", parts={f"Stone_{i}": [f"rock{i + 7:02d}"] for i in range(7)}, tint=(1, 1, 1)),
    "dead_tree_trunk": dict(kind="solid", parts={"Log_0": ["trunk"]}, tint=(1, 1, 1)),
    "tree_stump_01": dict(kind="solid", parts={"Log_1": ["stump_01"]}, tint=(1, 1, 1)),
}
# слои земли: текстура и размер плитки, м
GROUND = {"Grass": ("leafy_grass", 2.6), "Leaves": ("forest_leaves_02", 2.4), "Gravel": ("gravel_floor_02", 1.7), "Rock": ("rock_face_03", 5.0), "Paving": ("concrete_pavement", 3.0)}
ROAD = {"A": ("asphalt_02", 2.2), "B": ("worn_asphalt", 2.4), "G": ("gravel_floor_02", 1.7)}
MASK = 12.0  # м, размер T_RoadMask
