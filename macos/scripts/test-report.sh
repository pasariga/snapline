#!/usr/bin/env bash
# Runs the production composer model/file writer on Linux or macOS. On a Mac
# also exercise the ImageIO conversion path with local generated fixtures.
set -euo pipefail
cd "$(dirname "$0")/.."
workspace=$(mktemp -d)
trap 'rm -rf "$workspace"' EXIT
extra=()
if [[ $(uname -s) == Darwin ]]; then
  extra+=(Sources/Snapline/ReportImage.swift)
elif command -v ld.lld >/dev/null; then
  extra+=(-use-ld=lld)
fi
swiftc -module-cache-path "$workspace/modules" Sources/Snapline/Report.swift Tests/main.swift \
  ${extra[@]+"${extra[@]}"} -o "$workspace/test"
python3 Tests/verify-report.py "$workspace/test" "$workspace"
