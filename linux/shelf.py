"""A session-only screenshot rack. Clipboard monitoring is explicitly opt-in."""
import os
from pathlib import Path
import sys

from PIL import Image

try:
    from PySide6 import QtCore as C, QtGui as G, QtWidgets as W
except ModuleNotFoundError as exc:
    if exc.name != "PySide6":
        raise
    from PySide2 import QtCore as C, QtGui as G, QtWidgets as W

from report import MAX_IMAGES, MAX_PIXELS, MAX_SIDE, MAX_TOTAL, decode_picture, prepare_picture, read_picture

CAPACITY = 8
BYTE_LIMIT = 32 * 1024 * 1024


def t(en, zh):
    return zh if C.QLocale.system().name().startswith("zh") else en


def is_wayland_session(qpa, session_type):
    """Use the actual Qt backend; also gate XWayland when the session identifies it."""
    backend = qpa.casefold()
    return backend.startswith("wayland") or (
        backend == "xcb" and session_type.strip().casefold() == "wayland"
    )


def eligible(mime, allow_file=False):
    if mime is None:
        return False
    formats = mime.formats()
    if any("passwordmanagerhint" in fmt.lower() for fmt in formats):
        return False
    if mime.hasUrls():
        if not allow_file:
            return False
        urls = mime.urls()
        return len(urls) == 1 and urls[0].isLocalFile() and not urls[0].host()
    return any(fmt in formats for fmt in ("image/png", "image/jpeg", "application/x-qt-image"))


def payload(mime, allow_file=False):
    """Read just the image; never follow a clipboard URL or inspect clipboard text."""
    if not eligible(mime, allow_file):
        return None
    if mime.hasUrls():
        return Path(mime.urls()[0].toLocalFile())
    for fmt in ("image/png", "image/jpeg"):
        if mime.hasFormat(fmt):
            data = mime.data(fmt)
            if 0 < data.size() <= MAX_TOTAL:
                return bytes(data)
            return None
    image = mime.imageData()
    if isinstance(image, G.QPixmap):
        image = image.toImage()
    if (isinstance(image, G.QImage) and not image.isNull()
            and max(image.width(), image.height()) <= MAX_SIDE
            and image.width() * image.height() <= MAX_PIXELS
            and image.sizeInBytes() <= MAX_TOTAL):
        return image.copy()  # detach from the clipboard provider on the GUI thread
    return None


def normalize(source):
    if isinstance(source, Path):
        return read_picture(source)
    if isinstance(source, G.QImage):
        # Native clipboard pixels were already decoded by Qt. Avoid a redundant
        # full-size PNG encode/decode. Keep the QImage alive until the RGB copy
        # is complete. RGBA8888 is byte-ordered, including on big-endian hosts.
        if (source.isNull() or max(source.width(), source.height()) > MAX_SIDE
                or source.width() * source.height() > MAX_PIXELS
                or source.sizeInBytes() > MAX_TOTAL):
            raise ValueError("Invalid clipboard raster")
        if source.format() == G.QImage.Format_RGB32 and sys.byteorder == "little":
            clean = Image.frombytes("RGB", (source.width(), source.height()), source.constBits(),
                                    "raw", "BGRX", source.bytesPerLine(), 1)
            return prepare_picture(clean)
        rgba = source.convertToFormat(G.QImage.Format_RGBA8888)
        with Image.frombuffer("RGBA", (rgba.width(), rgba.height()), rgba.constBits(),
                              "raw", "RGBA", rgba.bytesPerLine(), 1) as view:
            if source.hasAlphaChannel():
                clean = Image.new("RGB", view.size, "white")
                clean.paste(view, mask=view)
            else:
                clean = view.convert("RGB")
        del rgba
        return prepare_picture(clean)
    return decode_picture(source)


def drag_data(picture):
    # Copy pixels only: no file path, temporary file, remote URL, or report metadata.
    mime = C.QMimeData()
    mime.setData("image/png", picture.png)
    mime.setImageData(G.QImage.fromData(picture.png, "PNG"))
    return mime


