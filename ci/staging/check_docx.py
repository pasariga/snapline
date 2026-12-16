"""One semantic contract for Snapline's two DOCX exporters; synthetic reports only."""
import io
import sys
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree import ElementTree as ET
from zipfile import ZipFile

from PIL import Image
from PIL.PngImagePlugin import PngInfo


TITLE = "Offline walkthrough"
CAPTIONS = ("Start <sample> & inspect", "实验记录 · 中文", 'Result "42"')
DIMENSIONS = ((1100, 440), (1200, 430), (800, 1280))
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
NS = {
    "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
    "wp": "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}
MARKER = "private-synthetic-source"


def make_linux_fixture(folder):
    from linux.report import append_images, save_new
    paths = []
    for i, dims in enumerate(DIMENSIONS):
        path = folder / f"{MARKER}-{i}.png"
        meta = PngInfo()
        meta.add_text("Comment", MARKER)
        Image.new("RGB", dims, ("blue", "red", "green")[i]).save(path, pnginfo=meta)
        paths.append(path)
    # Import in a different order to catch sort-by-source regressions.
    last, first, second = append_images([], [paths[2], paths[0], paths[1]])
    images = [replace(item, caption=text) for item, text in zip((first, second, last), CAPTIONS)]
    dest = folder / "report.docx"
    save_new(dest, TITLE, images)
    return dest


def check(path):
    # Deliberately follow relationships like a reader, not merely the ZIP entry order.
    with ZipFile(path) as z:
        expected = {"[Content_Types].xml", "_rels/.rels", "word/document.xml",
                    "word/_rels/document.xml.rels"}
        expected.update(f"word/media/step-{i:03d}.png" for i in range(1, 4))
        assert len(z.namelist()) == len(expected) and set(z.namelist()) == expected
        for name in expected:
            assert MARKER.encode() not in z.read(name)
        root = ET.fromstring(z.read("_rels/.rels"))
        assert len(root) == 1 and root[0].get("Type") == f"{REL}/officeDocument"
        assert root[0].get("Target") == "word/document.xml" and not root[0].get("TargetMode")
        media = ET.fromstring(z.read("word/_rels/document.xml.rels"))
        assert len(media) == 3
        by_id = {}
        for rel in media:
            assert rel.get("Type") == f"{REL}/image" and not rel.get("TargetMode")
            by_id[rel.attrib["Id"]] = rel.attrib["Target"]
        body = ET.fromstring(z.read("word/document.xml")).find("w:body", NS)
        paras = body.findall("w:p", NS)
        assert len(paras) == 7 and paras[0].find(".//w:t", NS).text == TITLE
        for i, (dims, text) in enumerate(zip(DIMENSIONS, CAPTIONS), 1):
            label = f"{i:03d}   {text}"
            caption, figure = paras[2*i-1:2*i+1]
            assert caption.find(".//w:t", NS).text == label
            assert figure.find(".//wp:docPr", NS).get("descr") == label
            ref, = figure.findall(".//a:blip", NS)
            target = by_id[ref.attrib[f"{{{REL}}}embed"]]
            assert target == f"media/step-{i:03d}.png"
            with Image.open(io.BytesIO(z.read("word/" + target))) as image:
                image.load()
                assert image.format == "PNG" and image.size == dims
            extent = figure.find(".//wp:extent", NS)
            cx, cy = int(extent.attrib["cx"]), int(extent.attrib["cy"])
            assert 0 < cx <= 5_760_000 and 0 < cy <= 7_488_000
            assert abs(cx / cy - dims[0] / dims[1]) < 0.00001


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Keep Python assertions enabled for this contract.")
    if sys.argv[1:] == ["--linux"]:
        with TemporaryDirectory() as tmp:
            check(make_linux_fixture(Path(tmp)))
    elif len(sys.argv) == 2:
        check(Path(sys.argv[1]))
    else:
        raise SystemExit("Expected --linux or the synthetic Windows report.docx path")
    print("DOCX: three caption/alt-text/relationship/image pairs in expected order.")
