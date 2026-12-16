"""Exercise the real editor and worker threads. Substitute only native picker results."""
import io
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snapline as ui
from report import WORD


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = ui.W.QApplication.instance() or ui.W.QApplication(["Snapline test"])

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.paths = []
        for n, color in enumerate(["red", "green", "blue"], 1):
            path = self.folder / f"image{n}.png"
            Image.new("RGB", (200, 120), color).save(path)
            self.paths.append(str(path))
        self.editor = ui.open_editor([])
        self.addCleanup(self.close)
        self.app.processEvents()

    def close(self):
        self.wait()
        self.editor.dirty = False
        self.editor.close()
        self.app.processEvents()

    def wait(self):
        deadline = time.monotonic() + 8
        while self.editor.job is not None:
            self.app.processEvents()
            if time.monotonic() > deadline:
                self.fail("Desktop worker did not finish")
            time.sleep(.005)
        self.app.processEvents()

    def test_open_reorder_edit_remove_export(self):
        w = self.editor
        self.assertTrue(w.isVisible())
        self.assertFalse(w.save.isEnabled())
        originals = [Path(p).read_bytes() for p in self.paths]
        with patch.object(ui.W.QFileDialog, "getOpenFileNames", return_value=(self.paths, "")):
            w.add.click()
        self.wait()
        self.assertEqual(w.steps.count(), 3)
        self.assertTrue(w.save.isEnabled())
        self.assertFalse(w.up.isEnabled())
        w.title.setText("实验 <report> & 三")
        w.caption.setText("First caption")
        w.down.click()
        self.assertEqual(w.steps.currentRow(), 1)
        self.assertEqual(w.caption.text(), "First caption")
        w.steps.setCurrentRow(0)
        w.caption.setText("中文")
        w.steps.setCurrentRow(2)
        w.remove.click()
        self.assertEqual(w.steps.count(), 2)
        self.assertFalse(w.down.isEnabled())
        self.assertFalse(w.grab().isNull())
        dest = self.folder / "out"
        with patch.object(ui.W.QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
            w.save.click()
        self.wait()
        self.assertFalse(w.dirty)
        self.assertEqual(w.message.objectName(), "success")
        with ZipFile(dest.with_suffix(".docx")) as doc:
            xml = ET.fromstring(doc.read("word/document.xml"))
            text = [e.text for e in xml.iter(f"{{{WORD}}}t")]
            self.assertEqual(text, ["实验 <report> & 三", "001   中文", "002   First caption"])
            self.assertEqual(len(doc.namelist()), 6)
            for i, rgb in enumerate([(0, 128, 0), (255, 0, 0)], 1):
                with Image.open(io.BytesIO(doc.read(f"word/media/step-{i:03}.png"))) as img:
                    self.assertEqual(img.getpixel((20, 20)), rgb)
        self.assertEqual([Path(p).read_bytes() for p in self.paths], originals)

    def test_cancel_failed_export_and_cancel_close_keep_draft(self):
        w = self.editor
        w.import_files(self.paths[:1])
        self.wait()
        w.caption.setText("Unsaved")
        with patch.object(ui.W.QFileDialog, "getSaveFileName", return_value=("", "")):
            w.save.click()
        self.assertTrue(w.dirty)
        dest = self.folder / "keep.docx"
        dest.write_bytes(b"keep")
        with patch.object(ui.W.QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
            w.save.click()
            self.assertFalse(w.close())
        self.wait()
        self.assertEqual(dest.read_bytes(), b"keep")
        self.assertEqual(w.message.objectName(), "error")
        self.assertEqual(w.caption.text(), "Unsaved")
        with patch.object(ui.W.QMessageBox, "question", return_value=ui.W.QMessageBox.Cancel):
            self.assertFalse(w.close())
        self.assertTrue(w.isVisible())


if __name__ == "__main__":
    unittest.main()
