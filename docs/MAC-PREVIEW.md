# Snapline Preview · macOS 14+

Use the **Snapline Preview.app** bundle, not a replacement for `Snapline.app`.
The preview is a separate application (`app.snapline.Snapline.preview`).
It uses **Control + Option + Shift + T** to show or hide the shelf. Its status
item has a **Snapline Preview** tooltip. If another app owns this shortcut,
use the status menu. Quit the stable app first to avoid overlapping shelves
and edits to the same external screenshot.

- The preview stores settings, sticky notes, clipboard captures and original
  copies for undo under `~/Library/Application Support/Snapline Preview/`.
  An unbundled executable also uses this profile. Neither imports legacy
  stable preferences. There is no automatic profile migration.
- The preview does **not** register itself at login or redirect macOS
  screenshots. It watches the normal screenshot save folder. If that folder
  is inside stable Snapline storage it watches the Desktop instead. In that
  case you can still [add other saved images to a report](PICTURE-REPORT-MAC.md).
- These are separate settings, **not a sandbox**. A shared external screenshot
  is still a real file: editing it or moving it to the Trash affects that
  file. Use non-sensitive test images. Clipboard capture is optional and off
  by default. Grant Desktop access only if needed for your workflow.
- Quit Preview from its menu and remove **Snapline Preview.app** to uninstall.
  Check the preview support folder for screenshots or notes you want to keep
  before removing it. Leave the stable `Snapline` support folder alone.

For maintainers: use `SNAPLINE_PREVIEW=1 bash scripts/make-dmg.sh` in `macos/`
with the Apple SDK. Verify that the mounted app has the preview display name,
separate bundle ID and both intended architectures. An ad hoc build is **not**
Developer ID signed or notarized. Gatekeeper may prevent opening it. Do not
disable security controls. Run `bash scripts/test-isolation.sh` to exercise
the channel and path policy in a temporary directory, not a live profile.
A package check does not certify actual desktop use, TCC permissions, window
placement or shortcut registration. Test these separately on a Mac.
