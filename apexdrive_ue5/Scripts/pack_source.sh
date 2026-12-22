#!/usr/bin/env bash
# ApexDrive_UE5_Source.zip из последнего коммита, без Binaries/Intermediate/Saved.
set -euo pipefail
cd "$(dirname "$0")/.."
OUT=${1:-ApexDrive_UE5_Source.zip}
git archive --format=zip --prefix=ApexDrive/ -o "$OUT" HEAD .
echo "$OUT"
