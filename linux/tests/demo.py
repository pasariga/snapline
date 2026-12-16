"""Reproducible, offscreen demo. Only the chooser destination is substituted."""
import os
from pathlib import Path
import sys
from unittest.mock import patch

from PIL import Image, ImageDraw, ImageFont

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import snapline as ui


def make_fixture(path, number):
    bg = "#f2f6fa"
    image = Image.new("RGB", (1000, 480), bg)
    d = ImageDraw.Draw(image)
    heading = ImageFont.load_default(size=32)
    small = ImageFont.load_default(size=21)
    d.rounded_rectangle((12, 12, 987, 467), radius=22, fill="white")
    d.text((44, 44), "Sample workspace   /   Weekly review", fill="#1d4162", font=heading)
    d.text((45, 105), "Illustrative data   /   Sessions by weekday", fill="#627386", font=small)
    for i, (label, value) in enumerate(zip(("Mon", "Tue", "Wed", "Thu", "Fri"), (8, 13, 21, 15, 9))):
        y = 165 + 55 * i
        d.text((45, y + 3), label, fill="#20364c", font=small)
        d.rounded_rectangle((130, y, 915, y + 34), radius=7, fill=bg)
        if number >= 2:
            d.rounded_rectangle((130, y, 130 + value * 34, y + 34), radius=7,
                                fill="#1a9277" if i == 2 and number == 3 else "#3072c3")
            d.text((143 + value * 34, y + 4), str(value), fill="#20364c", font=small)
    image.save(path)


def demo(folder):
    folder.mkdir(exist_ok=False)
    files = [str(folder / f"Sample-{n}.png") for n in (1, 2, 3)]
    for n, path in enumerate(files, 1):
        make_fixture(path, n)
    # Exercise main, including its QApplication, real event loop and argument import.
    captures = [files[0], files[2], files[1]]
    zh = ui.C.QLocale.system().name().startswith("zh")
    texts = ["打开工作区", "检查每日数据", "标记最高值"] if zh else [
        "Open the workspace", "Inspect activity", "Highlight the peak"]
    target = folder / "Snapline-sample.docx"
    stage = [0]
    failures = []
    main = ui.open_editor

    def launch(paths):
        w = main(paths)

        def tick():
            if w.job is not None:
                return
            try:
                if stage[0] == 0:
                    assert len(w.items) == 3
                    w.title.setText("如何查看每周活动" if zh else "How to review weekly activity")
                    w.steps.setCurrentRow(2)
                    w.up.click()
                    for i, text in enumerate(texts):
                        w.steps.setCurrentRow(i)
                        w.caption.setText(text)
                    w.steps.setFocus()
                    stage[0] = 1
                elif stage[0] == 1:
                    assert w.grab().save(str(folder / "Snapline-Linux.png"))
                    with patch.object(ui.W.QFileDialog, "getSaveFileName", return_value=(str(target), "")):
                        w.save.click()
                    stage[0] = 2
                else:
                    assert w.message.objectName() == "success" and target.exists()
                    timer.stop()
                    w.close()
            except Exception as exc:
                failures.append(exc)
                ui.W.QApplication.quit()
        timer = ui.C.QTimer(w)
        timer.timeout.connect(tick)
        timer.start(40)
        ui.C.QTimer.singleShot(12_000, ui.W.QApplication.quit)
        return w

    with patch.object(ui, "open_editor", launch), patch.object(sys, "argv", ["snapline.py", *captures]):
        result = ui.main()
    if failures:
        raise failures[0]
    assert result == 0 and target.exists()


if __name__ == "__main__":
    demo(Path(sys.argv[1]))
