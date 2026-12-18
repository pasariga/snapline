#!/usr/bin/env python3
"""Snapline Linux preview: collect screenshots and make editable reports."""
import sys
from dataclasses import replace
from pathlib import Path

from report import MAX_IMAGES, MAX_TOTAL, append_images, save_new
from shelf import C, G, W, Shelf, eligible, payload, NIGHT, t
from ocr_dialog import OcrDialog


class Operation(C.QThread):
    """One serial job: keep image decode and disk writes off the UI thread."""

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.result = None
        self.error = None

    def run(self):
        try:
            self.result = self.fn(*self.args)
        except FileExistsError:
            self.error = t("That file already exists. Choose a new name.",
                           "文件已存在，请使用新文件名。")
        except Exception:
            self.error = (t("Nothing added. Check duplicates, size and format. Use local files without links.",
                            "未添加。请检查重复图片、大小和格式，使用非链接的本地文件。")
                          if self.fn is append_images else
                          t("Save failed. Use a new .docx in a local folder that supports hard links.",
                            "保存失败。请选择支持硬链接的本地目录，使用新 .docx 文件名。"))
        finally:
            self.args = ()


STYLE = """
QWidget#canvas { background: #f3f6fa; }
QLabel, QLineEdit, QPushButton, QCheckBox, QListWidget { color: #20364c; font-size: 14px; }
QLabel#brand { font-size: 24px; font-weight: 700; }
QLabel#count { font-weight: 600; color: #315477; }
QLabel#helper { color: #50677c; font-size: 13px; }
QLabel#error { color: #9f3036; font-weight: 600; }
QLabel#success { color: #11694c; font-weight: 600; }
QListWidget, QLineEdit, QLabel#preview {
    background: #fff; border: 1px solid #d2dde8; border-radius: 9px;
    selection-color: white; selection-background-color: #2b62b0;
}
QLineEdit { padding: 9px; }
QListWidget { padding: 5px; outline: none; }
QListWidget::item { padding: 9px 6px; border-radius: 6px; }
QListWidget::item:selected { color: #154986; background: #deedff; }
QListWidget::item:!selected:hover { background: #f1f5fa; }
QPushButton { background: #fff; border: 1px solid #c5d3df; border-radius: 7px; padding: 9px 12px; }
QPushButton:hover { background: #eaf2ff; }
QPushButton#primary { color: white; background: #1959ae; border-color: #1959ae; }
QPushButton#primary:hover { background: #104784; }
QPushButton:disabled, QPushButton#primary:disabled, QLineEdit:disabled {
    color: #78899a; background: #eef2f7; border-color: #d3dfe8;
}
QLineEdit:focus, QListWidget:focus, QPushButton:focus, QPushButton#primary:focus {
    border: 2px solid #2878d5;
}
"""


def from_png(data):
    pic = G.QPixmap()
    if not pic.loadFromData(data):
        raise ValueError("Internal preview unavailable")
    return pic


class Preview(W.QLabel):
    def __init__(self):
        super().__init__()
        self.image = None
        self.setObjectName("preview")
        self.setAlignment(C.Qt.AlignCenter)
        self.setMinimumSize(260, 166)
        self.setSizePolicy(W.QSizePolicy.Ignored, W.QSizePolicy.Ignored)

    def show_picture(self, picture):
        self.image = from_png(picture.preview) if picture else None
        if self.image is None:
            self.setText(t("Drop PNG or JPEG files here", "拖入 PNG 或 JPEG 图片"))
        else:
            self.refresh()

    def refresh(self):
        if self.image is not None:
            box = (self.size() - C.QSize(20, 20)).boundedTo(self.image.size())
            self.setPixmap(self.image.scaled(box, C.Qt.KeepAspectRatio, C.Qt.SmoothTransformation))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.refresh()


