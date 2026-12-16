"""Dependency-free checks using generated, non-personal PNGs."""
import base64
import html.parser
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib
from xml.etree import ElementTree as ET
from zipfile import ZipFile


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data)))


def png(color, comment=False, width=64, height=32):
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)) +
            (chunk(b"tEXt", b"Comment\x00fake_private_note") if comment else b"") +
            chunk(b"IDAT", zlib.compress((b"\0" + bytes(color) * width) * height)) +
            chunk(b"IEND", b""))


class Reader(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.images, self.tags, self.attrs = [], [], []

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        self.attrs.append(dict(attrs))
        if tag == "img":
            prefix = "data:image/png;base64,"
            url = dict(attrs)["src"]
            assert url.startswith(prefix)
            self.images.append(base64.b64decode(url[len(prefix):], validate=True))
        for name, _ in attrs:
            assert not name.startswith("on") and name != "href"


exe, directory = sys.argv[1:]
root = Path(directory)
red, blue = png((230, 65, 90)), png((30, 80, 204))
(root / "one.png").write_bytes(red)
(root / "two.png").write_bytes(blue)
(root / "with-metadata.png").write_bytes(png((230, 65, 90), True))
colors = [("blue", (0, 0, 255), 1100, 440), ("red", (255, 0, 0), 1200, 430),
          ("green", (0, 128, 0), 800, 1280)]
fixtures = []
for name, color, width, height in colors:
    fixtures.append(png(color, width=width, height=height))
    (root / f"private-synthetic-source-{name}.png").write_bytes(fixtures[-1])
subprocess.run([exe, directory], check=True)
if sys.platform == "darwin":
    thumb = (root / "thumbnail.png").read_bytes()
    w, h = struct.unpack(">II", thumb[16:24])
    assert 0 < w < h <= 220
    fresh = (root / "fresh.png").read_bytes()
    assert fresh.startswith(red[:8]) and b"fake_private_note" not in fresh
for name, direction in (("report.html", "rtl"), ("race.html", "ltr")):
    page = (root / name).read_text(encoding="utf-8")
    parser = Reader()
    parser.feed(page)
    parser.close()
    assert "script" not in parser.tags
    assert parser.images == [blue, red]
    assert parser.attrs[0]["dir"] == direction
    assert all(name not in page for name in (directory, "one.png", "two.png", "fake_private_note"))
    assert "default-src 'none'; img-src data:" in page
    assert "图二 &amp; &lt;script&gt;" in page and "first 🧪" in page
    assert re.findall(r"<strong>(\d+)</strong>", page) == ["1", "2"]
    assert page.endswith("</body></html>\n")
assert (root / "one.png").read_bytes() == red
assert (root / "two.png").read_bytes() == blue

source = Path("Sources/Snapline")
keys = set(re.findall(r'\bL\("([^"]+)"\)', (source / "ReportWindow.swift").read_text()))
menu = "Create picture report…"
assert f'L("{menu}")' in (source / "AppDelegate.swift").read_text()
keys.add(menu)
for lang in ("en", "ar"):
    strings = (source / "Resources" / (lang + ".lproj") / "Localizable.strings").read_text()
    for key in keys:
        assert len(re.findall(r'^"' + re.escape(key) + r'" = ".+";', strings, re.M)) == 1, key
print(f"Both reports: embedded PNG order, captions, CSP, input preservation; {len(keys)} bilingual strings")


# Parse the package as a reader: resolve each drawing's image relationship
# and inspect its bytes, not the storage order of the ZIP members.
ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
      "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
      "a": "http://schemas.openxmlformats.org/drawingml/2006/main"}
rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def verify_docx(filename, heading, labels, images, rtl=False):
    path = root / filename
    assert path.stat().st_mode & 0o077 == 0
    with ZipFile(path) as archive:
        assert archive.testzip() is None
        parts = {"[Content_Types].xml", "_rels/.rels", "word/document.xml",
                 "word/_rels/document.xml.rels"}
        parts.update(f"word/media/step-{i+1:03d}.png" for i in range(len(labels)))
        assert len(archive.namelist()) == len(parts) and set(archive.namelist()) == parts
        for part in parts:
            assert b"private-synthetic-source" not in archive.read(part)
        links = ET.fromstring(archive.read("word/_rels/document.xml.rels"))
        assert len(links) == len(labels)
        assert all(item.get("Type") == rel + "/image" and not item.get("TargetMode") for item in links)
        targets = {item.get("Id"): item.get("Target") for item in links}
        document = ET.fromstring(archive.read("word/document.xml"))
        paragraphs = document.findall("w:body/w:p", ns)
        if heading:
            assert paragraphs.pop(0).find(".//w:t", ns).text == heading
        assert len(paragraphs) == 2 * len(labels)
        for i, (label, image) in enumerate(zip(labels, images)):
            paragraph, picture = paragraphs[2*i:2*i+2]
            assert paragraph.find(".//w:t", ns).text == label
            assert (paragraph.find(".//w:bidi", ns) is not None) == rtl
            assert picture.find(".//wp:docPr", ns).get("descr") == label
            ref = picture.find(".//a:blip", ns).attrib[f"{{{rel}}}embed"]
            assert targets[ref] == f"media/step-{i+1:03d}.png"
            assert archive.read("word/" + targets[ref]) == image
            extent = picture.find(".//wp:extent", ns)
            cx, cy = int(extent.get("cx")), int(extent.get("cy"))
            w, h = struct.unpack(">II", image[16:24])
            assert 0 < cx <= 5760000 and 0 < cy <= 7488000
            assert abs(cx / cy - w / h) < 0.00001


verify_docx("report.docx", "Offline walkthrough",
            ["001   Start <sample> & inspect", "002   实验记录 · 中文", '003   Result "42"'], fixtures)
verify_docx("race.docx", "changed",
            ['001   图二 & <script>alert("x")</script> صاحب', "002   أهلا 文本� & \"'"], [blue, red], True)
verify_docx("max.docx", "", [f"{i:03d}" for i in range(1, 33)], [red] * 32)
assert (root / "report.docx").read_bytes() == (root / "same.DOCX").read_bytes()
print("DOCX: valid ZIP/CRC, matching captions, RTL, image contents, sizing and deterministic output")
verify_docx("mixed.docx", "changed",
            ['001   图二 & <script>alert("x")</script> صاحب', "002   first 🧪", "003", "004"],
            [blue, red, blue, red])
