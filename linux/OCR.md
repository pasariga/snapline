### Optional offline OCR / 可选离线识别（Linux 预览候选）

No OCR engine or models are bundled. Image-only reports do not use OCR. For the optional review dialog install Debian's `tesseract-ocr` and `libseccomp2` alongside the normal GUI dependencies. Once prepared, recognition is offline; the app never downloads models. The following installed helper downloads from the official [tessdata_fast 4.1.0](https://github.com/tesseract-ocr/tessdata_fast/tree/4.1.0), verifies SHA-256 and keeps its Apache-2.0 LICENSE with the files. Run as your desktop user, **not root**:

```sh
snapline-preview-ocr-models eng
# chi_sim = Simplified Chinese only; both = English + Simplified Chinese.
```

Model location: `$HOME/.local/share/Snapline/ocr-4.1.0`; `SNAPLINE_OCR_MODEL_DIR` overrides both installer and GUI when set. For offline first use, transfer the official LICENSE and the required .traineddata files to an authorized offline directory and set `SNAPLINE_OCR_OFFLINE_SOURCE=/path/to/offline-files` when running the helper. An incomplete/incorrect input fails checksum verification without replacing the old files. English alone is 4,113,088 bytes; both are 6,582,244 bytes. To remove, delete only these installed model files and their LICENSE from the chosen directory. Removing the .deb does not remove user-owned models.

Open a report and select an image → Review screenshot text → select the matching language (default **both**), plain text or complete ruled grid → recognize locally → check the result against the original → approve → Save DOCX. The original stays in the document. No automatic conversion, no OCR on Windows/macOS from this package. Empty cells, merged cells, faint or complex layouts may be rejected. OCR can still return incorrect words, especially mixed or low resolution content. A model score is not an accuracy guarantee.

普通截图、图注和导出无需 OCR。可选识别先安装 Debian 的 tesseract-ocr 和 libseccomp2，用桌面用户（不是 root）执行以上脚本；参数 eng 只安装英文，chi_sim 只安装简体中文，both 安装两份。为离线机预先准备官方 4.1.0 的 LICENSE 和相应模型，用 SNAPLINE_OCR_OFFLINE_SOURCE 指定来源。安装器与界面默认目录一致，可同时用 SNAPLINE_OCR_MODEL_DIR 指定。下载后本地校验，无自动联网识别。打开报告，选择图片和“审阅截图文字”，语言必须与已安装模型一致（默认中英双语）；核对后导出，原图保留。复杂/合并表格、低清截图或混排不得视为准确；无法确认时仅保留图片。删除模型时仅移除相应模型文件及随附许可。
