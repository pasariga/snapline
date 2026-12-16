#!/usr/bin/env bash
# Use only synthetic temporary folders, never the live profiles.
set -euo pipefail
cd "$(dirname "$0")/.."
workspace=$(mktemp -d "$(pwd -P)/.snapline-isolation.XXXXXXXX")
trap 'rm -rf "$workspace"' EXIT
extra=()
if [[ $(uname -s) != Darwin ]] && command -v ld.lld >/dev/null; then
  extra+=(-use-ld=lld)
fi
swiftc -module-cache-path "$workspace/modules" -parse-as-library Sources/Snapline/AppChannel.swift \
  Sources/Snapline/ClipboardConsent.swift Tests/CheckIsolation.swift ${extra[@]+"${extra[@]}"} -o "$workspace/check"
"$workspace/check" "$workspace"
