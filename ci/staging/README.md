# Native preview checks

The [workflow](../../.github/workflows/native-preview.yml) only accepts pushes to
`preview/three-platform-20261216` in the public upstream. It requires the Windows report and storyboard,
the Mac report and the Linux Qt editor to be present together. No signing keys,
third-party uploads or shared cache. Only successfully tested packages and
checksums are retained on GitHub temporarily. A CI artifact is not a release. Only the checkout
and setup actions use the read-only repository token where needed; checkout does
not persist credentials. Hosted logs and checked-in files would be **public**:
only reviewable source and generated synthetic fixtures belong here.

- Windows: pin SDK 10.0.405 for the supported runtime candidate, restore the application in
  locked mode, build WPF, run the session, image privacy, localization and storyboard tests and generate a synthetic DOCX.
  [.NET runtime support](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core).
  Build the x64 installer and portable Preview with the separate packaging lock.
  On a disposable Windows runner, verify the Preview identity and startup, launch,
  assert installed/portable single-instance behavior, uninstall, check that the
  profile survived and recheck file hashes before retaining the exact binaries.
- macOS: compile the AppKit target for Apple Silicon and Intel and run the DOCX/HTML checks, including
  the Mac-specific pixel conversion. Build an isolated, ad hoc preview and
  verify its DMG, signatures, notices, embedded architectures and checksums.
  No signing identity, credentials, notarization, upload or real screen capture.
  For a disposable macOS checkout: `cd macos && bash scripts/preview-dmg.sh`.
  Ad hoc builds do not establish Gatekeeper acceptance or distribution readiness.
- Linux: run Qt in offscreen mode. Zero tests or any skipped test fail this job.
  Use CPython 3.12 on Ubuntu 24.04 x64 with the Linux project's hashed wheels.
  Check the system-runtime deb with a disposable Debian 13 install. Launch
  it as an unprivileged user on Xvfb with the container network disabled,
  verify the window title and purge the package. Keep the tested deb and checksum, never the container image.
- The report checks use **the same reader-side DOCX contract**. It follows each
  drawing relationship to verify selection, ordering, captions, alt text and
  sizing, without exporting files from the runner. This does not substitute for
  desktop UI tests, Office rendering, or camera/screen-permission tests.

Local commands from the integrated project root:

    actionlint .github/workflows/*.yml
    QT_QPA_PLATFORM=offscreen python -m ci.staging.check_linux
    python -m ci.staging.check_docx --linux

For the Windows report, run the existing CaptureReport verification in a new
synthetic directory, then use `python -m ci.staging.check_docx DIR/report.docx`.
Review all pins before activation. Runner OS images and Xcode are not frozen.

This is not a release or PR check. The separate Windows package workflow
excludes this preview branch on push, manual dispatch and PRs. A skipped job
is not a pass. Verify all three jobs on the **same commit** before relying on
a result. Native builds do not establish interactive desktop compatibility.
Only standard [hosted runners](https://docs.github.com/en/actions/reference/runners/github-hosted-runners)
on the public repository are in scope. Do not use larger runners, private repos,
paid minutes, secrets or unreviewed uploads. See [Actions billing](https://docs.github.com/en/billing/concepts/product-billing/github-actions).
