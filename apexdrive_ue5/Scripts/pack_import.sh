#!/usr/bin/env bash
# Архив для импорта машин в Unreal: pack_import.sh <cars> <textures> <архив.zip> [<env: FBX и slice.json> <текстуры env>]
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/.." && pwd)
CARS=$(cd "$1" && pwd); TEX=$(cd "$2" && pwd); OUT=$(realpath -m "$3")
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
P="$TMP/ApexDriveCars"
cp -r "$ROOT/SourceArt/unreal" "$P"
cp "$ROOT"/Content/Python/{import_cars,import_env,create_materials,apex_hlsl,apex_env_hlsl}.py "$P/Content/Python/"
mkdir -p "$P/SourceArt/blender/env" "$P/SourceArt/textures"
cp "$ROOT"/SourceArt/blender/env/{__init__,envmats}.py "$P/SourceArt/blender/env/"
cp "$ROOT/SourceArt/blender/mats.py" "$P/SourceArt/blender/"
cp "$TEX"/T_*.png "$P/SourceArt/textures/"
for car in "$CARS"/*/; do
	id=$(basename "$car"); mkdir -p "$P/SourceArt/cars/$id"
	cp "$car"/*.fbx "$car/placement.json" "$P/SourceArt/cars/$id/"
done
if [ $# -ge 5 ]; then
	mkdir -p "$P/SourceArt/env/textures"
	cp "$4"/*.fbx "$4"/slice.json "$P/SourceArt/env/"
	cp "$5"/T_* "$P/SourceArt/env/textures/"
fi
rm -f "$OUT"; cd "$TMP"; zip -qr -1 "$OUT" ApexDriveCars
echo "$OUT"