class Cards(W.QListWidget):
    def __init__(self, shelf):
        super().__init__()
        self.shelf = shelf
        self.setViewMode(W.QListView.IconMode)
        self.setMovement(W.QListView.Static)
        self.setWrapping(False)
        self.setIconSize(C.QSize(122, 77))
        self.setGridSize(C.QSize(147, 112))
        self.setHorizontalScrollMode(W.QAbstractItemView.ScrollPerPixel)
        self.setVerticalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
        self.setFixedHeight(145)
        self.setDragDropMode(W.QAbstractItemView.DragOnly)
        self.setAccessibleName(t("Temporary screenshots", "临时截图"))

    def startDrag(self, actions):
        i = self.currentRow()
        if i < 0 or self.shelf.busy:
            return
        self.shelf.dragging = True
        self.shelf.collapse_timer.stop()
        drag = G.QDrag(self)
        try:
            drag.setMimeData(drag_data(self.shelf.pictures[i]))
            drag.setPixmap(self.item(i).icon().pixmap(110, 68))
            run = drag.exec if hasattr(drag, "exec") else drag.exec_
            run(C.Qt.CopyAction)
        finally:
            drag.deleteLater()
            self.shelf.dragging = False
            self.shelf.resume_pending()
            self.shelf.leave()


class Decoder(C.QThread):
    def __init__(self, source):
        super().__init__()
        self.source, self.result = source, None

    def run(self):
        try:
            self.result = normalize(self.source)
        except Exception:
            # Malformed input is not an application error. Never log clipboard data.
            pass
        finally:
            self.source = None


NIGHT = """
QWidget#rack {background: #172233;}
QLabel, QCheckBox {color: #e0ebfc;}
QLabel#helper {color: #bdcfe6;}
QListWidget, QPushButton {background: #233347; border-color: #456080; color: #edf5ff;}
QListWidget::item:selected, QPushButton:hover {background: #365678; color: white;}
QListWidget::item:!selected:hover {background: #2e4056;}
QPushButton:disabled, QPushButton#primary:disabled {background: #283546; color: #a2afc0;}
"""


class BatchReview(W.QDialog):
    """Review immutable snapshots; keyboard highlight is not export consent."""

    def __init__(self, editor, pictures):
        super().__init__(editor)
        self.setWindowTitle(t("Choose screenshots", "批量选图"))
        self.setStyleSheet("QDialog {background: #f3f6fa;} QLabel {color:#20364c;}")
        self.resize(750, 455)
        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(18, 16, 18, 16)
        layout.setSpacing(12)
        layout.addWidget(W.QLabel(t(
            "Oldest first · Check the pictures to append. Clipboard watching is off.",
            "按加入截图架的先后排列。勾选要追加到报告的图片。剪贴板监听已关闭。")))
        row = W.QHBoxLayout()
        self.listing = W.QListWidget()
        self.listing.setAccessibleName(t("Pictures to append", "选择要追加的图片"))
        self.listing.setIconSize(C.QSize(68, 44))
        self.listing.setMinimumWidth(260)
        self.listing.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
        row.addWidget(self.listing, 2)
        self.preview = W.QLabel()
        self.preview.setObjectName("preview")
        self.preview.setAlignment(C.Qt.AlignCenter)
        self.preview.setMinimumSize(260, 166)
        self.preview.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)
        row.addWidget(self.preview, 3)
        layout.addLayout(row, 1)
        self.summary = W.QLabel()
        buttons = W.QHBoxLayout()
        buttons.addWidget(self.summary)
        buttons.addStretch()
        cancel = W.QPushButton(t("Cancel", "取消"))
        cancel.clicked.connect(self.reject)
        cancel.setDefault(True)
        buttons.addWidget(cancel)
        self.append = W.QPushButton(t("Add and review", "添加并审阅"))
        self.append.setObjectName("primary")
        self.append.setAutoDefault(False)
        self.append.clicked.connect(self.accept)
        buttons.addWidget(self.append)
        layout.addLayout(buttons)

        self.pictures = tuple(reversed(pictures))
        existing = {p.digest for p in editor.items}
        self.slots_left = MAX_IMAGES - len(editor.items)
        self.bytes_left = MAX_TOTAL - sum(len(p.png) for p in editor.items)
        for n, picture in enumerate(self.pictures, 1):
            icon = G.QPixmap()
            icon.loadFromData(picture.thumbnail)
            included = picture.digest in existing
            label = (t("In report", "报告已有") if included
                     else f"{picture.width} × {picture.height}")
            item = W.QListWidgetItem(G.QIcon(icon), f"{n:02}   {label}")
            if included:
                item.setFlags(C.Qt.NoItemFlags)
            else:
                item.setCheckState(C.Qt.Unchecked)
            self.listing.addItem(item)
        self.listing.itemChanged.connect(self.update_total)
        self.listing.currentRowChanged.connect(self.show_picture)
        self.listing.setCurrentRow(next((i for i, p in enumerate(self.pictures)
                                         if p.digest not in existing), -1))
        self.update_total()

    def chosen(self):
        return tuple(p for i, p in enumerate(self.pictures)
                     if self.listing.item(i).checkState() == C.Qt.Checked)

    def update_total(self):
        chosen = self.chosen()
        fits = (len(chosen) <= self.slots_left
                and sum(len(p.png) for p in chosen) <= self.bytes_left)
        self.append.setEnabled(bool(chosen) and fits)
        self.summary.setText(t(f"{len(chosen)} selected · {self.slots_left} slots free",
                               f"已选 {len(chosen)} 张 · 报告还可容纳 {self.slots_left} 张")
                             if fits else t("Over report limit. Choose fewer.", "超出报告上限，请减少勾选。"))

    def show_picture(self):
        i = self.listing.currentRow()
        if i >= 0:
            image = G.QPixmap()
            image.loadFromData(self.pictures[i].preview)
            box = (self.preview.size() - C.QSize(16, 16)).boundedTo(image.size())
            self.preview.setPixmap(image.scaled(box, C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation))
        else:
            self.preview.setText(t("All pictures already in report.", "截图都已在报告中。"))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.show_picture()


