"""Dependency-free checks using generated, non-personal PNGs."""
import base64
import html.parser
from pathlib import Path
import re
import struct
import subprocess
import sys
import zlib


def chunk(kind, data):
    return (struct.pack(">I", len(data)) + kind + data +
            struct.pack(">I", zlib.crc32(kind + data)))


def png(color, comment=False):
    return (b"\x89PNG\r\n\x1a\n" +
            chunk(b"IHDR", struct.pack(">IIBBBBB", 64, 32, 8, 2, 0, 0, 0)) +
            (chunk(b"tEXt", b"Comment\x00fake_private_note") if comment else b"") +
            chunk(b"IDAT", zlib.compress((b"\0" + bytes(color) * 64) * 32)) +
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
subprocess.run([exe, directory], check=True)
if sys.platform == "darwin":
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
