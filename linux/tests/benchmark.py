"""Run in a fresh process. Includes generated fixture memory, not compositor latency."""
import json
import os
from pathlib import Path
import resource
import statistics
import sys
import tempfile
import time
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snapline as ui


def capture(path, n):
    image = Image.new("RGB", (1920, 1080), "#fafcff")
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((36, 36, 1884, 1044), 32, "white")
    draw.text((88, 88), f"Generated sample {n+1}", font=ImageFont.load_default(size=42), fill="#15395c")
    for j in range(12):
        width = 200 + (j + 1) * (n + 21) * 23 % 1410
        y = 172 + 66 * j
        draw.rectangle((98, y, width, y + 48), fill=("#2768a6", "#f9c558", "#44b29d")[j % 3])
    image.save(path)


def wait_for_job(app, editor):
    deadline = time.perf_counter() + 60
    while editor.job is not None:
        app.processEvents()
        if time.perf_counter() > deadline:
            raise TimeoutError()
        time.sleep(.005)
    app.processEvents()


def measure(root):
    files = [root / f"sample-{n + 1}.png" for n in range(32)]
    for i, path in enumerate(files):
        capture(path, i)
    app = ui.W.QApplication([])
    editor = ui.open_editor([])
    app.processEvents()
    start = time.perf_counter()
    editor.import_files(files)
    wait_for_job(app, editor)
    loaded = time.perf_counter()
    assert len(editor.items) == 32
    editor.steps.setCurrentRow(31)
    app.processEvents()
    samples = []
    for i in range(20):
        begin = time.perf_counter()
        (editor.up if i % 2 == 0 else editor.down).click()
        app.processEvents()
        samples.append((time.perf_counter() - begin) * 1000)
        assert editor.steps.currentRow() == (30 if i % 2 == 0 else 31)
    before_save = time.perf_counter()
    out = root / "report.docx"
    editor.launch(ui.save_new, out, "32 × 1920 × 1080", tuple(editor.items))
    wait_for_job(app, editor)
    saved = time.perf_counter()
    assert not editor.dirty and out.exists()
    with ZipFile(out) as z:
        assert len(z.namelist()) == 36 and z.testzip() is None
    print(json.dumps(dict(
        count=32, dimensions=[1920, 1080], import_s=round(loaded - start, 3),
        moves=len(samples), median_move_ms=round(statistics.median(samples), 2),
        max_move_ms=round(max(samples), 2), save_ms=round((saved - before_save) * 1000),
        rss_peak_including_fixture_generation_KiB=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        docx_bytes=out.stat().st_size)))
    editor.close()


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temp:
        measure(Path(temp))
