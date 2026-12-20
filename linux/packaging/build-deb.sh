#!/bin/sh
# Source-only Debian package; Qt and Pillow are supplied by the distribution.
set -eu
export LC_ALL=C TZ=UTC
src=$(CDPATH='' cd -- "$(dirname -- "$0")/.." && pwd)
version=${1:?usage: build-deb.sh DEBIAN_PREVIEW_VERSION OUTPUT_DIRECTORY}
output=${2:?usage: build-deb.sh DEBIAN_PREVIEW_VERSION OUTPUT_DIRECTORY}
case "$version" in
  [0-9]*~preview[0-9]*) ;;
  *) echo "Use a preview version such as 1.7.0~preview1" >&2; exit 2 ;;
esac
case "$version" in *[!0-9a-z.~+-]*) exit 2;; esac
dpkg --validate-version "$version"
mkdir -p -- "$output"
dest="$output/snapline-preview_${version}_all.deb"
if [ -e "$dest" ] || [ -L "$dest" ]; then
  echo "Won't overwrite $dest" >&2
  exit 1
fi
work=$(mktemp -d -- "$output/.snapline-deb.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
root="$work/pkg"
install -d "$root/DEBIAN" "$root/usr/bin" "$root/usr/lib/snapline-preview" \
  "$root/usr/share/applications" "$root/usr/share/doc/snapline-preview"
cat >"$root/DEBIAN/control" <<CONTROL
Package: snapline-preview
Version: $version
Section: graphics
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-pyside6.qtwidgets | python3-pyside2.qtwidgets, python3-pil (>= 11)
Suggests: tesseract-ocr, libseccomp2
Maintainer: Snapline Project <265475164+pasariga@users.noreply.github.com>
Description: local screenshot shelf and editable picture reports (preview)
 Arrange screenshots and export an editable DOCX without uploading images.
 .
 This preview uses the system's Python, Qt and Pillow packages.
CONTROL
# Python isolated mode omits the application directory; explicitly add only
# the immutable package directory, never the caller's working directory.
cat >"$root/usr/bin/snapline-preview" <<'LAUNCHER'
#!/bin/sh
exec /usr/bin/python3 -I -c 'import os, runpy, sys; path = os.path.realpath(sys.argv[1]); sys.path.insert(0, os.path.dirname(path)); sys.argv = [path] + sys.argv[2:]; runpy.run_path(path, run_name="__main__")' "${0%/bin/snapline-preview}/lib/snapline-preview/snapline.py" "$@"
LAUNCHER
chmod 0755 "$root/usr/bin/snapline-preview"
for module in snapline.py report.py shelf.py ocr_dialog.py ocr_worker.py; do
  if [ "$module" = shelf.py ] && [ ! -f "$src/$module" ]; then continue; fi
  install -m 0644 "$src/$module" "$root/usr/lib/snapline-preview/$module"
done
cat >"$root/usr/share/applications/snapline-preview.desktop" <<'DESKTOP'
[Desktop Entry]
Type=Application
Name=Snapline Preview
Name[zh_CN]=Snapline 预览版
Comment=Arrange screenshots and export editable picture reports
Comment[zh_CN]=整理截图并导出可编辑的图片报告
Exec=snapline-preview
Icon=applications-graphics
Terminal=false
Categories=Graphics;Utility;
DESKTOP
install -m 0644 "$src/../LICENSE" "$root/usr/share/doc/snapline-preview/copyright"
install -m 0644 "$src/README.md" "$root/usr/share/doc/snapline-preview/README.md"
install -m 0755 "$src/install-ocr-models.sh" "$root/usr/bin/snapline-preview-ocr-models"
install -D -m 0644 "$src/OCR.md" "$root/usr/share/snapline-preview/OCR.md"
dpkg-deb --root-owner-group --build "$root" "$work/build.deb"
# Expose only a complete package and never overwrite a concurrent build.
ln -T -- "$work/build.deb" "$dest"
printf '%s\n' "$dest"
