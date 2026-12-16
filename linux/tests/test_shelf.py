"""Synthetic clipboard only. Never run against the user's desktop clipboard."""
import io
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image, PngImagePlugin

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snapline as ui
import shelf
from shelf import C, G, W


def fixture(n):
    buf = io.BytesIO()
    metadata = PngImagePlugin.PngInfo()
    metadata.add_text("Creator", "do-not-include")
    source = Image.new("RGBA", (48, 32), (n, 66, 155, 255))
    source.putpixel((0, 0), (33, 44, 55, 0))
    source.save(buf, "PNG", pnginfo=metadata)
    return buf.getvalue()


class ShelfTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = W.QApplication.instance() or W.QApplication(["Snapline test"])
        if (cls.app.platformName() != "offscreen"
                and not (cls.app.platformName() == "xcb"
                         and os.environ.get("SNAPLINE_TEST_DISPLAY") == "isolated")):
            raise unittest.SkipTest("Requires offscreen or a dedicated isolated Xvfb display")
        cls.clip = cls.app.clipboard()

    def setUp(self):
        self.editor = ui.open_editor([])
        self.editor.shelf_button.click()
        self.rack = self.editor.shelf
        self.app.processEvents()
        self.assertTrue(self.rack.isVisible())
        self.assertFalse(self.rack.watch.isChecked())

    def tearDown(self):
        self.rack.stop()
        self.wait()
        self.editor.dirty = False
        self.editor.close()
        self.clip.clear()
        self.app.processEvents()

    def wait(self, condition=None):
        deadline = time.monotonic() + 5
        while True:
            self.app.processEvents()
            if not self.rack.busy and (condition is None or condition()):
                return
            if time.monotonic() > deadline:
                self.fail("Pending Qt event did not finish")
            time.sleep(.005)

    def approve(self):
        with patch.object(W.QMessageBox, "question", return_value=W.QMessageBox.Yes):
            self.rack.watch.click()
        self.assertTrue(self.rack.watch.isChecked())

    def copy(self, n):
        self.clip.setImage(G.QImage.fromData(fixture(n)))

    def test_wayland_detection_prefers_qt_backend_and_accounts_for_xwayland(self):
        for qpa, session, expected in (
            ("wayland", "", True), ("wayland-egl", "x11", True),
            ("xcb", " Wayland ", True), ("xcb", "x11", False),
            ("xcb", "", False), ("offscreen", "wayland", False),
        ):
            with self.subTest(qpa=qpa, session=session):
                self.assertEqual(shelf.is_wayland_session(qpa, session), expected)

    def test_wayland_does_not_read_on_notifications_but_manual_paste_works(self):
        # Real offscreen QClipboard and Qt controls; only the reported backend is
        # substituted. This is not a desktop compositor acceptance test.
        for backend, session in (("wayland", "x11"), ("xcb", "wayland")):
            with self.subTest(backend=backend, session=session):
                self.copy(57)
                with patch.object(W.QApplication, "platformName", return_value=backend), \
                        patch.dict(os.environ, XDG_SESSION_TYPE=session):
                    editor = ui.open_editor([])
                try:
                    editor.shelf_button.click()
                    rack = editor.shelf
                    self.assertTrue(rack.isVisible())
                    self.assertFalse(rack.watch.isEnabled())
                    self.assertEqual(rack.watch.text(), shelf.t("Wayland: paste only", "Wayland：仅手动粘贴"))
                    self.assertTrue(rack.paste.isEnabled())
                    with patch.object(W.QMessageBox, "question") as question, \
                            patch.object(shelf, "payload", wraps=shelf.payload) as read:
                        rack.watch.click()
                        rack.watch.setChecked(True)  # even programmatic toggle fails closed
                        self.copy(58)
                        self.app.processEvents()
                        rack.changed()
                        rack.changed_image()
                        rack.receive_clipboard(False)
                        question.assert_not_called()
                        read.assert_not_called()
                        self.assertFalse(rack.watching)
                        self.assertFalse(rack.watch.isChecked())
                        self.assertFalse(rack.timer.isActive())
                        self.assertFalse(rack.pictures)
                        rack.paste.click()
                        end = time.monotonic() + 5
                        while rack.busy and time.monotonic() < end:
                            self.app.processEvents()
                            time.sleep(.005)
                        self.assertFalse(rack.busy)
                        read.assert_called_once()
                    self.assertEqual(len(rack.pictures), 1)
                    self.assertFalse(editor.items)
                    with Image.open(io.BytesIO(rack.pictures[0].png)) as image:
                        self.assertEqual(image.getpixel((4, 4))[0], 58)
                finally:
                    editor.close()

    def test_private_by_default_and_stop_on_report(self):
        r = self.rack
        self.copy(1)
        with patch.object(W.QMessageBox, "question", return_value=W.QMessageBox.No):
            r.watch.click()
        self.assertFalse(r.watch.isChecked())
        self.approve()
        self.assertFalse(r.timer.isActive())
        self.assertFalse(r.pictures)
        self.copy(2)
        self.wait(lambda: len(r.pictures) == 1)
        self.assertFalse(self.editor.items)
        self.assertFalse(self.editor.dirty)
        self.assertEqual(self.red(0), 2)
        normal = self.editor.height()
        r.fold.click()
        self.assertLess(self.editor.height(), normal)
        self.assertTrue(r.watch.isChecked())
        self.copy(3)
        self.wait(lambda: len(r.pictures) == 2)
        r.fold.click()
        r.dark.click()
        self.assertTrue(r.dark.isChecked())
        r.report.click()
        self.assertFalse(r.watch.isChecked())
        self.assertTrue(self.editor.panel.isVisible())
        self.copy(4)
        self.assertFalse(r.timer.isActive())
        self.assertFalse(self.editor.items)
        self.editor.shelf_button.click()
        self.assertFalse(r.watch.isChecked())
        self.assertEqual(len(r.pictures), 2)

    def red(self, index):
        with Image.open(io.BytesIO(self.rack.pictures[index].png)) as png:
            return png.getpixel((4, 4))[0]

    def test_paste_select_remove_and_export_only_selected(self):
        e, r = self.editor, self.rack
        for n in (12, 13, 14):
            self.copy(n)
            r.paste.click()
            self.wait()
        self.assertEqual(len(r.pictures), 3)
        r.cards.setCurrentRow(1)
        r.add.click()
        r.add.click()
        self.assertEqual(len(e.items), 1)
        r.remove.click()
        r.clear.click()
        self.assertFalse(r.pictures)
        r.report.click()
        self.assertEqual(e.steps.count(), 1)
        e.caption.setText("Chosen")
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp) / "only.docx"
            with patch.object(W.QFileDialog, "getSaveFileName", return_value=(str(dest), "")):
                e.save.click()
            self.wait(lambda: e.job is None)
            with ZipFile(dest) as doc:
                self.assertEqual(len(doc.namelist()), 5)
                self.assertIn(b"Chosen", doc.read("word/document.xml"))
                with Image.open(io.BytesIO(doc.read("word/media/step-001.png"))) as p:
                    self.assertEqual(p.getpixel((4, 4))[0], 13)
                    self.assertEqual(p.getpixel((0, 0)), (255, 255, 255))

    def test_bounded_latest_and_duplicate(self):
        r = self.rack
        for n in range(10):
            self.copy(n)
            r.paste.click()
            self.wait()
        self.assertEqual(len(r.pictures), 8)
        self.assertEqual(self.red(-1), 2)
        self.copy(5)
        r.paste.click()
        self.wait()
        self.assertEqual(len(r.pictures), 8)
        self.assertEqual(self.red(0), 5)
        with patch.object(shelf, "BYTE_LIMIT", 1):
            self.copy(20)
            r.paste.click()
            self.wait()
        self.assertEqual(self.red(0), 5)

    def test_pending_decode_cannot_repopulate_after_stop_or_clear(self):
        r = self.rack
        self.approve()
        self.copy(24)
        r.changed_image()
        self.assertIsNotNone(r.job)
        r.clear.click()
        self.wait()
        self.assertFalse(r.pictures)
        self.assertFalse(r.timer.isActive())
        self.approve()
        self.copy(25)
        self.editor.hide()
        self.assertFalse(r.watch.isChecked())
        self.assertFalse(r.timer.isActive())

    def test_no_urls_password_hints_or_text_and_no_metadata_drag(self):
        mime = C.QMimeData()
        mime.setText("sensitive text")
        self.assertIsNone(shelf.payload(mime))
        mime.setUrls([C.QUrl.fromLocalFile("/not/read.png")])
        self.assertIsNone(shelf.payload(mime))
        self.assertEqual(shelf.payload(mime, True), Path("/not/read.png"))
        mime.setUrls([C.QUrl("https://example.invalid/x.png")])
        self.assertIsNone(shelf.payload(mime, True))
        mime = C.QMimeData()
        mime.setData("image/png", fixture(19))
        mime.setData("x-kde-passwordManagerHint", b"secret")
        self.assertIsNone(shelf.payload(mime))
        mime.removeFormat("x-kde-passwordManagerHint")
        card = shelf.normalize(shelf.payload(mime))
        data = shelf.drag_data(card)
        self.assertFalse(data.hasUrls() or data.hasText())
        self.assertTrue(data.hasImage())
        self.assertNotIn(b"do-not-include", bytes(data.data("image/png")))
        self.assertEqual(bytes(data.data("image/png")), card.png)

    def test_native_pixel_formats_keep_channel_order_and_flatten_hidden_pixels(self):
        for fmt in (G.QImage.Format_RGB32, G.QImage.Format_RGB888, G.QImage.Format_RGBA8888,
                    G.QImage.Format_ARGB32_Premultiplied):
            image = G.QImage(17, 11, fmt)  # include padded rows
            image.fill(G.QColor(33, 97, 193))
            image.setText("Creator", "do-not-include")
            if image.hasAlphaChannel():
                image.setPixelColor(16, 10, G.QColor(4, 6, 10, 0))
                image.setPixelColor(15, 10, G.QColor(255, 0, 0, 128))
            pic = shelf.normalize(image)
            self.assertNotIn(b"do-not-include", pic.png)
            with Image.open(io.BytesIO(pic.png)) as actual:
                self.assertEqual(actual.getpixel((4, 9)), (33, 97, 193))
                if image.hasAlphaChannel():
                    self.assertEqual(actual.getpixel((16, 10)), (255, 255, 255))
                    self.assertEqual(actual.getpixel((15, 10)), (255, 127, 127))
        with patch.object(shelf, "MAX_PIXELS", 100):
            with self.assertRaises(ValueError):
                shelf.normalize(image)

    def test_copy_only_drop_and_failed_decode(self):
        e, r = self.editor, self.rack
        mime = C.QMimeData()
        mime.setData("image/png", fixture(42))
        for action in (C.Qt.MoveAction, C.Qt.CopyAction):
            incoming = G.QDropEvent(C.QPointF(5, 5), action, mime, C.Qt.LeftButton, C.Qt.NoModifier)
            e.dropEvent(incoming)
            self.assertEqual(incoming.isAccepted(), action == C.Qt.CopyAction)
        self.wait()
        self.assertEqual(self.red(0), 42)
        r.load(b"not a PNG")
        self.wait()
        self.assertEqual(len(r.pictures), 1)
        self.assertEqual(self.red(0), 42)
        self.assertFalse(e.items)


if __name__ == "__main__":
    unittest.main()
