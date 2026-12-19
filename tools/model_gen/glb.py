"""Минимальная запись glTF 2.0 в бинарный .glb без внешних библиотек.

Поддерживает: узлы с иерархией и трансформами, меши с несколькими примитивами,
материалы PBR (metallic-roughness), встроенные PNG-текстуры.
Открывается в Blender (File > Import > glTF 2.0) и в Godot без конвертации.
"""
import io
import json
import struct

import numpy as np
from PIL import Image

ARRAY_BUFFER = 34962
ELEMENT_ARRAY_BUFFER = 34963


class GlbBuilder:
    def __init__(self, generator="SCP-3000 model_gen"):
        self.doc = {
            "asset": {"version": "2.0", "generator": generator},
            "scene": 0,
            "scenes": [{"name": "Scene", "nodes": []}],
            "nodes": [],
            "meshes": [],
            "materials": [],
            "accessors": [],
            "bufferViews": [],
            "buffers": [],
            "images": [],
            "textures": [],
            "samplers": [],
        }
        self.bin = bytearray()

    # --- данные ---------------------------------------------------------
    def _view(self, data, target=None):
        while len(self.bin) % 4:
            self.bin.append(0)
        off = len(self.bin)
        self.bin.extend(data)
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None:
            v["target"] = target
        self.doc["bufferViews"].append(v)
        return len(self.doc["bufferViews"]) - 1

    def _accessor(self, arr, gltf_type, target, normalized=False, minmax=False):
        arr = np.ascontiguousarray(arr)
        comp = {
            np.dtype(np.float32): 5126,
            np.dtype(np.uint32): 5125,
            np.dtype(np.uint16): 5123,
            np.dtype(np.uint8): 5121,
        }[arr.dtype]
        view = self._view(arr.tobytes(), target)
        acc = {
            "bufferView": view,
            "componentType": comp,
            "count": int(arr.shape[0]),
            "type": gltf_type,
        }
        if normalized:
            acc["normalized"] = True
        if minmax:
            a2 = arr.reshape(arr.shape[0], -1)
            acc["min"] = [float(v) for v in a2.min(axis=0)]
            acc["max"] = [float(v) for v in a2.max(axis=0)]
        self.doc["accessors"].append(acc)
        return len(self.doc["accessors"]) - 1

    # --- материалы и текстуры --------------------------------------------
    def add_texture_png(self, rgb_uint8, name, repeat=True):
        """rgb_uint8: массив HxWx3 (строка 0 — верх картинки, как и v=0 в glTF)."""
        buf = io.BytesIO()
        Image.fromarray(rgb_uint8, "RGB").save(buf, format="PNG", compress_level=9)
        view = self._view(buf.getvalue())
        self.doc["images"].append({"name": name, "bufferView": view, "mimeType": "image/png"})
        wrap = 10497 if repeat else 33071
        self.doc["samplers"].append({"magFilter": 9729, "minFilter": 9987, "wrapS": wrap, "wrapT": wrap})
        self.doc["textures"].append({
            "name": name,
            "sampler": len(self.doc["samplers"]) - 1,
            "source": len(self.doc["images"]) - 1,
        })
        return len(self.doc["textures"]) - 1

    def add_material(self, name, base_color=(1, 1, 1, 1), roughness=0.5, metallic=0.0,
                     base_texture=None, emissive=None, double_sided=False):
        pbr = {
            "baseColorFactor": [float(c) for c in base_color],
            "metallicFactor": float(metallic),
            "roughnessFactor": float(roughness),
        }
        if base_texture is not None:
            pbr["baseColorTexture"] = {"index": base_texture}
        mat = {"name": name, "pbrMetallicRoughness": pbr, "doubleSided": bool(double_sided)}
        if emissive is not None:
            mat["emissiveFactor"] = [float(c) for c in emissive]
        self.doc["materials"].append(mat)
        return len(self.doc["materials"]) - 1

    # --- геометрия --------------------------------------------------------
    def add_mesh(self, name, primitives):
        """primitives: список словарей с ключами pos, nrm, uv (может быть None), idx, material."""
        prims = []
        for p in primitives:
            pos = np.asarray(p["pos"], dtype=np.float32)
            nrm = np.asarray(p["nrm"], dtype=np.float32)
            idx = np.asarray(p["idx"]).reshape(-1)
            attrs = {
                "POSITION": self._accessor(pos, "VEC3", ARRAY_BUFFER, minmax=True),
                "NORMAL": self._accessor(nrm, "VEC3", ARRAY_BUFFER),
            }
            if p.get("uv") is not None:
                attrs["TEXCOORD_0"] = self._accessor(np.asarray(p["uv"], dtype=np.float32), "VEC2", ARRAY_BUFFER)
            if p.get("joints") is not None:
                attrs["JOINTS_0"] = self._accessor(np.asarray(p["joints"], dtype=np.uint16), "VEC4", ARRAY_BUFFER)
                w = np.asarray(p["weights"], dtype=np.float32)
                w = w / w.sum(axis=1, keepdims=True)
                attrs["WEIGHTS_0"] = self._accessor(w.astype(np.float32), "VEC4", ARRAY_BUFFER)
            if pos.shape[0] < 65536:
                idx_arr = idx.astype(np.uint16)
            else:
                idx_arr = idx.astype(np.uint32)
            prim = {
                "attributes": attrs,
                "indices": self._accessor(idx_arr, "SCALAR", ELEMENT_ARRAY_BUFFER),
                "mode": 4,
            }
            if p.get("material") is not None:
                prim["material"] = p["material"]
            prims.append(prim)
        self.doc["meshes"].append({"name": name, "primitives": prims})
        return len(self.doc["meshes"]) - 1

    def add_skin(self, name, joints, inverse_bind, skeleton=None):
        """joints: индексы узлов-костей; inverse_bind: (N, 4, 4) — обратные матрицы привязки."""
        ibm = np.asarray(inverse_bind, dtype=np.float32)
        # glTF хранит матрицы по столбцам
        cols = np.ascontiguousarray(np.transpose(ibm, (0, 2, 1))).reshape(len(joints), 16)
        acc = self._accessor(cols, "MAT4", None)
        sk = {"name": name, "joints": list(joints), "inverseBindMatrices": acc}
        if skeleton is not None:
            sk["skeleton"] = skeleton
        self.doc.setdefault("skins", []).append(sk)
        return len(self.doc["skins"]) - 1

    def add_node(self, name, mesh=None, translation=None, rotation=None, scale=None,
                 children=None, root=False, extras=None, skin=None):
        node = {"name": name}
        if mesh is not None:
            node["mesh"] = mesh
        if skin is not None:
            node["skin"] = skin
        if translation is not None:
            node["translation"] = [float(v) for v in translation]
        if rotation is not None:
            node["rotation"] = [float(v) for v in rotation]  # кватернион x, y, z, w
        if scale is not None:
            node["scale"] = [float(v) for v in scale]
        if children:
            node["children"] = list(children)
        if extras:
            node["extras"] = extras
        self.doc["nodes"].append(node)
        i = len(self.doc["nodes"]) - 1
        if root:
            self.doc["scenes"][0]["nodes"].append(i)
        return i

    # --- запись -----------------------------------------------------------
    def write(self, path):
        while len(self.bin) % 4:
            self.bin.append(0)
        doc = {k: v for k, v in self.doc.items() if not (isinstance(v, list) and len(v) == 0)}
        doc["buffers"] = [{"byteLength": len(self.bin)}]
        js = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        while len(js) % 4:
            js += b" "
        total = 12 + 8 + len(js) + 8 + len(self.bin)
        with open(path, "wb") as f:
            f.write(struct.pack("<III", 0x46546C67, 2, total))
            f.write(struct.pack("<II", len(js), 0x4E4F534A))
            f.write(js)
            f.write(struct.pack("<II", len(self.bin), 0x004E4942))
            f.write(self.bin)
        return total


def quat_axis_angle(axis, angle):
    axis = np.asarray(axis, dtype=np.float64)
    axis = axis / np.linalg.norm(axis)
    s = np.sin(angle / 2.0)
    return [axis[0] * s, axis[1] * s, axis[2] * s, np.cos(angle / 2.0)]
