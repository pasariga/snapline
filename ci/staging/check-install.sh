#!/bin/sh
# Not a host setup script. This is the entry point of an isolated CI image.
set -eu
[ -e /.dockerenv ] && [ "${SNAPLINE_DISPOSABLE_CI:-}" = yes ] || exit 2
test -x /usr/bin/snapline-preview
test -r /usr/share/doc/snapline-preview/copyright
export HOME=/tmp/test-user QT_QPA_PLATFORM=xcb
install -d -m 0700 -o nobody -g nogroup "$HOME"
setpriv --reuid=nobody --regid=nogroup --clear-groups --no-new-privs \
    xvfb-run -a -s '-screen 0 1280x768x24 -nolisten tcp' sh -eu <<'USER'
cd "$HOME"
printf 'unrelated file\n' > marker
snapline-preview &
pid=$!
trap 'kill "$pid" 2>/dev/null || true' EXIT
# Confirm a named window actually appears instead of accepting a live PID.
for i in $(seq 1 100); do
    kill -0 "$pid"
    xwininfo -root -tree > windows
    if grep -q '"Snapline' windows; then
        sleep 1
        kill -0 "$pid"
        echo 'The installed launcher opened Snapline on an isolated X11 display.'
        exit 0
    fi
    sleep .1
done
echo 'No Snapline window appeared.' >&2
exit 1
USER
# Run the real Wayland smoke as an unprivileged local user before purge.
unset DISPLAY QT_QPA_PLATFORM
setpriv --reuid=nobody --regid=nogroup --clear-groups --no-new-privs \
    /usr/bin/python3 -I /tmp/check-wayland.py
dpkg --purge snapline-preview
for path in /usr/bin/snapline-preview /usr/lib/snapline-preview \
    /usr/share/applications/snapline-preview.desktop /usr/share/doc/snapline-preview; do
    test ! -e "$path"
done
test "$(cat "$HOME/marker")" = 'unrelated file'
echo 'Removed application and launcher, retained the user data control.'
