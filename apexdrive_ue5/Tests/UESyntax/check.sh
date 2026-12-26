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
	case "$2" in *ApexCar.cpp) def=(-DSuper=APawn);; *ApexWorld.cpp|*ApexSurface.cpp|*ApexStage.cpp) def=(-DSuper=AActor);; esac
	clang++ -std=c++20 -fsyntax-only -Wall -Wextra -Wshadow-all -Werror -Wno-unused-parameter -Wno-unused-private-field \
		-Wno-mismatched-tags -Wno-undefined-internal -Wno-undefined-inline -Wno-unused-variable "${def[@]}" -DPLATFORM_ANDROID="$1" \
		-I. -I"$INC" -I"$SRC/Public" -I../../Source/ApexCore/Public "$2"
}
export -f check_one
for f in "$SRC"/Private/*.cpp; do printf '0 %s\n1 %s\n' "$f" "$f"; done | xargs -P "$(nproc)" -L1 bash -c 'check_one "$0" "$1"'

# Ядро так, как его собирает Unreal: UBT подставляет вместо APEXCORE_API слово DLLEXPORT, а определяет его CoreTypes.h.
CORE=../../Source/ApexCore; mkdir -p "$INC/obj" "$INC/core"
echo '#define DLLEXPORT __attribute__((visibility("default")))' > "$INC/core/CoreTypes.h"
export CORE; ls "$CORE"/Private/*.cpp | grep -v Module | xargs -P "$(nproc)" -I{} sh -c \
	'clang++ -std=c++20 -fPIC -fvisibility=hidden -Wshadow-all -Werror=shadow -DAPEXCORE_API=DLLEXPORT -I"$INC/core" -I"$CORE/Public" -c "$1" -o "$INC/obj/core_$(basename "$1").o"' _ {}
# Второй проход gcc: он видит перекрытие унаследованных полей (в UE это ошибка C4458), clang — нет. Заодно объектные файлы для проверки экспорта.
for f in "$SRC"/Private/*.cpp; do
	case "$f" in *ApexCar.cpp) s=-DSuper=APawn;; *ApexWorld.cpp|*ApexSurface.cpp|*ApexStage.cpp) s=-DSuper=AActor;; *) s=-DNoSuper;; esac
	printf '%s %s\n' "$s" "$f"
done | xargs -P "$(nproc)" -L1 sh -c 'g++ -std=c++20 -Wshadow -Werror=shadow "$0" -DPLATFORM_ANDROID=0 -I. -I"$INC" -I"$SRC/Public" -I"$CORE/Public" -c "$1" -o "$INC/obj/game_$(basename "$1").o"'
clang++ -shared "$INC"/obj/core_*.o -o "$INC/obj/core.so"
nm -DC --defined-only "$INC/obj/core.so" | cut -c20- | sort -u > "$INC/have"
nm -uC "$INC"/obj/game_*.o | sed -n 's/^ *U \(apex::.*\)/\1/p' | sort -u > "$INC/need"
lost=$(comm -23 "$INC/need" "$INC/have")
if [ -n "$lost" ]; then echo "Не экспортировано из ApexCore (нет APEXCORE_API):"; echo "$lost"; exit 1; fi
echo "UE syntax check: OK"
