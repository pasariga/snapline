using Snapline.Core;

if (args.Length != 1 || args[0] is not ("stable" or "preview"))
    throw new ArgumentException("Pass stable or preview as the expected channel.");
var preview = args[0] == "preview";
var profile = preview ? "Snapline Windows Preview" : "Snapline Windows";
var instance = preview ? "SnaplineWindowsPreview" : "SnaplineWindows";
void Require(bool ok, string label)
{
    if (!ok) throw new InvalidOperationException(label);
}

Require(ReleaseChannel.ProfileFor(null) == profile, "Wrong profile");
Require(ReleaseChannel.InstanceFor(null) == instance, "Wrong mutex, toggle or startup key");
Require(ReleaseChannel.DefaultHotKey == (preview ? "Ctrl+Alt+Shift+P" : "Ctrl+Alt+Shift+T"), "Shortcut");
Require(ReleaseChannel.CatchClipboard == !preview, "Clipboard default");
Require(ReleaseChannel.InstanceFor("SnaplineSessionDiagnostics") == instance + "Diagnostics", "Test mutex");
var prefix = preview ? Path.Combine(profile, "Diagnostics") : "";
var diagnostic = Path.Combine(prefix, "SnaplineSessionDiagnostics");
foreach (var unsafeName in new[] { "", "Snapline", "Snapline Windows", "Snapline Windows Preview",
    @"C:\Temp", @"Snapline\..\Snapline Windows", "SnaplineA.", "Snapline/../", "/tmp", ".." })
    Require(ReleaseChannel.ProfileFor(unsafeName) == diagnostic, "Unsafe name");
const string ciProfile = "SnaplineWindowsCi-Snapline-1.6.2-windows.2-win-x64-Portable";
Require(ReleaseChannel.ProfileFor(ciProfile) == Path.Combine(prefix, ciProfile), "CI profile");
Console.WriteLine($"{args[0]} identity, profile isolation, hotkey and clipboard defaults passed.");
