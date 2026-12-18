#!/bin/bash
set -Eeuo pipefail
cd /opt/check
act() { /usr/bin/python3 -B tools/input.py "$@"; }
capture() {
    if command -v import >/dev/null; then import -window "$1" "/out/$2"
    else magick import -window "$1" "/out/$2"; fi
}
waitwin() {
    local win
    for i in {1..70}; do
        win=$(xwininfo -root -tree | awk -v pattern="$1" '$0 ~ pattern && !found {print $1; found=1}')
        if test -n "$win"; then echo "$win"; return; fi
        kill -0 "$app" || break
        sleep .1
    done
    echo "Missing X11 window: $1" >&2; return 1
}
# Coordinates are relative to the actual rendered X11 window, not screen origin.
click() {
    local win=$1; shift
    local l r q=()
    l=$(xwininfo -id "$win" | awk '/Absolute upper-left X/ {print $4}')
    r=$(xwininfo -id "$win" | awk '/Absolute upper-left Y/ {print $4}')
    local a
    for a; do
      if [[ "$a" =~ ^[0-9]+,[0-9]+$ ]]; then q+=("$((l+${a%,*})),$((r+${a#*,}))")
      else q+=("$a"); fi
    done
    act "focus:$win" "${q[@]}"
}
choose_grid() {
    click "$1" 235,30 Down Return 473,30 Down Return
}
wait_for_doc() {
    for i in {1..55}; do test -s "$1" && return; sleep .1; done
    test -s "$1"
}
t0=$(date +%s%N)
/usr/bin/snapline-preview /opt/check/fixtures/08-grid-en.png >/out/app.log 2>&1 &
app=$!
trap 'kill "$app" 2>/dev/null || true' EXIT
report=$(waitwin 'Picture report')
python3 -c 'import sys,time;print(round((time.time_ns()-int(sys.argv[1]))/1e6,2))' "$t0" > /out/launcher-ms.txt
click "$report" 620,512
review=$(waitwin 'Review screenshot text')
choose_grid "$review"
: > /out/model-states.jsonl
for state in missing corrupt valid; do
    timeout 45 /usr/bin/python3 -B tools/probe_verify.py "$state" >> /out/model-states.jsonl
    click "$review" 605,30
    if test "$state" = valid; then sleep 6; else sleep 1; fi
    capture "$review" "$state.png"
done
# After successful recognition, exit without approval and save using the normal dialog.
click "$review" 932,580
click "$report" 854,39
save=$(waitwin 'Save to a new document')
save0=$(date +%s%N)
click "$save" 'text:/out/Image-only.docx' Return
wait_for_doc /out/Image-only.docx
python3 -c 'import sys,time;print("Image-only save dialog typing + observed disk file: %.2f ms"%((time.time_ns()-int(sys.argv[1]))/1e6))' "$save0" > /out/save-observed-ms.txt
# Approve a deliberately revised value via virtual keyboard, not a patched dialog.
click "$report" 620,512
review=$(waitwin 'Review screenshot text')
choose_grid "$review"
click "$review" 605,30
sleep 6
click "$review" 862,175 F2 Home Shift_L+End 'text:Checked in native X11' Return 17,513
capture "$review" explicitly-reviewed.png
click "$review" 628,580
click "$report" 854,39
save=$(waitwin 'Save to a new document')
save0=$(date +%s%N)
click "$save" 'text:/out/Reviewed-native.docx' Return
wait_for_doc /out/Reviewed-native.docx
python3 -c 'import sys,time;print("Reviewed save dialog typing + observed disk file: %.2f ms"%((time.time_ns()-int(sys.argv[1]))/1e6))' "$save0" >> /out/save-observed-ms.txt
grep -E 'VmHWM|VmRSS' "/proc/$app/status" > /out/gui-memory.txt
