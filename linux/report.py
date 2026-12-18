"""Snapline Linux: local, immutable image snapshots and editable DOCX reports."""

import hashlib
import io
import os
import secrets
import stat
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from PIL import Image, ImageOps

MAX_IMAGES = 32
MAX_TOTAL = 96 * 1024 * 1024
MAX_PIXELS = 24_000_000
MAX_SIDE = 32_768


@dataclass(frozen=True)
class Picture:
    png: bytes
    width: int
    height: int
    preview: bytes
    thumbnail: bytes
    digest: bytes
    caption: str = ""


@contextmanager
def parent_dir(path):
    """Open directories one by one. No following symlinks or resolve-then-open gaps."""
    path = Path(path)
    if not path.name or path.name == "..":
        raise ValueError("Choose a regular file")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/" if path.is_absolute() else ".", flags)
    try:
        for name in path.parent.parts[int(path.is_absolute()):]:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def as_png(image):
    buf = io.BytesIO()
    image.save(buf, "PNG", compress_level=3)
    return buf.getvalue()


def read_picture(path):
    """Decode only explicit, regular stills. Preserve no filenames or container data."""
    with parent_dir(path) as parent:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
        with os.fdopen(os.open(Path(path).name, flags, dir_fd=parent), "rb") as src:
            info = os.fstat(src.fileno())
            if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= MAX_TOTAL:
                raise ValueError("Not a regular image of an allowed size")
            # A bounded snapshot also prevents the decoder seeing subsequent file changes.
            data = src.read(MAX_TOTAL + 1)
            if len(data) != info.st_size:
                raise ValueError("Image changed while reading")
    return decode_picture(data)


def decode_picture(data):
    """Use the same size checks, privacy cleanup, and thumbnails on all ingress paths."""
    if not 0 < len(data) <= MAX_TOTAL:
        raise ValueError("Image payload outside limits")
    with Image.open(io.BytesIO(data), formats=("PNG", "JPEG")) as original:
        w, h = original.size
        if (original.format not in {"PNG", "JPEG"} or max(w, h) > MAX_SIDE
                or w * h > MAX_PIXELS or getattr(original, "n_frames", 1) != 1):
            raise ValueError("Expected one still image")
        original.load()
        ImageOps.exif_transpose(original, in_place=True)
        # Flatten on white before preview AND export. Hidden RGB under full transparency
        # and embedded EXIF/screenshots, comments, profiles, etc. must not be delivered.
        clean = Image.new("RGB", original.size, "white")
        if "A" in original.getbands() or "transparency" in original.info:
            rgba = original.convert("RGBA")
            clean.paste(rgba, mask=rgba.getchannel("A"))
        else:
            clean.paste(original.convert("RGB"))
    return prepare_picture(clean)


def prepare_picture(clean):
    """Create an immutable snapshot from an owned, metadata-free RGB raster."""
    png = as_png(clean)
    w, h = clean.size
    clean.thumbnail((800, 480), Image.Resampling.LANCZOS)
    preview = as_png(clean)
    # Precompute list-sized pixels on the import thread, never reprocess every
    # full preview during keyboard reordering. 2x accommodates HiDPI displays.
    clean.thumbnail((148, 100), Image.Resampling.LANCZOS)
    return Picture(png, w, h, preview, as_png(clean), hashlib.sha256(png).digest())


def append_images(existing, paths):
    """All or nothing: leave the current draft untouched on any error."""
    if len(existing) + len(paths) > MAX_IMAGES:
        raise ValueError("Too many pictures")
    items = list(existing)
    seen = {p.digest for p in items}
    size = sum(len(p.png) for p in items)
    for path in paths:
        image = read_picture(path)
        size += len(image.png)
        if size > MAX_TOTAL:
            raise ValueError("Too much image data")
        if image.digest in seen:
            raise ValueError("Repeated image")
        items.append(image)
        seen.add(image.digest)
    return items


REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
DRAW = "http://schemas.openxmlformats.org/drawingml/2006"
WORD = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


