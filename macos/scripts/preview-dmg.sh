#!/usr/bin/env bash
# Local test package. No Developer ID, signing service, upload or store action.
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Darwin ]]; then echo "Requires macOS" >&2; exit 2; fi
export SNAPLINE_PREVIEW=1
export VERSION="${VERSION:-1.7.0}"
NUMBER="${PREVIEW_NUMBER:-1}"
if ! [[ "$VERSION" =~ ^[0-9]+[.][0-9]+[.][0-9]+$ && "$NUMBER" =~ ^[1-9][0-9]*$ ]]; then
  echo 'Expected numeric VERSION=x.y.z and a positive PREVIEW_NUMBER' >&2
  exit 2
fi
APP='Snapline Preview.app'
DMG="Snapline-$VERSION-preview.$NUMBER-macos-universal.dmg"
mkdir -p build
for file in "$DMG" "$DMG.sha256"; do
  if [[ -e "build/$file" || -L "build/$file" ]]; then
    echo "Refusing to replace build/$file" >&2
    exit 1
  fi
done
bash scripts/build-app.sh release
work=$(mktemp -d "$(pwd -P)/build/.dmg.XXXXXXXX")
mounted=false
cleanup() {
  if [[ "$mounted" == true ]]; then
    hdiutil detach "$work/mounted" -quiet || return 1
  fi
  rm -rf "$work"
}
trap cleanup EXIT
mkdir "$work/stage" "$work/mounted"
ditto "build/$APP" "$work/stage/$APP"
ln -s /Applications "$work/stage/Applications"
hdiutil create -quiet -srcfolder "$work/stage" -volname 'Snapline Preview' \
  -fs HFS+ -format UDZO "$work/$DMG"
hdiutil verify "$work/$DMG"
hdiutil attach -readonly -nobrowse -noautoopen -mountpoint "$work/mounted" "$work/$DMG"
mounted=true
bundle="$work/mounted/$APP"
test "$(readlink "$work/mounted/Applications")" = /Applications
test ! -e "$work/mounted/Snapline.app"
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleIdentifier' "$bundle/Contents/Info.plist")" = app.snapline.Snapline.preview
test "$(/usr/libexec/PlistBuddy -c 'Print CFBundleShortVersionString' "$bundle/Contents/Info.plist")" = "$VERSION"
codesign --verify --strict "$bundle"
codesign -dvv "$bundle" 2>&1 | grep '^Signature=adhoc$'
lipo "$bundle/Contents/MacOS/Snapline" -verify_arch arm64 x86_64
cmp "$bundle/Contents/MacOS/Snapline" "build/$APP/Contents/MacOS/Snapline"
cmp "$bundle/Contents/Resources/LICENSE.txt" ../LICENSE
cmp "$bundle/Contents/Resources/Manrope-OFL.txt" ../design/fonts/OFL.txt
for locale in en ar; do test -s "$bundle/Contents/Resources/$locale.lproj/Localizable.strings"; done
hdiutil detach "$work/mounted" -quiet
mounted=false
(cd "$work"; shasum -a 256 "$DMG" > "$DMG.sha256")
ln "$work/$DMG" "build/$DMG"
ln "$work/$DMG.sha256" "build/$DMG.sha256"
(cd build; shasum -a 256 -c "$DMG.sha256")
echo 'Verified a local developer preview only; not notarized or cleared for distribution.'
