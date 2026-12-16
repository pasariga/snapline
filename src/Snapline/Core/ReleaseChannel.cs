using System.IO;

namespace Snapline.Core;

internal static class ReleaseChannel
{
#if SNAPLINE_PREVIEW
    public const string Profile = "Snapline Windows Preview";
    public const string Instance = "SnaplineWindowsPreview";
    public const string DefaultHotKey = "Ctrl+Alt+Shift+P";
    public const bool CatchClipboard = false;
#else
    public const string Profile = "Snapline Windows";
    public const string Instance = "SnaplineWindows";
    public const string DefaultHotKey = "Ctrl+Alt+Shift+T";
    public const bool CatchClipboard = true;
#endif

    // Diagnostics use a single directory name, never a rooted or relative path.
    // In particular, a stale test variable must not select the stable folder.
    public static string ProfileFor(string? testName)
    {
        if (testName is null) return Profile;
        if (!testName.StartsWith("Snapline", StringComparison.Ordinal) ||
            testName.Length is <= 8 or > 120 ||
            testName.EndsWith('.') ||
            testName.Any(c => !char.IsAsciiLetterOrDigit(c) && c is not ('-' or '_' or '.')))
            testName = "SnaplineSessionDiagnostics";
#if SNAPLINE_PREVIEW
        return Path.Combine(Profile, "Diagnostics", testName);
#else
        return testName;
#endif
    }

    public static string InstanceFor(string? testName)
        => testName is null ? Instance : Instance + "Diagnostics";
}
