#!/bin/bash
set -Eeuo pipefail
cd /opt/check
test "$(dpkg-query -W -f='${Status}' snapline-preview)" = 'install ok installed'
dpkg-query -W -f='Package: ${Package}\nStatus: ${Status}\nVersion: ${Version}\n' snapline-preview > /out/dpkg-configured.txt
test -z "$(dpkg --audit)"
# Refuse this test if it isn't on isolated container networking.
test "$(awk 'NR>2{gsub(/^[[:space:]]+/,"",$1);print $1}' /proc/net/dev)" = 'lo:'
home=$(mktemp -d)
export HOME="$home" XDG_RUNTIME_DIR="$home/runtime" SNAPLINE_OCR_MODEL_DIR="$home/models"
export QT_QPA_PLATFORM=xcb XDG_SESSION_TYPE=x11 LC_ALL=C.UTF-8 LANG=C.UTF-8
unset WAYLAND_DISPLAY SESSION_MANAGER
mkdir -m700 "$XDG_RUNTIME_DIR"
# OCI --network none allows only authenticated loopback. Do not use a
# nonroot X11 Unix socket on a fresh empty, read-only /tmp mounting setup.
export DISPLAY=127.0.0.1:74 XAUTHORITY="$home/authority"
touch "$XAUTHORITY"
chmod 600 "$XAUTHORITY"
xauth add "$DISPLAY" MIT-MAGIC-COOKIE-1 "$(mcookie)"
Xvfb :74 -screen 0 1366x900x24 -nolisten local -nolisten unix -nolisten inet6 \
     -listen tcp -noreset -auth "$XAUTHORITY" >/out/xvfb.log 2>&1 &
server=$!
trap 'kill "$server" 2>/dev/null || true' EXIT
for i in {1..70}; do
    if xdpyinfo >/out/x11-display.txt 2>/dev/null; then break; fi
    kill -0 "$server"; sleep .1
done
grep -q 'X.Org version:' /out/x11-display.txt
timeout 130 bash /opt/check/tools/desktop.sh | tee /out/desktop.log
soffice --headless -env:UserInstallation="file://$home/office-profile" --convert-to odt --outdir /out /out/Reviewed-native.docx | tee /out/office.log
soffice --headless -env:UserInstallation="file://$home/office-profile" --convert-to pdf --outdir /out /out/Reviewed-native.docx | tee -a /out/office.log
/usr/bin/python3 -B tools/probe_verify.py files | tee /out/verification.log
wc -c pkg/*.deb /opt/pinned-models/*.traineddata /out/*.docx > /out/bytes.txt
cat /out/dpkg-configured.txt /out/bytes.txt
