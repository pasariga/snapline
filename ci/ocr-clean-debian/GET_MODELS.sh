#!/bin/sh
# Legacy CI entry, preserving the optional positional destination.
set -eu
here=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
if [ -x /usr/bin/snapline-preview-ocr-models ]; then
  exec /usr/bin/snapline-preview-ocr-models both "${1:-${SNAPLINE_OCR_MODEL_DIR:-$HOME/.local/share/Snapline/ocr-4.1.0}}"
fi
exec "$here/../../linux/install-ocr-models.sh" both "${1:-${SNAPLINE_OCR_MODEL_DIR:-$HOME/.local/share/Snapline/ocr-4.1.0}}"
