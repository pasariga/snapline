# Snapline • Linux screenshot shelf and DOCX reports (preview)

Keep recent screenshots in a small desktop strip, drag an image into another app, or assemble selected steps into an editable Word document. No account, upload or background daemon. This preview does not capture the screen itself; use your normal screenshot tool.

### Start

Use Python 3.10+ and a Linux desktop. With CPython 3.12 on glibc ≥ 2.34, x86-64:

```sh
cd linux
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: --require-hashes -r requirements-ci.txt
.venv/bin/python snapline.py
```

Alternatively use your distribution’s Python with PySide6 (Qt Core, Gui, Widgets) and Pillow ≥ 11, or PySide2 5.15 as a compatibility option. The Qt platform plugin and system libraries for your desktop are required. On Debian 13 with `python3-pyside2.qtwidgets` and `python3-pil` installed, use `/usr/bin/python3 snapline.py`. The program does not require internet access after installation.

### Collect and share

1. Launch without arguments for the **Screen shelf**. Drop one local PNG/JPEG at a time, or use your desktop screenshot tool's **Copy image** then **Paste image** (Ctrl+V). The strip requests always-on-top; title-bar controls and the task switcher work without a tray. A tray menu appears where supported.
2. Optional on X11: **Watch images** prompts before collecting new clipboard images **from any app**, not just screenshots. This is off on startup. **Fold** hides thumbnails, not monitoring. **Auto-fold** folds the strip after the pointer leaves for 2.5 seconds. **Stop**, hiding/minimizing the window or opening **Report** ends monitoring; enable it again explicitly. No clipboard polling, text history, URL retrieval or global hotkey.
3. Select a card. Drag it to an app accepting image pixels (not a file-only destination), or press **Add to report**. Dragging sends the full normalized image, not just the thumbnail. **Remove** deletes only the shelf card. **Clear shelf** also stops watching; it does **not** clear the OS clipboard, any system history, or the report.
4. The shelf is session-only: latest first, at most 8 distinct images and 32 MiB of normalized PNG data (not a process memory limit). New items evict older ones when needed. Bursts can coalesce. Stop watching before working with confidential images. No screenshot is automatically added to a document.

### Turn a sequence into a report

Paste or drop several pictures one at a time, then press **Choose…**. This stops clipboard watching, even if you cancel. The review lists the oldest shelf entry first, not the newest; re-adding an identical picture makes it the newest. Click a row to preview it. Only **checked** rows will be appended, in list order, not click order. Existing report images cannot be added again. Use **Add and review** to append the selection as one batch and open the editor. No document is saved until you press **Save DOCX**.

### Create a report

1. Select **Report**. Alternatively, pass local file paths at startup to go directly to this editor. **Add pictures** (Ctrl+O) or drop local PNG/JPEG files. Review the list: every listed image is included.
2. Use **Up/Down** (Alt+↑/↓), edit the title and captions, and remove anything not intended for the reader. Removing only changes the draft.
3. **Save DOCX** (Ctrl+S) with a new local filename. Images, captions and title are editable. The draft is memory-only; canceled saves preserve the draft, not a persistent project. Closing discards the draft.

### Boundaries

- English and simplified Chinese follow Qt's system locale. DOCX uses numbered captions, A4, limited 96 dpi display size and embedded PNGs as in Windows. The source image is never altered. Visible text, faces and other details are **not redacted**. Review originals before importing; thumbnails are scaled.
- Import freezes visible pixels, applies JPEG orientation and flattens transparency onto white. Original filenames, embedded metadata and fully transparent RGB are not copied into the document. No telemetry, screenshot service, automatic saving or hotkey registration. System dialogs, the desktop or a sync client can keep their own history. Use a trusted, unsynced local folder.
- Up to 32 distinct normalized pictures; a maximum of 24 MP and 32,768 px per side, 96 MiB per input and 96 MiB of normalized PNGs in total. A duplicate or unsupported picture rejects that import batch without dropping existing steps. The tool does not monitor later edits to originals. Remove and re-add to update.
- Export uses a same-directory temporary file (0600) and an exclusive hard link: existing documents are never overwritten. Symlink paths, unsupported filesystems (e.g. some USB drives or sandbox portals) and pre-created placeholders can fail. Choose a new file in a private local folder instead. Do not use shared writable output directories.
- X11: changes to the standard clipboard are handled via Qt events, not the mouse selection. Wayland: the compositor can re-offer the existing clipboard when focus returns, so Snapline does not automatically watch a native Wayland backend or an X11 backend reporting a Wayland session. Focus Snapline and use **Paste image**, drop a file or use **Report → Add pictures**. Always-on-top or raising the window can also be limited. No remote desktop permissions are requested. Some browsers copy a URL alongside an image; mixed URL clipboard entries are skipped. Clipboard formats and data sizes depend on the producer; Qt may transfer data before Snapline can enforce its decode limits.
- Real desktop window management, portal dialogs, tray integration, cross-app drag targets, high DPI and Microsoft Word/WPS require separate testing. No screen-capture permission is requested. Qt offscreen does **not** verify a compositor.

