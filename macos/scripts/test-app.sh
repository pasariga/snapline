#!/usr/bin/env bash
# Render actual shelf widgets from an ad hoc preview using only generated art.
# This is not a test of global shortcuts, monitors, clipboard, or actual capture.
set -euo pipefail
if [[ $(uname -s) != Darwin || $# != 1 ]]; then
  echo "Run on macOS with one Snapline Preview.app bundle path." >&2
  exit 2
fi
app=$(cd "$1" && pwd -P)
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$app/Contents/Info.plist")" = app.snapline.Snapline.preview
codesign --verify --strict "$app"
cd "$(dirname "$0")/.."
work=$(mktemp -d "$(pwd -P)/.snapline-ui.XXXXXXXX")
trap 'rm -rf "$work"' EXIT
swiftc -module-cache-path "$work/modules" Tests/CheckShelf.swift -o "$work/check"
python3 - "$app/Contents/MacOS/Snapline" "$work" <<'PY'
import struct
import subprocess
import sys
import zlib
from pathlib import Path


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data)))


def picture(color, width, height):
    # A small non-personal card with a distinctive colored interior.
    scanline = b"\x00" + bytes(color) * width
    stripe = b"\x00" + bytes((240, 240, 240)) * width
    rows = stripe * 12 + scanline * (height - 24) + stripe * 12
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


exe, folder = sys.argv[1], Path(sys.argv[2])
inputs = []
for channel, dims in enumerate(((480, 270), (320, 480), (400, 400))):
    color = [32, 32, 32]
    color[channel] = 234
    path = folder / f"card-{channel}.png"
    path.write_bytes(picture(color, *dims))
    inputs.append(path)
output = folder / "shelf.png"
subprocess.run([exe, "--snapshot", output, *inputs], timeout=45, check=True)
subprocess.run([folder / "check", output], timeout=20, check=True)
PY