class Shelf(W.QWidget):
    def __init__(self, editor):
        super().__init__()
        self.editor = editor
        self.manual_clipboard = is_wayland_session(
            W.QApplication.platformName(), os.environ.get("XDG_SESSION_TYPE", "")
        )
        self.pictures = []
        self.job = None
        self.dragging = False
        self.reading = False
        self.session = 0
        self.watching = False
        self.pending = False
        self.collapse_timer = C.QTimer(self)
        self.collapse_timer.setSingleShot(True)
        self.collapse_timer.timeout.connect(self.auto_fold)
        self.timer = C.QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.changed_image)

        layout = W.QVBoxLayout(self)
        layout.setContentsMargins(14, 10, 14, 10)
        layout.setSpacing(8)
        bar = W.QHBoxLayout()
        self.counter = W.QLabel()
        self.watch = W.QPushButton(t("Watch images", "监听图片"))
        self.watch.setCheckable(True)
        self.watch.setStyleSheet("QPushButton:checked {background:#995324; color:white;}")
        self.watch.toggled.connect(self.toggle)
        if self.manual_clipboard:
            self.watch.setText(t("Wayland: paste only", "Wayland：仅手动粘贴"))
            self.watch.setToolTip(self.manual_hint())
            self.watch.setEnabled(False)
        self.paste = W.QPushButton(t("Paste image", "粘贴图片"))
        self.paste.setShortcut("Ctrl+V")
        self.paste.clicked.connect(self.paste_once)
        self.fold = W.QPushButton()
        self.fold.clicked.connect(lambda: self.set_folded(not self.body.isHidden()))
        self.report = W.QPushButton()
        self.report.clicked.connect(lambda: editor.mode(False))
        bar.addWidget(self.counter)
        bar.addStretch()
        for widget in (self.watch, self.paste, self.fold, self.report):
            bar.addWidget(widget)
        layout.addLayout(bar)
        self.body = W.QWidget()
        body = W.QVBoxLayout(self.body)
        body.setContentsMargins(0, 0, 0, 0)
        self.cards = Cards(self)
        self.cards.currentRowChanged.connect(self.selection)
        self.cards.itemActivated.connect(self.add_selected)
        body.addWidget(self.cards)
        self.fade = W.QGraphicsOpacityEffect(self.cards)
        self.fade.setEnabled(False)
        self.fade.setOpacity(1.0)
        self.cards.setGraphicsEffect(self.fade)
        self.arrival = C.QPropertyAnimation(self.fade, b"opacity", self)
        self.arrival.setDuration(135)
        self.arrival.setStartValue(0.78)
        self.arrival.setEndValue(1.0)
        self.arrival.finished.connect(lambda: self.fade.setEnabled(False))
        controls = W.QHBoxLayout()
        self.add = W.QPushButton(t("Add to report", "加入报告"))
        self.add.setObjectName("primary")
        self.add.clicked.connect(self.add_selected)
        self.batch = W.QPushButton(t("Choose…", "批量选图…"))
        self.batch.setToolTip(t("Append checked pictures, oldest first. Stops watching.",
                                "勾选图片，按加入截图架的先后追加到报告。将停止监听。"))
        self.batch.clicked.connect(self.choose_many)
        self.remove = W.QPushButton(t("Remove", "移除"))
        self.remove.clicked.connect(self.remove_selected)
        self.clear = W.QPushButton(t("Clear shelf", "清空截图架"))
        self.clear.clicked.connect(self.clear_all)
        for widget in (self.add, self.batch, self.remove, self.clear):
            controls.addWidget(widget)
        controls.addStretch()
        self.auto = W.QCheckBox(t("Auto-fold", "自动收起"))
        self.auto.toggled.connect(self.arm)
        self.dark = W.QCheckBox(t("Dark", "深色"))
        self.dark.toggled.connect(editor.restyle)
        controls.addWidget(self.auto)
        controls.addWidget(self.dark)
        body.addLayout(controls)
        self.status = W.QLabel()
        self.status.setObjectName("helper")
        self.status.setWordWrap(True)
        self.status.setTextFormat(C.Qt.PlainText)
        body.addWidget(self.status)
        layout.addWidget(self.body)
        self.fold.setText(t("Fold", "收起"))
        self.update_counts()
        self.selection(-1)
        self.status.setText(self.manual_hint() if self.manual_clipboard else t(
            "Drop one picture or paste it. Drag a card to an image-aware app.",
            "拖入一张图片或粘贴图片。可将卡片拖至支持接收图片的应用。"))

    @staticmethod
    def manual_hint():
        return t("On Wayland, use Paste image (Ctrl+V) or drop a picture. Automatic watching is off.",
                 "在 Wayland 下，请按 Ctrl+V 粘贴图片，或拖入图片。不自动监听剪贴板。")

    @property
    def busy(self):
        return self.job is not None or self.dragging or self.reading

    def arm(self, enabled):
        if enabled:
            self.leave()
        else:
            self.collapse_timer.stop()

    def leave(self):
        if self.auto.isChecked() and not self.body.isHidden() and self.isVisible():
            self.collapse_timer.start(2500)

    def auto_fold(self):
        if (self.auto.isChecked() and not self.editor.underMouse() and not self.dragging
                and self.isVisible() and not W.QApplication.activeModalWidget()):
            self.set_folded(True)

    def set_folded(self, folded):
        self.body.setVisible(not folded)
        self.fold.setText(t("Expand", "展开") if folded else t("Fold", "收起"))
        self.editor.fit_shelf()

    def update_counts(self):
        self.counter.setText(f"Snapline   {len(self.pictures)}/{CAPACITY}")
        self.report.setText(t("Report", "报告") + f" ({len(self.editor.items)})")
        self.batch.setEnabled(bool(self.pictures) and not self.busy)
        self.clear.setEnabled(bool(self.pictures) or self.job is not None or self.watch.isChecked())

    def selection(self, index):
        self.add.setEnabled(index >= 0)
        self.remove.setEnabled(index >= 0)

    def refresh(self, index):
        self.cards.clear()
        for p in self.pictures:
            pixmap = G.QPixmap()
            pixmap.loadFromData(p.thumbnail)
            self.cards.addItem(W.QListWidgetItem(G.QIcon(pixmap), f"{p.width} × {p.height}"))
        self.cards.setCurrentRow(index)
        self.update_counts()

    def remove_selected(self):
        i = self.cards.currentRow()
        if i >= 0:
            self.pictures.pop(i)
            self.refresh(min(i, len(self.pictures) - 1))

    def clear_all(self):
        self.stop()
        self.pictures.clear()
        self.refresh(-1)
        self.status.setText(t("Shelf cleared. Report unchanged.", "已清空截图架，报告不受影响。"))

    def add_selected(self):
        i = self.cards.currentRow()
        if i >= 0:
            if self.editor.add_snapshots((self.pictures[i],)):
                self.status.setText(t("Added to report. Open Report to edit captions and order.",
                                      "已加入报告。打开报告可编辑图注和顺序。"))
            else:
                self.status.setText(t("Already included or report full.", "报告已有此图或已满。"))
            self.update_counts()

    def choose_many(self):
        if self.busy or self.editor.job or not self.pictures:
            return
        self.stop()
        review = BatchReview(self.editor, self.pictures)
        try:
            run = review.exec if hasattr(review, "exec") else review.exec_
            if run() != W.QDialog.Accepted:
                return
            if not self.editor.add_snapshots(review.chosen()):
                self.status.setText(t("Nothing added. Check duplicates or report limits.",
                                      "未添加，请检查重复图片或报告容量。"))
                return
            self.update_counts()
            self.editor.mode(False)
            self.editor.steps.setFocus()
        finally:
            review.deleteLater()

    def toggle(self, enabled):
        # The core Wayland protocol can re-offer an existing image on focus.
        # Such an offer is not evidence of a new copy after consent.
        if self.manual_clipboard:
            blocked = self.watch.blockSignals(True)
            self.watch.setChecked(False)
            self.watch.blockSignals(blocked)
            return
        clipboard = W.QApplication.clipboard()
        if enabled:
            before = self.session
            answer = W.QMessageBox.question(
                self, "Snapline", t(
                    "Collect newly copied images from any app, including private images? "
                    "Up to 8 are kept in memory, not added to reports. Folding keeps watching. "
                    "Stop, minimize or switch to Report to pause.",
                    "收集所有应用新复制的图片（可能包含隐私）？最多在内存保留 8 张，不自动加入报告。"
                    "收起后仍监听。停止、最小化或切换到报告即可暂停。"),
                W.QMessageBox.Yes | W.QMessageBox.No, W.QMessageBox.No
            )
            if (answer != W.QMessageBox.Yes or before != self.session
                    or not self.isVisible() or not self.watch.isChecked()):
                self.watch.blockSignals(True)
                self.watch.setChecked(False)
                self.watch.blockSignals(False)
                return
            clipboard.dataChanged.connect(self.changed)
            self.watching = True
        elif self.watching:
            self.watching = False
            clipboard.dataChanged.disconnect(self.changed)
            self.cancel_pending()
        self.update_counts()
        self.watch.setText(t("Watching • Stop", "监听中 · 停止") if enabled
                           else t("Watch images", "监听图片"))
        self.status.setText(t("Watching new images only. Paste if your desktop blocks background access.",
                              "仅监听新图片。桌面限制后台访问时请手动粘贴。") if enabled
                            else t("Watching stopped.", "已停止监听。"))

    def cancel_pending(self):
        self.timer.stop()
        self.arrival.stop()
        self.fade.setEnabled(False)
        self.pending = False
        self.session += 1  # discard any image still being decoded

    def stop(self):
        self.watch.setChecked(False)
        self.cancel_pending()
        self.collapse_timer.stop()

    def changed(self):
        if self.watching and self.isVisible():
            self.timer.start(90)  # coalesce clipboard flavor notifications, no idle polling

    def changed_image(self):
        if not self.watching or not self.isVisible():
            return
        if self.busy:
            self.pending = True
            return
        self.receive_clipboard(False)

    def paste_once(self):
        if not self.busy:
            self.timer.stop()
            self.receive_clipboard(True)

    def receive_clipboard(self, manual):
        if not manual and (self.manual_clipboard or not self.watching):
            return
        generation = self.session
        self.reading = True
        try:
            data = payload(W.QApplication.clipboard().mimeData())
        except (RuntimeError, ValueError):
            data = None
        finally:
            self.reading = False
        if generation != self.session:
            return
        if data is not None:
            self.load(data)
        else:
            if manual:
                self.status.setText(t("Copy a PNG or JPEG image first.", "请先复制 PNG 或 JPEG 图片。"))
            self.resume_pending()

    def load(self, source):
        self.paste.setEnabled(False)
        self.job = Decoder(source)
        self.job.generation = self.session
        self.job.finished.connect(self.complete)
        self.update_counts()
        self.job.start()

    def complete(self):
        job, self.job = self.job, None
        self.paste.setEnabled(True)
        if self.session == job.generation:
            pic = job.result
            if pic is None or len(pic.png) > BYTE_LIMIT:
                self.status.setText(t("Unsupported or too large.", "格式不支持或图片过大。"))
            else:
                self.pictures = [p for p in self.pictures if p.digest != pic.digest]
                self.pictures.insert(0, pic)
                while len(self.pictures) > CAPACITY or sum(len(p.png) for p in self.pictures) > BYTE_LIMIT:
                    self.pictures.pop()
                self.refresh(0)
                if self.body.isVisible() and W.QApplication.isEffectEnabled(C.Qt.UI_AnimateCombo):
                    self.arrival.stop()
                    self.fade.setEnabled(True)
                    self.arrival.start()
                self.status.setText(t("Newest first. Drag pixels out or add the selected card to your report.",
                                      "新图在前。可拖出图片，或将所选卡片加入报告。"))
        self.update_counts()
        job.deleteLater()
        self.resume_pending()

    def resume_pending(self):
        if self.pending:
            self.pending = False
            self.changed()
