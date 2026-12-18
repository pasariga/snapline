#!/bin/bash
set -Eeuo pipefail
cd "$(dirname "$0")"
engine=${CONTAINER_ENGINE:-docker}
image=${SNAPLINE_GATE_IMAGE:-snapline-ocr-clean-debian:ci}
base=${DEBIAN_BASE:-debian:13-slim}
out=$(realpath -m "${1:-./run-output}")
if test -d "$out" && test -n "$(ls -A "$out")"; then
    echo 'Use an empty output directory; no evidence will be overwritten.' >&2
    exit 2
fi
build=("$engine" build --build-arg "DEBIAN_BASE=$base" -t "$image" .)
run=("$engine" run --rm --network none --cap-drop ALL --security-opt no-new-privileges --read-only
     --tmpfs /tmp:size=512m,mode=1777 --user "$(id -u):$(id -g)"
     --mount "type=bind,src=$out,dst=/out" "$image")
if test "${2:-}" = '--dry-run'; then
    printf '%q ' "${build[@]}";printf '\n'
    printf '%q ' "${run[@]}";printf '\n'
    exit
fi
mkdir -p "$out"
"${build[@]}"
"$engine" image inspect "$image" > "$out/container-image.json"
"${run[@]}"
