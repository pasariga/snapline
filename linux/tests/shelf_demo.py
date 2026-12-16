"""Qt entry-point smoke: synthetic clipboard → selected cards → editable report.

Usage: python linux/tests/shelf_demo.py <fresh-output-folder>
Only offscreen. Does not attach to an existing desktop or system clipboard.
"""
import io
import os
from pathlib import Path
import sys
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

os.environ["QT_QPA_PLATFORM"] = "offscreen"
from demo import make_fixture
import snapline as ui
from report import WORD


def demo(folder):
    folder.mkdir(exist_ok=False, mode=0o700)
    files = [folder / f"Sample-{n}.png" for n in range(1, 4)]
    for i, path in enumerate(files, 1):
        make_fixture(path, i)
    target = folder / "Snapline-shelf.docx"
    stages = []
    failures = []
    original = ui.open_editor

    def launch(paths):
        app = ui.W.QApplication.instance()
        assert app.platformName() == "offscreen"
        editor = original(paths)
        shelf = editor.shelf
        timer = ui.C.QTimer(editor)
        clipboard = app.clipboard()

        def tick():
            if shelf.busy or editor.job:
                return
            try:
                step = len(stages)
                if step < 3:
                    assert shelf.isVisible() and not shelf.watching
                    assert len(shelf.pictures) == step and not editor.items
                    clipboard.setImage(ui.G.QImage(str(files[step])))
                    shelf.paste.click()
                elif step == 3:
                    assert len(shelf.pictures) == 3
                    assert editor.grab().save(str(folder / "Snapline-Shelf.png"))
                    shelf.dark.click()
                    for row in (2, 0):
                        shelf.cards.setCurrentRow(row)
                        shelf.add.click()
                elif step == 4:
                    assert len(editor.items) == 2
                    assert editor.grab().save(str(folder / "Snapline-Shelf-Dark.png"))
                    shelf.report.click()
                    editor.title.setText("Weekly activity")
                    editor.caption.setText("Final step")
                    editor.steps.setCurrentRow(0)
                    editor.caption.setText("Start")
                elif step == 5:
                    assert editor.grab().save(str(folder / "Snapline-Report.png"))
                    with patch.object(ui.W.QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                        editor.save.click()
                else:
                    assert target.exists() and not editor.dirty
                    timer.stop()
                    clipboard.clear()
                    assert editor.close()
                stages.append(step)
            except Exception as exc:
                failures.append(exc)
                timer.stop()
                clipboard.clear()
                app.quit()

        timer.timeout.connect(tick)
        timer.start(250)
        ui.C.QTimer.singleShot(20_000, app.quit)
        return editor

    with patch.object(ui, "open_editor", launch), patch.object(sys, "argv", ["snapline.py"]):
        code = ui.main()
    if failures:
        raise failures[0]
    assert code == 0 and len(stages) == 7
    with ZipFile(target) as doc:
        assert len(doc.namelist()) == 6 and doc.testzip() is None
        root = ET.fromstring(doc.read("word/document.xml"))
        assert [n.text for n in root.iter(f"{{{WORD}}}t")] == [
            "Weekly activity", "001   Start", "002   Final step"]
        for n, expected in enumerate((files[0], files[2]), 1):
            data = doc.read(f"word/media/step-{n:03}.png")
            with Image.open(io.BytesIO(data)) as actual, Image.open(expected) as original:
                assert actual.size == original.size and actual.tobytes() == original.tobytes()


if __name__ == "__main__":
    demo(Path(sys.argv[1]))
