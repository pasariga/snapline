# Snapline • Linux picture reports (source preview)

Arrange selected screenshots into an editable Word document without sending them to a service. This is an import-first companion for Linux, **not** a full port of the Windows shelf or a released build.

### Start

Use Python 3.10+ and a Linux desktop. With CPython 3.12 on glibc ≥ 2.34, x86-64:

```sh
cd linux
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-ci.txt
.venv/bin/python snapline.py
```

Alternatively use your distribution’s Python with PySide6 (Qt Core, Gui, Widgets) and Pillow ≥ 11, or PySide2 5.15 as a compatibility option. The Qt platform plugin and system libraries for your desktop are required. On Debian 13 with `python3-pyside2.qtwidgets` and `python3-pil` installed, use `/usr/bin/python3 snapline.py`. The program does not require internet access after installation.

1. **Add pictures** (Ctrl+O), drop local PNG/JPEG files, or pass file paths after the script. Review the list: every listed image is included.
2. Use **Up/Down** (Alt+↑/↓), edit the title and captions, and remove anything not intended for the reader. Removing only changes the draft.
3. **Save DOCX** (Ctrl+S) with a new local filename. Images, captions and title are editable. The draft is memory-only; canceled saves preserve the draft, not a persistent project. Closing discards the draft.

### Boundaries

- English and simplified Chinese follow Qt's system locale. DOCX uses numbered captions, A4, limited 96 dpi display size and embedded PNGs as in Windows. The source image is never altered. Visible text, faces and other details are **not redacted**. Review originals before importing; thumbnails are scaled.
- Import freezes visible pixels, applies JPEG orientation and flattens transparency onto white. Original filenames, embedded metadata and fully transparent RGB are not copied into the document. No telemetry, background capture, clipboard listener or hotkey registration. System dialogs, the desktop or a sync client can keep their own history. Use a trusted, unsynced local folder.
- Up to 32 distinct normalized pictures; a maximum of 24 MP and 32,768 px per side, 96 MiB per input and 96 MiB of normalized PNGs in total. A duplicate or unsupported picture rejects that import batch without dropping existing steps. The tool does not monitor later edits to originals. Remove and re-add to update.
- Export uses a same-directory temporary file (0600) and an exclusive hard link: existing documents are never overwritten. Symlink paths, unsupported filesystems (e.g. some USB drives or sandbox portals) and pre-created placeholders can fail. Choose a new file in a private local folder instead. Do not use shared writable output directories.
- Real X11/Wayland window management, portal dialogs, desktop file-manager drags, high DPI and Microsoft Word/WPS require separate testing. No screen-capture permission is requested. Qt offscreen does **not** verify a compositor, global shortcut or capture portal.

### Verify

From the repository root, using the same Python environment:

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s linux/tests -v
python linux/tests/demo.py /tmp/snapline-example-new-folder
python linux/tests/benchmark.py
```

Use a fresh output directory. The demo drives the actual Qt entry point with three generated pictures, reorders them, types captions, renders a PNG of the app and exports a DOCX. It supplies the destination instead of opening an interactive save dialog. No real user images are used. To check manually, start the app with the generated PNGs, verify the order, cancel Save, retry with an existing document (must remain unchanged), then export to a new file. Open it in your office suite and check the original files are unmodified.

The optional benchmark imports 32 generated 1080p screens, measures 20 alternating Qt button moves plus event processing and saves a report. Run a fresh process per revision. This is offscreen handler timing, not display latency or a frame-rate claim. Peak RSS includes fixture generation.

This code follows the repository's [MIT license](../LICENSE) and the existing Snapline Windows report format. Third-party runtimes are not bundled: PySide/Qt Core, Gui and Widgets are separately available under LGPLv3, with other licensing options; Pillow uses its own MIT-CMU license. Preserve notices and check redistribution terms before packaging.

## 简体中文

这是 Linux 版的截图报告预览工具，不是完整截图架。运行后，按 Ctrl+O 选择图片，按 Alt+↑/↓ 调整顺序，填写图注，按 Ctrl+S 保存到新建的本地 DOCX 文件。左侧全部图片都会写入文档。不会修改原图，不会自动打码。草稿仅保存在内存中。若导出失败，请选择支持硬链接且未同步的本地私有目录，并使用新文件名。实际桌面和办公套件兼容性仍待验证。
