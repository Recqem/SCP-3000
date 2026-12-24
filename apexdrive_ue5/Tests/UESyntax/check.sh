#!/usr/bin/env bash
# Синтаксическая проверка слоя UE без движка: clang + рукописные заглушки. Не заменяет сборку в Unreal.
set -euo pipefail
cd "$(dirname "$0")"
export SRC=../../Source/ApexGame
export INC=$(mktemp -d); trap 'rm -rf "$INC"' EXIT
{ grep -rhoE '#include "[^"]+"' "$SRC" | sed -E 's/#include "(.*)"/\1/' | sort -u; } | while read -r h; do
	if [ ! -f "$SRC/Public/$h" ] && [ ! -f "../../Source/ApexCore/Public/$h" ]; then
		mkdir -p "$INC/$(dirname "$h")"; echo '#include "UEStub.h"' > "$INC/$h"
	fi
done
check_one() {
	local def=() # Super в движке создаёт UHT
	case "$2" in *ApexCar.cpp) def=(-DSuper=APawn);; *ApexWorld.cpp|*ApexSurface.cpp) def=(-DSuper=AActor);; esac
	clang++ -std=c++20 -fsyntax-only -Wall -Wextra -Wshadow-all -Werror -Wno-unused-parameter -Wno-unused-private-field \
		-Wno-mismatched-tags -Wno-undefined-internal -Wno-undefined-inline -Wno-unused-variable "${def[@]}" -DPLATFORM_ANDROID="$1" \
		-I. -I"$INC" -I"$SRC/Public" -I../../Source/ApexCore/Public "$2"
}
export -f check_one
for f in "$SRC"/Private/*.cpp; do printf '0 %s\n1 %s\n' "$f" "$f"; done | xargs -P "$(nproc)" -L1 bash -c 'check_one "$0" "$1"'
echo "UE syntax check: OK"
