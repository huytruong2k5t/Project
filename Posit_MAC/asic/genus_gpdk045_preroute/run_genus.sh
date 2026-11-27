#!/usr/bin/env bash
set -euo pipefail

if [[ $# != 1 ]]; then
    echo "Usage: bash run_genus.sh {nf|f|quire|all}" >&2
    exit 2
fi
case "$1" in
    nf|f|quire) variants=("$1") ;;
    all) variants=(nf f quire) ;;
    *) echo "Unknown variant: $1" >&2; exit 2 ;;
esac

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
genus_bin=${GENUS_BIN:-genus}
if ! command -v "$genus_bin" >/dev/null; then
    echo "Genus not found. Load the server's Cadence environment or set GENUS_BIN." >&2
    exit 1
fi

for variant in "${variants[@]}"; do
    "$genus_bin" -batch -no_gui -abort_on_error -f "$root/scripts/genus_$variant.tcl"
done