class Editor(W.QWidget):
    def __init__(self):
        super().__init__()
        self.items, self.job = [], None
        self.reviews = {}
        self.dirty = False
        self.setObjectName("canvas")
        self.setWindowTitle(t("Snapline • Picture report", "Snapline · 截图报告"))
        self.setStyleSheet(STYLE)
        self.resize(930, 580)
        self.setAcceptDrops(True)

        self.container = W.QVBoxLayout(self)
        self.container.setContentsMargins(0, 0, 0, 0)
        self.panel = W.QWidget()
        self.container.addWidget(self.panel)
        layout = W.QVBoxLayout(self.panel)
        layout.setContentsMargins(24, 20, 24, 18)
        layout.setSpacing(14)
        head = W.QHBoxLayout()
        brand = W.QLabel("Snapline")
        brand.setObjectName("brand")
        head.addWidget(brand)
        head.addStretch()
        self.shelf_button = W.QPushButton(t("Screen shelf", "截图架"))
        self.shelf_button.clicked.connect(lambda: self.mode(True))
        head.addWidget(self.shelf_button)
        self.add = W.QPushButton(t("Add pictures", "添加图片"))
        self.add.setShortcut("Ctrl+O")
        self.add.clicked.connect(self.choose)
        head.addWidget(self.add)
        self.save = W.QPushButton(t("Save DOCX", "保存 DOCX"))
        self.save.setObjectName("primary")
        self.save.setShortcut("Ctrl+S")
        self.save.clicked.connect(self.export)
        head.addWidget(self.save)
        layout.addLayout(head)

        self.title = W.QLineEdit()
        self.title.setMaxLength(120)
        self.title.setPlaceholderText(t("Report title (optional)", "报告标题（可选）"))
        self.title.setAccessibleName(self.title.placeholderText())
        self.title.textChanged.connect(self.mark_changed)
        layout.addWidget(self.title)

        content = W.QHBoxLayout()
        content.setSpacing(18)
        sidebar = W.QVBoxLayout()
        self.count = W.QLabel()
        self.count.setObjectName("count")
        sidebar.addWidget(self.count)
        self.steps = W.QListWidget()
        self.steps.setIconSize(C.QSize(74, 50))
        self.steps.setHorizontalScrollBarPolicy(C.Qt.ScrollBarAlwaysOff)
        self.steps.setTextElideMode(C.Qt.ElideRight)
        self.steps.setAccessibleName(t("Report order", "报告顺序"))
        self.steps.currentRowChanged.connect(self.select)
        sidebar.addWidget(self.steps, 1)
        controls = W.QHBoxLayout()
        self.up = W.QPushButton(t("Up", "上移"))
        self.down = W.QPushButton(t("Down", "下移"))
        self.remove = W.QPushButton(t("Remove", "移除"))
        self.up.clicked.connect(lambda: self.move_by(-1))
        self.down.clicked.connect(lambda: self.move_by(1))
        self.up.setShortcut("Alt+Up")
        self.down.setShortcut("Alt+Down")
        self.remove.clicked.connect(self.discard)
        for button in (self.up, self.down, self.remove):
            controls.addWidget(button)
        sidebar.addLayout(controls)
        content.addLayout(sidebar, 4)

        stage = W.QVBoxLayout()
        self.details = W.QLabel()
        self.details.setObjectName("helper")
        stage.addWidget(self.details)
        self.preview = Preview()
        stage.addWidget(self.preview, 1)
        self.caption = W.QLineEdit()
        self.caption.setMaxLength(180)
        self.caption.setPlaceholderText(t("Caption for this step (optional)", "本步骤的图注（可选）"))
        self.caption.setAccessibleName(self.caption.placeholderText())
        self.caption.textChanged.connect(self.describe)
        stage.addWidget(self.caption)
        self.ocr = W.QPushButton(t("Review screenshot text…", "审阅截图文字…"))
        self.ocr.clicked.connect(self.review_ocr)
        stage.addWidget(self.ocr)
        content.addLayout(stage, 7)
        layout.addLayout(content, 1)

        self.message = W.QLabel()
        self.message.setWordWrap(True)
        self.message.setTextFormat(C.Qt.PlainText)
        layout.addWidget(self.message)
        self.note()
        self.select(-1)

        self.shelf = Shelf(self)
        self.container.addWidget(self.shelf)
        self.shelf.hide()
        self.report_geometry = self.saveGeometry()
        self.tray = None
        if W.QSystemTrayIcon.isSystemTrayAvailable():
            icon = self.style().standardIcon(W.QStyle.SP_FileDialogDetailedView)
            self.tray = W.QSystemTrayIcon(icon, self)
            self.tray.setToolTip("Snapline")
            menu = W.QMenu(self)
            menu.addAction(t("Screen shelf", "截图架")).triggered.connect(lambda: self.mode(True))
            menu.addAction(t("Edit report", "编辑报告")).triggered.connect(lambda: self.mode(False))
            menu.addAction(t("Quit", "退出")).triggered.connect(self.close)
            self.tray.setContextMenu(menu)
            self.tray.activated.connect(self.tray_click)
            self.tray.show()

    def tray_click(self, reason):
        if reason == W.QSystemTrayIcon.Trigger:
            self.mode(self.panel.isHidden())

    def restyle(self):
        on_shelf = self.panel.isHidden()
        night = on_shelf and self.shelf.dark.isChecked()
        self.setObjectName("rack" if night else "canvas")
        self.setStyleSheet(STYLE + (NIGHT if night else ""))

    def mode(self, shelf):
        if self.job or self.shelf.dragging or W.QApplication.activeModalWidget():
            return
        if shelf != self.panel.isHidden():
            if shelf:
                self.report_geometry = self.saveGeometry()
            else:
                self.shelf.stop()
            self.setWindowFlag(C.Qt.WindowStaysOnTopHint, shelf)
            self.panel.setVisible(not shelf)
            self.shelf.setVisible(shelf)
            self.restyle()
            if shelf:
                self.setWindowTitle(t("Snapline • Screen shelf", "Snapline · 截图架"))
                self.shelf.update_counts()
                self.shelf.body.show()
                self.shelf.fold.setText(t("Fold", "收起"))
                self.showNormal()
                self.fit_shelf()
            else:
                self.setWindowTitle(t("Snapline • Picture report", "Snapline · 截图报告"))
                self.setMaximumHeight(16777215)
                self.container.activate()
                self.restoreGeometry(self.report_geometry)
        self.show()
        if self.isMinimized():
            self.showNormal()
        self.raise_()
        self.activateWindow()

    def fit_shelf(self):
        self.setMaximumHeight(16777215)
        self.container.activate()
        height = self.shelf.sizeHint().height()
        self.setFixedHeight(height)
        self.resize(max(690, self.shelf.minimumSizeHint().width()), height)

    def leaveEvent(self, event):
        self.shelf.leave()
        super().leaveEvent(event)

    def enterEvent(self, event):
        self.shelf.collapse_timer.stop()
        super().enterEvent(event)

    def hideEvent(self, event):
        self.shelf.stop()
        super().hideEvent(event)

    def add_snapshots(self, pictures):
        """Validate the entire selection before changing the current draft."""
        if self.job or not pictures or len(self.items) + len(pictures) > MAX_IMAGES:
            return False
        combined = [*self.items, *pictures]
        if (len({p.digest for p in combined}) != len(combined)
                or sum(len(p.png) for p in combined) > MAX_TOTAL):
            return False
        first = len(self.items)
        self.items.extend(pictures)
        self.refresh(first)
        return True

    def note(self, text=None, level="helper"):
        self.message.setObjectName(level)
        self.message.style().unpolish(self.message)
        self.message.style().polish(self.message)
        self.message.setText(text or t(
            "Only the pictures listed here are included. Visible details remain. Originals are unchanged.",
            "只导出左侧列表中的图片。画面内信息仍会保留，不会修改原图。"))

    def mark_changed(self):
        self.dirty = True
        self.note()

    def describe(self, caption):
        i = self.steps.currentRow()
        if 0 <= i < len(self.items):
            self.items[i] = replace(self.items[i], caption=caption)
            self.steps.item(i).setText(self.row_label(i))
            self.mark_changed()

    def row_label(self, i):
        caption = self.items[i].caption.strip() or t("Picture", "截图")
        reviewed = " ✓" if self.items[i].digest in self.reviews else ""
        return f"{i+1:03}   {caption}{reviewed}"

    def select(self, i):
        image = self.items[i] if 0 <= i < len(self.items) else None
        self.caption.blockSignals(True)
        self.caption.setText(image.caption if image else "")
        self.caption.blockSignals(False)
        self.caption.setEnabled(image is not None)
        self.preview.show_picture(image)
        self.up.setEnabled(i > 0)
        self.down.setEnabled(0 <= i < len(self.items) - 1)
        self.remove.setEnabled(image is not None)
        self.ocr.setEnabled(image is not None)
        self.add.setEnabled(len(self.items) < MAX_IMAGES)
        self.save.setEnabled(bool(self.items))
        self.count.setText(t("Report order", "报告顺序") + f"   {len(self.items)} / {MAX_IMAGES}")
        self.details.setText((t("Step", "步骤") + f"  {i+1:03}   ·   {image.width} × {image.height} px")
                             if image else t("Preview", "预览"))

    def refresh(self, index):
        self.steps.blockSignals(True)
        self.steps.clear()
        for i, item in enumerate(self.items):
            thumb = from_png(item.thumbnail)
            self.steps.addItem(W.QListWidgetItem(G.QIcon(thumb), self.row_label(i)))
        self.steps.setCurrentRow(index)
        self.steps.blockSignals(False)
        self.select(index)
        self.mark_changed()

    def move_by(self, delta):
        i = self.steps.currentRow()
        if i >= 0 and 0 <= i + delta < len(self.items):
            self.items.insert(i + delta, self.items.pop(i))
            self.refresh(i + delta)

    def discard(self):
        i = self.steps.currentRow()
        if i >= 0:
            self.reviews.pop(self.items[i].digest, None)
            self.items.pop(i)
            self.refresh(min(i, len(self.items) - 1))

    def review_ocr(self):
        i = self.steps.currentRow()
        if self.job is not None or not 0 <= i < len(self.items):
            return
        image = self.items[i]
        dialog = OcrDialog(image, self.reviews.get(image.digest), self)
        if dialog.exec_() == W.QDialog.Accepted:
            if dialog.approved is None:
                self.reviews.pop(image.digest, None)
            else:
                self.reviews[image.digest] = dialog.approved
            self.steps.item(i).setText(self.row_label(i))
            self.mark_changed()
        dialog.deleteLater()

    def choose(self):
        paths, _ = W.QFileDialog.getOpenFileNames(
            self, t("Add pictures", "添加图片"), "",
            t("Pictures", "图片") + " (*.png *.jpg *.jpeg *.PNG *.JPG *.JPEG)",
            options=W.QFileDialog.DontResolveSymlinks)
        self.import_files(paths)

    def import_files(self, paths):
        if paths and self.job is None:
            self.launch(append_images, tuple(self.items), paths)

    def dragEnterEvent(self, event):
        event.ignore()
        if not event.possibleActions() & C.Qt.CopyAction:
            return
        if self.panel.isHidden():
            if not self.shelf.busy and eligible(event.mimeData(), allow_file=True):
                event.setDropAction(C.Qt.CopyAction)
                event.accept()
            return
        urls = event.mimeData().urls()
        if (self.job is None and urls
                and all(u.isLocalFile() and not u.host() for u in urls)):
            event.setDropAction(C.Qt.CopyAction)
            event.accept()

    def dropEvent(self, event):
        self.dragEnterEvent(event)
        if event.isAccepted():
            if self.panel.isHidden():
                source = payload(event.mimeData(), allow_file=True)
                if source is None:
                    event.ignore()
                    return
                self.shelf.load(source)
                return
            self.import_files([url.toLocalFile() for url in event.mimeData().urls()])

    def export(self):
        path, _ = W.QFileDialog.getSaveFileName(
            self, t("Save to a new document", "另存为新文档"), "Snapline.docx",
            "DOCX (*.docx)", options=(W.QFileDialog.DontConfirmOverwrite
                                       | W.QFileDialog.DontResolveSymlinks
                                       | W.QFileDialog.DontUseNativeDialog))
        if path:
            if not Path(path).suffix:
                path += ".docx"
            self.launch(save_new, path, self.title.text(), tuple(self.items), dict(self.reviews))

    def launch(self, fn, *args):
        self.note(t("Preparing…", "正在处理…"))
        self.setEnabled(False)
        self.job = Operation(fn, *args)
        self.job.finished.connect(self.complete)
        self.job.start()

    def complete(self):
        job = self.job
        self.job = None
        self.setEnabled(True)
        if job.error:
            self.note(job.error, "error")
        elif job.fn is append_images:
            first_new = len(self.items)
            self.items = job.result
            self.refresh(first_new)
            self.steps.setFocus()
        else:
            self.dirty = False
            self.note(t("Saved a new editable DOCX.", "已保存新的可编辑 DOCX 文档。"), "success")
        job.deleteLater()

    def closeEvent(self, event):
        if self.job is not None or self.shelf.busy:
            event.ignore()
        elif self.dirty and self.items:
            self.shelf.stop()  # no new capture jobs during the nested confirmation loop
            answer = W.QMessageBox.question(
                self, "Snapline", t("Close without saving this draft?", "不保存这份草稿并关闭？"),
                W.QMessageBox.Discard | W.QMessageBox.Cancel, W.QMessageBox.Cancel)
            if answer != W.QMessageBox.Discard:
                event.ignore()
        if event.isAccepted():
            self.shelf.clear_all()
            if self.tray:
                self.tray.hide()


def open_editor(paths):
    window = Editor()
    window.show()
    window.import_files(paths)
    return window


def main():
    # File arguments are not Qt flags. Clipboard monitoring always starts off.
    app = W.QApplication(["Snapline"])
    window = open_editor(sys.argv[1:])
    if len(sys.argv) == 1:
        window.mode(True)
    return app.exec() if hasattr(app, "exec") else app.exec_()


if __name__ == "__main__":
    sys.exit(main())
