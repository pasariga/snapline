#!/bin/sh
# Optional, user-invoked provisioning. The app never calls this script.
set -eu
umask 077
selection=${1:-both}
dest=${2:-${SNAPLINE_OCR_MODEL_DIR:-$HOME/.local/share/Snapline/ocr-4.1.0}}
case "$selection" in
 eng|chi_sim) names="$selection";;
 both) names="eng chi_sim";;
 *) echo "Usage: $0 [eng|chi_sim|both] [model-directory]" >&2; exit 2;;
esac
mkdir -p -- "$dest"
tmp=$(mktemp -d -- "$dest/.ocr-stage.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
trap 'exit 1' HUP INT TERM
fetch() {
 if [ -n "${SNAPLINE_OCR_OFFLINE_SOURCE:-}" ]; then
   cp -- "$SNAPLINE_OCR_OFFLINE_SOURCE/$1" "$tmp/$1"
 else
   curl -fsSL --proto '=https' --retry 2 --max-time 120 "https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/4.1.0/$1" -o "$tmp/$1"
 fi
 printf '%s  %s\n' "$2" "$1" | (cd "$tmp" && sha256sum -c -)
}
for name in $names; do
 case "$name" in
 eng) sha=7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2;;
 chi_sim) sha=a5fcb6f0db1e1d6d8522f39db4e848f05984669172e584e8d76b6b3141e1f730;;
 esac
 fetch "$name.traineddata" "$sha"
done
fetch LICENSE cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30
for name in $names; do mv -fT -- "$tmp/$name.traineddata" "$dest/$name.traineddata"; done
mv -fT -- "$tmp/LICENSE" "$dest/LICENSE"
printf 'Installed %s in %s\n' "$selection" "$dest"
