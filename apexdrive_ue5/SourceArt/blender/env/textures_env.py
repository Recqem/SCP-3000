"""Собирает папку текстур окружения: сканы Poly Haven (CC0) и карты, посчитанные здесь.

textures_env.py <куда> [папка T_Leaves и T_RoadMask]. Скачивает с api.polyhaven.com; уже скачанное не трогает.
"""
import io
import json
import os
import shutil
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env.envmats import ENV, GROUND, ROAD, SCANS  # noqa: E402

out = sys.argv[1]
made = sys.argv[2] if len(sys.argv) > 2 else None
MAPS = {"Diffuse": "C", "nor_dx": "N", "arm": "ORM"}
BIG = {"asphalt_02", "leafy_grass", "forest_leaves_02", "bark_brown_02"}  # то, что видно вплотную, — 4K
HOSTS = ("https://api.polyhaven.com/", "https://dl.polyhaven.org/")


def get(url):
    if not url.startswith(HOSTS):
        raise RuntimeError(f"чужой адрес {url}")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "asset-fetch/1.0"}), timeout=100) as r:
        return r.read()


def image(entry, res):
    e = entry.get(res) or entry["2k"]
    return get((e.get("jpg") or e["png"])["url"])


def fetch(name):
    paths = {k: os.path.join(out, f"T_{name}_{k}.jpg") for k in MAPS.values()}
    if name in SCANS and SCANS[name]["kind"] == "mask":
        paths["C"] = paths["C"][:-3] + "png"
    if all(os.path.exists(p) for p in paths.values()):
        return
    files = json.loads(get(f"https://api.polyhaven.com/files/{name}"))
    res = "4k" if name in BIG else "2k"
    low = {k.lower(): v for k, v in files.items()}
    for source, kind in MAPS.items():
        if source.lower() in low:
            data = image(low[source.lower()], res)
        else:  # у части сканов нет общей карты ORM, только шероховатость
            rough = Image.open(io.BytesIO(image(low["rough"], res))).convert("L")
            white, black = Image.new("L", rough.size, 255), Image.new("L", rough.size, 0)
            b = io.BytesIO()
            Image.merge("RGB", (white, rough, black)).save(b, "JPEG", quality=93)
            data = b.getvalue()
        if kind == "C" and paths["C"].endswith("png"):
            c = Image.open(io.BytesIO(data)).convert("RGB")
            c.putalpha(Image.open(io.BytesIO(image(low["alpha"], res))).convert("L").resize(c.size))
            c.save(paths["C"])
        else:
            with open(paths[kind], "wb") as f:
                f.write(data)


os.makedirs(out, exist_ok=True)
names = {e["tex"] for e in ENV.values() if "tex" in e and e["tex"] != "Leaves"} | {t for t, _ in GROUND.values()} | {t for t, _ in ROAD.values()} | set(SCANS)
with ThreadPoolExecutor(6) as pool:
    list(pool.map(fetch, sorted(names)))
if made:
    for n in ("T_Leaves_C", "T_Leaves_N", "T_RoadMask_C", "T_RoadMask_N"):
        shutil.copy(os.path.join(made, n + ".png"), out)
print(len(os.listdir(out)), "файлов")
