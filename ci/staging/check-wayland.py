"""Debian CI only: run an installed Snapline against a fresh private Sway seat."""
from contextlib import ExitStack
from io import BytesIO
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from PIL import Image


def check(condition, message):
    if not condition:
        raise RuntimeError(message)


def until(test, description, tick=None):
    end = time.monotonic() + 8
    while time.monotonic() < end:
        if tick:
            tick()
        value = test()
        if value:
            return value
        time.sleep(0.04)
    raise RuntimeError("Timed out: " + description)


def run(*args):
    return subprocess.check_output(args, timeout=5)


def stop(process):
    if process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=2)


def window(pid):
    todo = [json.loads(run("swaymsg", "-r", "-t", "get_tree"))]
    while todo:
        node = todo.pop()
        if node.get("pid") == pid and (node.get("name") or "").startswith("Snapline"):
            return node
        todo.extend(node["nodes"] + node["floating_nodes"])


def check_shelf(start, tmp):
    # The launcher is exercised separately. Inspect only the installed modules,
    # using the real Wayland platform and a cross-process clipboard producer.
    sys.path.insert(0, "/usr/lib/snapline-preview")
    import snapline
    from shelf import C, G, W

    app = W.QApplication(["Snapline"])
    check(app.platformName().startswith("wayland"), "Unexpected Qt backend")
    print("Native Qt", C.qVersion(), "on", app.platformName(), flush=True)

    def pump(delay=0.4):
        deadline = time.monotonic() + delay
        while time.monotonic() < deadline:
            app.processEvents()
            time.sleep(0.01)

    def copy(name, color):
        png = tmp / name
        Image.new("RGB", (120, 80), color).save(png)
        with png.open("rb") as data:
            producer = start("wl-copy", "--foreground", "--type", "image/png", stdin=data)

        def ready():
            check(producer.poll() is None, "wl-copy exited early")
            result = subprocess.run(
                ["wl-paste", "-n", "--type", "image/png"], timeout=4, capture_output=True
            )
            return not result.returncode and result.stdout == png.read_bytes()

        until(ready, "synthetic offer")
        return png

    old_color = (56, 88, 211)
    chosen = (36, 222, 132)
    old_file = copy("before.png", old_color)
    editor = snapline.open_editor([])
    editor.mode(True)
    shelf = editor.shelf
    until(lambda: editor.isActiveWindow(), "initial focus", app.processEvents)
    pump()
    check(not shelf.watch.isEnabled(), "Wayland must not offer automatic watching")
    shelf.watch.click()
    check(not shelf.watching and not shelf.pictures, "Imported old image on startup")
    # Hide the surface, replace the offered PNG externally, and remap it.
    editor.hide()
    until(lambda: not editor.isActiveWindow(), "unfocus", app.processEvents)
    copy("new.png", chosen)
    editor.show()
    until(lambda: editor.isActiveWindow(), "refocus", app.processEvents)
    until(lambda: app.clipboard().mimeData() is not None and
          app.clipboard().mimeData().hasFormat("image/png"), "PNG offer", app.processEvents)
    pump()
    check(not shelf.pictures and not shelf.watching, "Auto-collected on focus return")
    shelf.paste.click()
    until(lambda: not shelf.busy, "manual paste", app.processEvents)
    check(len(shelf.pictures) == 1 and not editor.items, "Paste should only add one card")
    with Image.open(BytesIO(shelf.pictures[0].png)) as image:
        check(image.getpixel((4, 4)) == chosen, "Pasted stale data")
    print("No auto-watch on focus return; manual Paste picked the new image.", flush=True)
    # File delivery is a synthetic Qt event, not a physical drag gesture.
    mime = C.QMimeData()
    mime.setUrls([C.QUrl.fromLocalFile(str(old_file))])
    args = (C.Qt.CopyAction, mime, C.Qt.LeftButton, C.Qt.NoModifier)
    enter = G.QDragEnterEvent(C.QPoint(8, 8), *args)
    drop = G.QDropEvent(C.QPointF(8, 8), *args)
    app.sendEvent(editor, enter)
    app.sendEvent(editor, drop)
    check(enter.isAccepted() and drop.isAccepted(), "Rejected local file drop")
    until(lambda: not shelf.busy, "file import", app.processEvents)
    check(len(shelf.pictures) == 2 and not editor.items, "Unexpected file drop result")
    with Image.open(BytesIO(shelf.pictures[0].png)) as image:
        check(image.getpixel((4, 4)) == old_color, "Dropped pixels mismatch")
    print("Synthetic Qt file drop added the right pixels without editing the report.")
    third = (239, 135, 42)
    copy("third.png", third)
    pump()
    check(len(shelf.pictures) == 2 and not editor.items, "New clipboard offer auto-imported")
    shelf.paste.click()
    until(lambda: not shelf.busy and len(shelf.pictures) == 3, "third card", app.processEvents)
    check_batch(app, editor, shelf, tmp, (chosen, third))
    editor.close()
    pump(0.1)