def heading(body, text, size):
    if any(ord(c) < 32 or 0xD800 <= ord(c) <= 0xDFFF or c in "\ufffe\uffff" for c in text):
        raise ValueError("Invalid single-line caption")
    p = ET.SubElement(body, "w:p")
    props = ET.SubElement(p, "w:pPr")
    ET.SubElement(props, "w:keepNext")
    ET.SubElement(props, "w:keepLines")
    direction = next((unicodedata.bidirectional(c) for c in text
                      if unicodedata.bidirectional(c) in {"L", "R", "AL"}), "L")
    if direction != "L":
        ET.SubElement(props, "w:bidi")
    ET.SubElement(props, "w:spacing", {"w:before": "180", "w:after": "90"})
    run = ET.SubElement(p, "w:r")
    style = ET.SubElement(run, "w:rPr")
    ET.SubElement(style, "w:b")
    ET.SubElement(style, "w:bCs")
    ET.SubElement(style, "w:color", {"w:val": "214462"})
    for tag in ("w:sz", "w:szCs"):
        ET.SubElement(style, tag, {"w:val": str(size)})
    ET.SubElement(run, "w:t", {"xml:space": "preserve"}).text = text


def picture(body, image, number, label):
    # Same A4 layout and 96 dpi ceiling as the Windows CaptureReport.
    scale = min(9525, 5_760_000 / image.width, 7_488_000 / image.height)
    cx, cy = (max(1, int(s * scale)) for s in (image.width, image.height))
    key = f"{number:03}"
    # Only internally generated integers go into the drawing template.
    p = ET.fromstring(f"""
        <w:p xmlns:w="{WORD}" xmlns:wp="{DRAW}/wordprocessingDrawing"
          xmlns:a="{DRAW}/main" xmlns:pic="{DRAW}/picture" xmlns:r="{REL}">
        <w:pPr><w:jc w:val="center"/></w:pPr>
        <w:r><w:drawing><wp:inline>
          <wp:extent cx="{cx}" cy="{cy}"/>
          <wp:docPr id="{number}" name="Step {key}"/>
          <wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>
          <a:graphic><a:graphicData uri="{DRAW}/picture"><pic:pic>
            <pic:nvPicPr><pic:cNvPr id="{number}" name="step-{key}.png"/><pic:cNvPicPr/></pic:nvPicPr>
            <pic:blipFill><a:blip r:embed="img{key}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
            <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
              <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
          </pic:pic></a:graphicData></a:graphic>
        </wp:inline></w:drawing></w:r></w:p>""")
    p.find(f".//{{{DRAW}/wordprocessingDrawing}}docPr").set("descr", label)
    body.append(p)


def validate_review(review):
    kind, value = review

    def safe(text, maximum):
        return (isinstance(text, str) and 0 < len(text) <= maximum and bool(text.strip())
                and all(ch in "\n\t" or 32 <= ord(ch) <= 0xD7FF or 0xE000 <= ord(ch) <= 0xFFFD
                        or 0x10000 <= ord(ch) <= 0x10FFFF for ch in text))

    if kind == "text" and safe(value, 10_000):
        return
    if (kind == "grid" and isinstance(value, tuple) and 2 <= len(value) <= 12
            and all(isinstance(row, tuple) and 2 <= len(row) <= 8 and len(row) == len(value[0])
                    and all(safe(cell, 160) for cell in row) for row in value)):
        return
    raise ValueError("Invalid reviewed text or table")


def editable_line(parent, text):
    paragraph = ET.SubElement(parent, "w:p")
    run = ET.SubElement(paragraph, "w:r")
    for i, chunk in enumerate(text.split("\t")):
        if i:
            ET.SubElement(run, "w:tab")
        ET.SubElement(run, "w:t", {"xml:space": "preserve"}).text = chunk


