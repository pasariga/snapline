"""Run: python tests/CaptureReport/verify.py [new-output-folder]. Needs .NET 10, Pillow and python-docx."""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from PIL import Image, ImageDraw

here = Path(__file__).resolve().parent
dest = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path(tempfile.mkdtemp()) / "export"
dest.mkdir(exist_ok=False)
images = [(1200, 430), (800, 1280), (1100, 440), (220, 300)]
digests = []
for i, (width, height) in enumerate(images, 1):
    picture = Image.new("RGB", (width, height), "#f2f5fa")
    draw = ImageDraw.Draw(picture)
    draw.rounded_rectangle((38, 30, width-38, height-30), radius=22, fill="white")
    draw.rectangle((60, 60, width-60, 106), fill="#214462")
    draw.text((80, 74), f"Synthetic capture {i}", fill="white")
    for j in range(4):
        y = 144 + 34*j
        draw.rectangle((70, y, 70 + int((width-150) * ((j+i) % 4+1) / 4), y+18),
                       fill=("#208576", "#ebaf5f", "#5670b1", "#c76366")[j])
    path = dest / f"fixture{i}.png"
    picture.save(path)
    digests.append(hashlib.sha256(path.read_bytes()).digest())

subprocess.run(["dotnet", "run", "--project", str(here), "-c", "Release", "--", str(dest)], check=True)
report = dest / "report.docx"
doc = Document(report)
assert [p.text for p in doc.paragraphs if p.text] == [
    "Offline walkthrough", "001   Start <sample> & inspect", "002   实验记录 · 中文", '003   Result "42"']
assert len(doc.inline_shapes) == 3
for shape, i in zip(doc.inline_shapes, (3, 1, 2)):
    width, height = images[i-1]
    assert 0 < shape.width <= 5_760_000 and 0 < shape.height <= 7_488_000
    assert abs(shape.width / shape.height - width / height) < 0.00001
assert not any(rel.is_external for rel in doc.part.rels.values())
with ZipFile(report) as z:
    assert z.testzip() is None
    assert len(z.namelist()) == 7 and len(set(z.namelist())) == 7
    for name in z.namelist():
        assert b"fixture" not in z.read(name) and str(dest).encode() not in z.read(name)
    assert [hashlib.sha256(z.read(f"word/media/step-{i:03d}.png")).digest() for i in (1,2,3)] == [
        digests[2], digests[0], digests[1]]
assert [hashlib.sha256((dest / f"fixture{i}.png").read_bytes()).digest() for i in range(1,5)] == digests
rtl = Document(dest / "rtl.docx")
assert rtl.paragraphs[0].text == "تجربة" and "w:bidi" in rtl.paragraphs[0]._p.xml
print("python-docx: ordered captions and images, dimensions, no extra media, no external links, untouched fixtures and RTL passed.")