def check_batch(app, editor, shelf, tmp, expected):
    # Exercise the installed picker and writer; supply only the output location.
    from unittest.mock import patch
    from xml.etree import ElementTree as ET
    from zipfile import ZipFile
    from shelf import C, W

    def batch(rows, confirm):
        failures = []

        def operate():
            dialog = app.activeModalWidget()
            try:
                check(dialog is not None and dialog.listing.count() == 3, "Picker did not expose three cards")
                for row in rows:
                    item = dialog.listing.item(row)
                    check(bool(item.flags() & C.Qt.ItemIsEnabled), "Unexpected disabled card")
                    item.setCheckState(C.Qt.Checked)
                check(dialog.append.isEnabled(), "Cannot append selected cards")
                if confirm:
                    dialog.append.click()
                else:
                    dialog.reject()
            except Exception as error:
                failures.append(error)
                if dialog is not None:
                    dialog.reject()

        C.QTimer.singleShot(75, operate)
        shelf.batch.click()
        if failures:
            raise failures[0]

    batch([2, 0], True)
    check(len(editor.items) == 2 and editor.panel.isVisible(), "Wrong selected batch")
    editor.steps.setCurrentRow(0)
    editor.caption.setText("First step")
    editor.steps.setCurrentRow(1)
    editor.caption.setText("Third step")
    before = tuple(editor.items)
    editor.shelf_button.click()
    batch([1], False)
    check(tuple(editor.items) == before, "Cancelled edit changed draft")
    shelf.report.click()
    dest = tmp / "wayland-batch.docx"
    with patch.object(W.QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
        editor.save.click()
    until(lambda: editor.job is None and dest.exists(), "DOCX export", app.processEvents)
    with ZipFile(dest) as doc:
        names = sorted(k for k in doc.namelist() if k.startswith("word/media/"))
        check(len(names) == 2, "Wrong media count")
        for name, color in zip(names, expected):
            with Image.open(BytesIO(doc.read(name))) as pixels:
                check(pixels.convert("RGB").getpixel((4, 4)) == color, "Wrong ordered pixels")
        root = ET.fromstring(doc.read("word/document.xml"))
        words = [n.text for n in root.iter("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}t")]
        check(words == ["001   First step", "002   Third step"], "Wrong editable captions")
    print("Reverse clicks produced first/third DOCX media and editable captions; cancelled edit preserved both.")


def main():
    check(Path("/.dockerenv").exists() and os.getenv("SNAPLINE_DISPOSABLE_CI") == "yes"
          and os.geteuid() != 0, "Requires an unprivileged disposable test container")
    with TemporaryDirectory(dir="/tmp") as tmpdir, ExitStack() as stack:
        tmp = Path(tmpdir)
        os.chdir(tmp)
        # Fail closed: never inherit a user display, IPC path, or clipboard.
        os.environ.clear()
        os.environ.update(
            HOME=tmpdir, PATH="/usr/bin:/bin", LANG="C.UTF-8", XDG_RUNTIME_DIR=tmpdir,
            XDG_SESSION_TYPE="wayland", QT_QPA_PLATFORM="wayland", WLR_BACKENDS="headless",
            WLR_HEADLESS_OUTPUTS="1", WLR_RENDERER="pixman", WLR_LIBINPUT_NO_DEVICES="1",
        )

        def start(*args, **kw):
            process = subprocess.Popen(args, **kw)
            stack.callback(stop, process)
            return process

        config = tmp / "sway.conf"
        config.write_text("xwayland disable\nseat seat0 fallback true\nfocus_follows_mouse no\n")
        sway = start("sway", "--config", str(config))

        def socket(pattern):
            check(sway.poll() is None, "Headless compositor exited")
            return next((p for p in tmp.glob(pattern) if p.is_socket()), None)

        os.environ["SWAYSOCK"] = str(until(lambda: socket("sway-ipc*.sock"), "Sway IPC"))
        os.environ["WAYLAND_DISPLAY"] = str(until(lambda: socket("wayland-*"), "Wayland socket"))
        # A headless seat needs a keyboard capability for native focus and offers.
        keyboard = start("wtype", "-s", "60000", "-k", "Escape")
        until(lambda: any(s["capabilities"] & 2 for s in
                          json.loads(run("swaymsg", "-r", "-t", "get_seats"))), "virtual seat")
        launcher = start("/usr/bin/snapline-preview")
        surface = until(lambda: window(launcher.pid), "installed launcher surface")
        check(surface.get("shell") == "xdg_shell", "Expected a native Wayland window")
        check(launcher.poll() is None, "Launcher crashed")
        print("Installed launcher opened a native Wayland window.", flush=True)
        stop(launcher)
        check_shelf(start, tmp)
        check(keyboard.poll() is None and sway.poll() is None, "Private seat exited early")


if __name__ == "__main__":
    main()
