# Picture reports (Windows candidate)

Use the tray or line menu → **Create picture report…**. Check only the stills
you want. A check freezes a copy of those pixels in this draft. Click a
selected preview to inspect it, enter an optional caption, and move rows with
↑/↓. Numbers indicate the order in the report, not the filenames. The shelf
does not move. Give the report a title if useful, then choose **Save DOCX**
and a new local name. Cancel discards the draft.

The result is a standard editable Word document, not one flattened canvas.
One image per numbered step; captions also supply alternative text. Full-size
PNG pixels are embedded, fitted to A4 without stretching. Text remains text.
No Office install, web service, clipboard changes or extra runtime dependency.
The report contains the **visible image**, so check for private details before
sharing. Re-encoding is not a redaction tool. A directory synced by another app
can still sync files. Snapline does not upload them.

- Notes, falling and in-flight cards are not offered. New captures do not join
  an open draft. A card leaving the line before selection must be added afresh.
  Uncheck and select again to use a changed image.
- Up to 32 single-frame pictures, 24 MP each, 96 MiB of encoded PNGs combined.
  Image capture uses the default decoded pixel orientation as on the shelf.
  A failed check never adds a blank step. No source path or source name is
  needed by the document writer.
- Save to a new local .docx, not app storage, network drives or linked folders.
  A failed save keeps the draft and does not replace an existing report.
  As with other local exports, a crash can leave a temporary file in the
  target directory. Closing is disabled during a selection or save.

## Review just the selected steps

Choose **Review…** beside Save DOCX, or open a checked thumbnail to
start there. The sequence skips all unchecked cards. Review the **frozen** content
that will be included, not a fresh read from the source path. Fit uses a
reduced preview (up to 1600 px on the longest side); **Actual size** lets you
scroll the original pixels to inspect small text. Neither setting resizes
the exported PNG. This is an order and content review, not a pagination preview.

| Action | Shortcut |
| --- | --- |
| Previous / next selected step | Ctrl+PgUp / Ctrl+PgDn |
| Move the current picture and its caption earlier / later | Ctrl+↑ / Ctrl+↓ |
| Apply edits to the draft without writing a file | Ctrl+Enter |
| Discard edits made inside this review | Esc |

Closing the review also discards those edits. After Apply, unchecked rows stay
in their original slots. **Save DOCX** is always a separate action.

## Verification

Run `dotnet run --project tests/Storyboard -c Release` with .NET 10 for the
headless review-to-document checks. On Windows additionally open a checked
thumbnail after skipping two rows. Type captions, use the shortcuts in both
directions, zoom, navigate rapidly between contrasting pictures, and ensure a
previous preview never appears under the wrong caption. Test Esc and Apply
separately, and verify the actual-size view after moving between mixed-DPI displays.

With .NET 10, Python 3, Pillow and python-docx, run
`python tests/CaptureReport/verify.py NEW_FOLDER` from the checkout.
This creates four synthetic inputs and exports two documents through the
production writer without loading WPF. The optional validator under
`tests/CaptureReport/Schema` uses the Microsoft Open XML SDK only for
development. Run `dotnet run --project tests/CaptureReport/Schema -- NEW_FOLDER/report.docx NEW_FOLDER/rtl.docx`.
Build per LOCAL-DEVELOPMENT.md. No installer or release is created.

Windows acceptance before distribution: use a disposable profile and mock
captures. Check a managed capture, an external still and an annotated still;
exclude a sticky note and a fourth picture. Change order, inspect the pixels,
uncheck/recheck a changed source, try a locked file, cancel and retry a save,
test same-name collision, and verify no capture was removed by the export.
Check a date transition with a new arrival and an already selected capture.
Verify Arabic and English at 100%, 150% and 200%; inspect both reports in
Word and WPS or LibreOffice, including print layout, editable captions and
no external links. Do not use private samples for issue reports.
