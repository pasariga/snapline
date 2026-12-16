# Windows runtime for the preview branch

The WPF and tray architecture is unchanged. The reason to try .NET 10 is
servicing, **not** an assumed FPS or memory improvement. .NET 8 servicing ended
on 2026-11-10; .NET 10 LTS is supported until 2028-11-14 **with current patches**.
A self-contained app includes its runtime. Installing another runtime does not
patch that copy: rebuild and redistribute after runtime updates.

## Compatibility boundary

- The Windows package is x64. The SDK API surface (19041), application minimum
  (17763) and installer floor (17763) have not changed. A floor is not a list
  of tested or serviced editions. Check the current Microsoft tables below.
- Prefer a serviced Windows 11 x64 installation, for example 25H2.
  Check the edition too: 24H2 Home/Pro and 24H2 Enterprise have different end
  dates. A build on a Windows Server runner is not client desktop acceptance.
- For Windows 10, the .NET 10 table includes variants such as 1809 Enterprise
  LTSC 2019 and 21H2 Enterprise LTSC 2021. Do not infer support for arbitrary
  Home/Pro releases. Windows 10 1607 is below the app minimum even if listed
  for the runtime. No native ARM64, x86 or Server package is claimed.
- Test physical 100/150/200% DPI monitor transitions, clipboard, OCR, startup,
  exit and editable DOCX before promoting a preview. WPF uses the process
  manifest for PerMonitorV2; WinForms only supplies helpers.

[Runtime support and servicing](https://dotnet.microsoft.com/en-us/platform/support/policy/dotnet-core)
· [.NET 10 OS matrix](https://github.com/dotnet/core/blob/main/release-notes/10.0/supported-os.md)
· [Windows 10 editions](https://learn.microsoft.com/en-us/windows/release-health/release-information)
· [Windows 11 editions](https://learn.microsoft.com/en-us/windows/release-health/windows11-release-information)

## Build graph

Use SDK 10.0.405 for these locks. Maintain separate NuGet locks in
`ci/staging`: `windows.lock.json` for plain WPF builds and
`windows-x64.lock.json` for self-contained single-file publishing, including
the SDK-provided ILLink package. The locks cover package dependencies, not the
entire toolchain. Keep SDK pins, build runner versions and locks in sync.
An SDK update that changes this graph must be reviewed, not silently unlocked.

From the repository root, to intentionally refresh the packaging graph with a
new SDK (review the resulting diff and rebuild in locked mode):

```powershell
dotnet publish src/Snapline/Snapline.csproj -c Release -r win-x64 --self-contained true -p:PublishSingleFile=true -p:IncludeNativeLibrariesForSelfExtract=true -p:EnableCompressionInSingleFile=true -p:DebugType=none -p:RestorePackagesWithLockFile=true -p:RestoreForceEvaluate=true "-p:NuGetLockFilePath=$PWD/ci/staging/windows-x64.lock.json"
.\scripts\build.ps1 -Portable -Version 1.7.0-preview.1
```

Use `dotnet publish` to regenerate the single-file lock: a separate restore on a
non-Windows host can include the host RID. Do not label a preview as stable.

## Isolated Preview channel

Run `.\scripts\build.ps1 -Installer -Version 1.7.0-preview.1` on Windows.
The exact `X.Y.Z-preview.N` format selects Preview. A plain build with the
project's default version is **not** isolated. Do not repurpose or rename
a stable build as Preview. Compile the installer via this script, not by hand.

| Item | Windows Edition | Windows Preview |
| --- | --- | --- |
| Per-user install folder under Programs | Snapline Windows | Snapline Windows Preview |
| Executable after Setup | Snapline.exe | SnaplinePreview.exe |
| Folder under LocalAppData | Snapline Windows | Snapline Windows Preview |
| Run entry / instance prefix | SnaplineWindows | SnaplineWindowsPreview |
| Default global shortcut | Ctrl+Alt+Shift+T | Ctrl+Alt+Shift+P |
| Clipboard image capture at first run | on | off (opt in via Settings) |

Preview also has its own installer AppId, shortcuts and uninstall entry. The
installer rejects a redirected destination. The Preview portable and installed
copies share the **Preview** profile, but uninstall leaves that profile intact.
The profile is not a sandbox: both editions see new files in the system
screenshots folder and any additional folders you select. Use only one edition
at a time. Do not point either inbox at the other edition's storage.
Use a disposable Windows account for early manual trials.

Test each compile-time channel from the repository root:

```powershell
dotnet run --project tests/WindowsChannel -c Release -- stable
dotnet run --project tests/WindowsChannel -c Release -p:Version=1.7.0-preview.1 -- preview
```

On a clean hosted Windows runner only, after the Preview installer build,
run `.\scripts\test-preview.ps1 -Version 1.7.0-preview.1` without a test profile
override. This smoke test installs and removes the candidate; it does not
certify upgrades, display quality or real user data.
