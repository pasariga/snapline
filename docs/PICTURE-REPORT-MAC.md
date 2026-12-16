# Picture reports · macOS candidate

Open the existing menu-bar app on macOS 14 or later. Choose **Create picture
report…**. Click a screenshot on the top strip to freeze that step. New
captures can appear in this strip; none is added automatically. For older
screenshots, choose **Add saved images…** (⌘O) and select one or more local
stills outside Snapline storage. The selection is added to the draft only,
not to the shelf. If any file fails, none of that batch is added. Review the
selected pixels by clicking the thumbnail in a numbered row. Move rows up or
down, give them captions and optionally name the report. Choose a new local
filename. Neither export requires an internet connection or Office installation.

- **Save editable DOCX…** creates an A4 document containing editable title and
  caption paragraphs and a separate, embedded image for each step. Numbering
  follows the draft order when you save; it is plain text, not an automatic
  list. Tabs and line breaks become spaces. Captions are also copied into
  image descriptions: edit both if removing sensitive text before sharing.
- **Save offline HTML…** creates a standalone page. Use Print → Save as PDF in
  your browser for a paginated copy if needed.

## Privacy and limits

- This is a single, in-memory draft. Saving leaves it open. Closing it discards
  it. Removing a step never edits the shelf or source file. Re-add after an
  edit. A selected image stays frozen even if its original is edited, removed
  or redacted; **check the preview before sharing**.
- No sticky notes, flying or falling cards. Accepts single-frame local PNG,
  JPEG, HEIC and TIFF inputs up to 32 MiB and 24 megapixels. Each is re-rendered
  on white in sRGB with a 2,400 px maximum edge, not copied losslessly. Up to
  32 steps and 48 MiB of PNGs. The title and captions are limited to 160 and
  400 characters respectively.
- All image data is inside the report. No scripts, external media, tracking,
  file names or source locations are added. This is not redaction: text you
  type and visible pixels will be shared. External sync apps can sync output.
  Browser print headers may add a local path; disable them before sharing.
- Choose a new non-hidden .html or .docx file outside application storage. Linked
  destinations, non-local volumes, and filesystems without hard links aren't
  supported. A failed save does not replace a prior file. Interrupted saves
  can leave a private .snapline-*.partial file in the destination directory.

## Verification

From the macos directory with Swift and Python 3 installed:

    bash scripts/test-report.sh
    swift build -c release  # macOS with Apple SDK only

The first command compiles the production Swift draft and writer, creates
synthetic PNGs and checks selection, caption order, both directions, escaped
text and embedded bytes, limits, local path rules and competing saves. It reads
the resulting DOCX as a ZIP and checks the XML paragraphs, picture links,
descriptions, sizing and entry checksums. On a Mac it also tests ImageIO
conversion and source metadata removal. The script
checks only the new translation keys, not historical app-wide coverage.

Before distributing: build on macOS, use a disposable account and non-personal
captures; test actual menu interaction, English and Arabic, busy/close and
cancel paths, memory pressure, keyboard focus, changed screenshots, existing
names, a linked destination and Finder reveal. Confirm ordering, orientation,
colours and print output in Safari and Preview. In Word and LibreOffice, edit
a caption, save a copy, move it to a different folder and reopen it offline.
Check that all the images remain in place. Keep the MIT and inherited
copyright notices. Do not publish or sign as part of testing.
