"""No personal captures, user directory writes or network required."""
import io
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image, PngImagePlugin

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import report


class ReportTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        self.original = self.folder / "secret-screenshot.png"
        source = Image.new("RGBA", (140, 110), (120, 30, 30, 255))
        source.putpixel((0, 0), (1, 2, 3, 0))
        info = PngImagePlugin.PngInfo()
        info.add_text("Owner", "secret-owner")
        source.save(self.original, pnginfo=info)
        self.items = report.append_images([], [self.original])
        self.dest = self.folder / "report.docx"

    def test_exact_snapshot_without_hidden_details(self):
        # File replacement after import cannot change the exported image.
        self.original.write_bytes(b"replacement")
        report.save_new(self.dest, "Title & example", [replace(self.items[0], caption="النتيجة")])
        self.assertEqual(self.original.read_bytes(), b"replacement")
        self.assertEqual(self.dest.stat().st_mode & 0o777, 0o600)
        with ZipFile(self.dest) as z:
            self.assertIsNone(z.testzip())
            self.assertEqual(len(z.namelist()), 5)
            for name in z.namelist():
                payload = z.read(name)
                self.assertNotIn(b"secret-", payload)
                self.assertNotIn(str(self.folder).encode(), payload)
                if name.endswith(".rels"):
                    self.assertNotIn(b"External", payload)
            doc = ET.fromstring(z.read("word/document.xml"))
            self.assertIsNotNone(doc.find(f".//{{{report.WORD}}}bidi"))
            with Image.open(io.BytesIO(z.read("word/media/step-001.png"))) as png:
                self.assertEqual(png.getpixel((0, 0)), (255, 255, 255))
                self.assertEqual(png.getpixel((50, 50)), (120, 30, 30))
                self.assertEqual(png.info, {})

    def test_jpeg_orientation_without_exif(self):
        file = self.folder / "landscape.jpg"
        exif = Image.Exif()
        exif[274] = 6
        exif[315] = "secret-owner"
        Image.new("RGB", (50, 30), "red").save(file, exif=exif)
        picture = report.read_picture(file)
        self.assertEqual((picture.width, picture.height), (30, 50))
        self.assertNotIn(b"secret-", picture.png)

    def test_failed_batch_is_atomic(self):
        bad = self.folder / "bad.png"
        bad.write_bytes(b"invalid")
        good = self.folder / "valid.png"
        Image.new("RGB", (24, 24), "green").save(good)
        with self.assertRaises(OSError):
            report.append_images(self.items, [good, bad])
        with self.assertRaises(ValueError):
            report.append_images(self.items, [self.original])
        self.assertEqual(len(self.items), 1)
        with self.assertRaises(ValueError):
            report.append_images([], [self.original] * 33)
        with patch.object(report, "MAX_PIXELS", 100):
            with self.assertRaises(ValueError):
                report.read_picture(self.original)
        with patch.object(report, "MAX_TOTAL", 1):
            with self.assertRaises(ValueError):
                report.read_picture(self.original)

    def test_animation_rejected(self):
        apng = self.folder / "multi.png"
        Image.new("RGB", (16, 16), "red").save(
            apng, save_all=True, append_images=[Image.new("RGB", (16, 16), "blue")])
        with self.assertRaises(ValueError):
            report.read_picture(apng)

    def test_links_fifo_and_bad_text(self):
        filelink = self.folder / "via.png"
        filelink.symlink_to(self.original)
        dirlink = self.folder / "shortcut"
        dirlink.symlink_to(self.folder)
        for path in [filelink, dirlink / self.original.name]:
            with self.assertRaises(OSError):
                report.read_picture(path)
        protected = self.original.read_bytes()
        self.dest.symlink_to(self.original)
        for path in [self.dest, dirlink / "via.docx"]:
            with self.assertRaises(OSError):
                report.save_new(path, "", self.items)
        self.assertEqual(self.original.read_bytes(), protected)
        fifo = self.folder / "pipe.png"
        os.mkfifo(fifo)
        with self.assertRaises(ValueError):
            report.read_picture(fifo)
        for title in ["Bad\x00", "x" * 121, "\uffff"]:
            with self.assertRaises(ValueError):
                report.save_new(self.folder / "bad.docx", title, self.items)
        self.assertFalse((self.folder / "bad.docx").exists())
        self.assertFalse(list(self.folder.glob(".snapline-*.tmp")))

    def test_write_failure_no_unsafe_fallback(self):
        with patch("report.os.link", side_effect=OSError("Unsupported filesystem")):
            with self.assertRaises(OSError):
                report.save_new(self.dest, "", self.items)
        self.assertFalse(self.dest.exists())
        self.assertFalse(list(self.folder.glob(".snapline-*.tmp")))

    def test_only_one_winner(self):
        def attempt(title):
            try:
                report.save_new(self.dest, title, self.items)
            except FileExistsError:
                return None
            return title
        with ThreadPoolExecutor(6) as pool:
            winners = list(filter(None, pool.map(attempt, [f"winner-{n}" for n in range(12)])))
        self.assertEqual(len(winners), 1)
        with ZipFile(self.dest) as z:
            self.assertIsNone(z.testzip())
            self.assertIn(winners[0].encode(), z.read("word/document.xml"))
        self.assertFalse(list(self.folder.glob(".snapline-*.tmp")))


if __name__ == "__main__":
    unittest.main()