### Verify

From the repository root, using the same Python environment:

```sh
QT_QPA_PLATFORM=offscreen python -m unittest discover -s linux/tests -v
python linux/tests/demo.py /tmp/snapline-example-new-folder
python linux/tests/shelf_demo.py /tmp/snapline-shelf-new-folder
python linux/tests/benchmark.py
```

Use a fresh output directory for each. The shelf demo starts the normal no-arguments app, pastes three generated pictures into the isolated Qt offscreen clipboard, selects just two, renders light and dark screenshots, and checks the embedded pixels and editable captions in the exported document. The original report demo drives the actual Qt entry point with three generated pictures, reorders them, types captions, renders a PNG of the app and exports a DOCX. It supplies the destination instead of opening an interactive save dialog. No real user images are used. To check manually, start the app with the generated PNGs, verify the order, cancel Save, retry with an existing document (must remain unchanged), then export to a new file. Open it in your office suite and check the original files are unmodified.

The optional benchmark imports 32 generated 1080p screens, measures 20 alternating Qt button moves plus event processing and saves a report. Run a fresh process per revision. This is offscreen handler timing, not display latency or a frame-rate claim. Peak RSS includes fixture generation.

This code follows the repository's [MIT license](../LICENSE) and the existing Snapline Windows report format. Third-party runtimes are not bundled: PySide/Qt Core, Gui and Widgets are separately available under LGPLv3, with other licensing options; Pillow uses its own MIT-CMU license. Preserve notices and check redistribution terms before packaging.

## 简体中文

无参数启动进入截图架。使用系统截图工具复制图片，按 Ctrl+V 粘贴，或逐张拖入本地 PNG/JPEG。可以拖出完整图片到支持接收图片的应用，也可以点“加入报告”再打开“报告”。仅报告列表的图片会导出。按 Ctrl+O 批量添加图片，按 Alt+↑/↓ 调整顺序，填写图注，按 Ctrl+S 保存至新的 DOCX。不会修改原图，也不会自动打码。

整理连续截图时，点“批量选图…”会停止剪贴板监听，取消后也不会恢复。预览按图片加入截图架的先后排列，重复加入同图会更新其位置。点行只会预览，勾选才会加入；报告中已有的图片不可重复选择。点“添加并审阅”一次性按列表顺序追加，原有图注和顺序不变。检查无误后再保存。

X11 桌面下“监听图片”默认关闭，确认后才收集所有应用新复制的图片，可能包括隐私内容。收起或自动收起后仍监听，停止、最小化或打开报告即关闭监听。清空截图架会停止监听，但不影响报告和系统剪贴板。截图架仅在内存保留最近 8 张去重图片，规范化 PNG 合计不超过 32 MiB，超过时淘汰旧图。关闭程序会丢失草稿。若导出失败，请选择支持硬链接且未同步的本地私有目录，并使用新文件名。

程序不主动截屏，不注册全局快捷键。Wayland 在切回窗口时可能重新提供旧的剪贴板图片。Snapline 在原生 Wayland 后端或被识别为 Wayland 会话的 X11 后端中不启用自动监听。请切回窗口后手动粘贴、拖入图片，或在报告编辑器里选择文件；窗口置顶也可能受桌面限制。没有托盘时使用任务切换器。真实桌面和办公套件兼容性仍待验证。

### Optional offline OCR / 可选离线识别

See [OCR.md](OCR.md) or the installed /usr/share/snapline-preview/OCR.md. 随包文档说明如何按语言安装固定模型、离线使用及保留原图。