def reviewed_content(body, review):
    kind, value = review
    heading(body, "Reviewed text / 已审阅文字" if kind == "text" else "Reviewed grid / 已审阅表格", 23)
    if kind == "text":
        for line in value.split("\n"):
            editable_line(body, line)
        return
    table = ET.SubElement(body, "w:tbl")
    props = ET.SubElement(table, "w:tblPr")
    borders = ET.SubElement(props, "w:tblBorders")
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        ET.SubElement(borders, "w:" + edge, {"w:val": "single", "w:sz": "4", "w:color": "B5C1CE"})
    columns = ET.SubElement(table, "w:tblGrid")
    for _ in value[0]:
        ET.SubElement(columns, "w:gridCol", {"w:w": str(9400 // len(value[0]))})
    for r, values in enumerate(value):
        row = ET.SubElement(table, "w:tr")
        if r == 0:
            ET.SubElement(ET.SubElement(row, "w:trPr"), "w:tblHeader")
        for text in values:
            cell = ET.SubElement(row, "w:tc")
            for line in text.split("\n"):
                editable_line(cell, line)


def write_document(out, title, items, reviews=None):
    # Heading nodes use qualified names in the declared document namespace.
    root = ET.Element("w:document", {"xmlns:w": WORD})
    body = ET.SubElement(root, "w:body")
    if title.strip():
        heading(body, title.strip(), 34)
    links = ET.Element("Relationships", {"xmlns": PKG})
    with ZipFile(out, "w", compression=ZIP_DEFLATED) as doc:
        doc.writestr("[Content_Types].xml", """<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
            <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
            <Default Extension="png" ContentType="image/png"/>
            <Default Extension="xml" ContentType="application/xml"/>
            <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
            </Types>""")
        doc.writestr("_rels/.rels", f"""<Relationships xmlns="{PKG}">
            <Relationship Id="main" Type="{REL}/officeDocument" Target="word/document.xml"/>
            </Relationships>""")
        for index, item in enumerate(items, 1):
            label = f"{index:03}   {item.caption.strip()}".rstrip()
            heading(body, label, 23)
            picture(body, item, index, label)
            if reviews and item.digest in reviews:
                reviewed_content(body, reviews[item.digest])
            target = f"media/step-{index:03}.png"
            ET.SubElement(links, "Relationship", Id=f"img{index:03}",
                          Type=f"{REL}/image", Target=target)
            doc.writestr("word/" + target, item.png, compress_type=ZIP_STORED)
        section = ET.SubElement(body, "w:sectPr")
        ET.SubElement(section, "w:pgSz", {"w:w": "11906", "w:h": "16838"})
        ET.SubElement(section, "w:pgMar",
                      {"w:top": "1134", "w:bottom": "1134", "w:left": "1134",
                       "w:right": "1134", "w:header": "500", "w:footer": "500", "w:gutter": "0"})
        doc.writestr("word/_rels/document.xml.rels", ET.tostring(links, encoding="utf-8"))
        doc.writestr("word/document.xml", ET.tostring(root, encoding="utf-8"))


def save_new(path, title, items, reviews=None):
    """Never truncate a destination. Publish only a complete, owner-readable file."""
    dest = Path(path)
    if (dest.suffix.lower() != ".docx" or not 1 <= len(items) <= MAX_IMAGES
            or len({p.digest for p in items}) != len(items)
            or sum(len(p.png) for p in items) > MAX_TOTAL
            or len(title) > 120 or any(len(p.caption) > 180 for p in items)):
        raise ValueError("Invalid report or destination")
    if reviews:
        if not set(reviews).issubset({p.digest for p in items}):
            raise ValueError("OCR review is not bound to a current image")
        for review in reviews.values():
            validate_review(review)
    with parent_dir(dest) as parent:
        stage = f".snapline-{secrets.token_hex(16)}.tmp"
        fd = os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=parent)
        try:
            with os.fdopen(fd, "wb") as out:
                write_document(out, title, items, reviews)
                out.flush()
                os.fsync(out.fileno())
            os.link(stage, dest.name, src_dir_fd=parent, dst_dir_fd=parent, follow_symlinks=False)
        finally:
            os.unlink(stage, dir_fd=parent)
