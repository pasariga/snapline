# Windows Setup integration gate for a fresh, disposable GitHub-hosted runner.
# Do not run the installer smoke test on a developer or user's desktop.
param([Parameter(Mandatory)][ValidatePattern('^\d+\.\d+\.\d+-preview\.\d+$')][string]$Version)
$ErrorActionPreference = 'Stop'
if ($env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows' -or
    $env:GITHUB_REPOSITORY -ne 'pasariga/snapline' -or $env:SNAPLINE_TEST_PROFILE) {
    throw 'Expected a disposable hosted Windows runner without a profile override.'
}
$root = Split-Path -Parent $PSScriptRoot
$dir = Join-Path $root "dist\release\$Version"
$base = "Snapline-$Version-win-x64"
$setup = Join-Path $dir "$base-Setup.exe"
$portable = Join-Path $dir "$base-Portable.exe"
$checksums = @(Get-Content -LiteralPath (Join-Path $dir 'SHA256SUMS.txt'))
if ($checksums.Count -ne 2) { throw 'Expected two checksums.' }
foreach ($path in $setup, $portable) {
    $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
    if ($checksums -notcontains "$hash  $([IO.Path]::GetFileName($path))") { throw 'SHA-256 mismatch.' }
}
if ((Get-Item -LiteralPath $portable).VersionInfo.ProductName -cne 'Snapline Preview') {
    throw 'Not a Preview executable.'
}
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$uninstall = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall'
$id = "$uninstall\{EF8B4FE6-8091-4B9A-BEBF-B73662307D9B}_is1"
$profileDir = Join-Path $env:LOCALAPPDATA 'Snapline Windows Preview'
$installDir = Join-Path $env:LOCALAPPDATA 'Programs\Snapline Windows Preview'
function Startup([string]$name) {
    if (Test-Path -LiteralPath $run) { return (Get-Item -LiteralPath $run).GetValue($name) }
}
function AssertNoStable {
    if ((Test-Path -LiteralPath "$uninstall\{A18943D2-808C-47D6-8F51-299925DCE31C}_is1") -or
        (Test-Path -LiteralPath "$env:LOCALAPPDATA\Snapline Windows") -or
        (Test-Path -LiteralPath "$env:LOCALAPPDATA\Programs\Snapline Windows") -or
        (Startup 'SnaplineWindows')) { throw 'Stable state exists on the runner.' }
}
AssertNoStable
if ((Test-Path -LiteralPath $profileDir) -or (Test-Path -LiteralPath $installDir) -or
    (Test-Path -LiteralPath $id) -or (Startup 'SnaplineWindowsPreview')) { throw 'Runner not clean.' }

$silent = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART')
$install = Start-Process -FilePath $setup -ArgumentList ($silent + '/MERGETASKS="startup"') -Wait -PassThru
if ($install.ExitCode -ne 0) { throw "Preview install failed ($($install.ExitCode))." }
$installed = Join-Path $installDir 'SnaplinePreview.exe'
if ((Get-ItemPropertyValue -LiteralPath $id -Name DisplayVersion) -ne $Version -or
    (Startup 'SnaplineWindowsPreview') -ne ('"{0}"' -f $installed) -or
    (Get-FileHash -LiteralPath $installed).Hash -ne (Get-FileHash -LiteralPath $portable).Hash) {
    throw 'Preview install, startup command or installed binary did not match.'
}
$process = Start-Process -FilePath $installed -PassThru
try {
    if ($process.WaitForExit(8000)) { throw 'Preview exited before the startup check.' }
    $settings = Get-Content -LiteralPath "$profileDir\settings.json" -Raw | ConvertFrom-Json
    if ($settings.catchClipboard -ne $false -or $settings.hotKey -ne 'Ctrl+Alt+Shift+P') {
        throw 'Unexpected Preview defaults.'
    }
    $log = Join-Path $profileDir 'log.txt'
    if (!(Select-String -LiteralPath $log -SimpleMatch 'Watching ' -Quiet) -or
        (Select-String -LiteralPath $log -SimpleMatch 'Could not start:', 'Could not register the shortcut' -Quiet)) {
        throw 'Preview failed to initialize.'
    }
    $second = Start-Process -FilePath $portable -PassThru
    try {
        if (!$second.WaitForExit(15000) -or $second.ExitCode -ne 0 -or $process.HasExited) {
            throw 'Installed and portable Previews did not share the Preview instance.'
        }
    } finally {
        if (!$second.HasExited) { $second.Kill(); $second.WaitForExit() }
    }
    AssertNoStable
} finally {
    if (!$process.HasExited) { $process.Kill(); $process.WaitForExit() }
}
$remove = Start-Process -FilePath "$installDir\unins000.exe" -ArgumentList $silent -PassThru -Wait
if ($remove.ExitCode -ne 0 -or (Test-Path -LiteralPath $installed) -or (Test-Path -LiteralPath $id) -or
    (Startup 'SnaplineWindowsPreview') -or !(Test-Path -LiteralPath "$profileDir\settings.json")) {
    throw 'Preview uninstall failed or removed profile data.'
}
AssertNoStable
Write-Host 'Preview install, launch, single instance, profile, startup and removal passed.'
