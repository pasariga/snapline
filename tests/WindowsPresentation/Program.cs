// Headless production catalogue and compositing tests. No desktop or user settings.
using System.Globalization;
using System.Reflection;
using System.Text.RegularExpressions;
using Snapline.Core;
using Snapline.UI;

static void Check(bool passed, string name)
{
    if (!passed) throw new InvalidOperationException(name);
}

var captions = typeof(Strings).GetProperties(BindingFlags.Static | BindingFlags.Public)
    .Where(p => p.PropertyType == typeof(string) && p.Name != nameof(Strings.Language)).ToArray();
var locales = new[] { "en", "ar", "zh-CN" };
var system = CultureInfo.GetCultureInfo("en-US");
var catalogue = new Dictionary<string, Dictionary<string, string>>();
foreach (var language in locales)
{
    Strings.Refresh(language, system);
    var entries = captions.ToDictionary(property => property.Name, property => (string)property.GetValue(null)!);
    foreach (string colour in new[] { "bronze", "gray", "black", "white", "red", "blue", "green", "gold", "pink", "purple" })
        entries["rope:" + colour] = Strings.ColorName(colour);
    foreach (string peg in new[] { "wood", "metal", "mixed", "red", "blue", "green", "yellow" })
        entries["peg:" + peg] = Strings.PegName(peg);
    foreach (string note in new[] { "yellow", "pink", "blue", "green", "orange" })
        entries["paper:" + note] = Strings.NoteName(note);
    catalogue.Add(language, entries);
}
foreach (var (key, english) in catalogue["en"])
{
    Check(!string.IsNullOrWhiteSpace(english), $"Missing source {key}");
    Check(Regex.IsMatch(catalogue["zh-CN"][key], @"[\u4e00-\u9fff]"), $"Missing Chinese {key}");
    Check(Regex.IsMatch(catalogue["ar"][key], @"[\u0621-\u064a]"), $"Missing Arabic {key}");
    static string Slots(string format) => string.Join(';', Regex.Matches(format, @"\{\d+\}").Select(m => m.Value).Order());
    foreach (string language in locales)
    {
        var text = catalogue[language][key];
        Check(Slots(text) == Slots(english), $"{language} placeholders for {key}");
        _ = string.Format(CultureInfo.InvariantCulture, text, "first", "second");
    }
}
int events = 0;
Strings.LanguageChanged += () => events++;
foreach (var (name, auto) in new[] { ("zh-CN","zh-CN"), ("zh-SG","zh-CN"), ("en-US","en"), ("ar-EG","ar"), ("de-DE","en") })
{
    foreach (string? choice in new string?[] { "auto", "en", "ar", "zh-CN", "invalid", null })
    {
        string expected = choice != null && locales.Contains(choice) ? choice : auto;
        int expectedEvents = events + (Strings.Language == expected ? 0 : 1);
        Strings.Refresh(choice, CultureInfo.GetCultureInfo(name));
        Check(Strings.Language == expected && Strings.IsRtl == (expected == "ar") && expectedEvents == events,
            $"Language refresh for {choice} under {name}");
        Check(Strings.StoryboardTitle == catalogue[expected][nameof(Strings.StoryboardTitle)], "Stale review title");
    }
}
Strings.Refresh("zh-CN", system);
Check(Strings.Review == "审阅…" && Strings.SaveDocx == "保存 DOCX" &&
    Strings.ApplyDraft == "应用到草稿" && Strings.DiscardEdits == "放弃更改", "Review vocabulary");

// Independently evaluate all channel × coverage pairs using float blending.
byte[] pixels = new byte[256 * 256 * 4];
for (int i = 0; i < pixels.Length; i += 4)
{
    int sample = i / 4;
    pixels[i] = (byte)(sample & 255);
    pixels[i + 1] = (byte)(255 - pixels[i]);
    pixels[i + 2] = 42;
    pixels[i + 3] = (byte)(sample >> 8);
}
var original = pixels.ToArray();
ReportMatte.OnWhite(pixels);
for (int i = 0; i < pixels.Length; i += 4)
{
    Check(pixels[i + 3] == 255, "Leaked transparency");
    double coverage = original[i + 3] / 255.0;
    for (int channel = i; channel < i + 3; ++channel)
        Check(pixels[channel] == Math.Round(coverage * original[channel] + (1 - coverage) * 255), "Wrong matte RGB");
}
var once = pixels.ToArray();
ReportMatte.OnWhite(pixels);
Check(once.SequenceEqual(pixels), "Opaque pixels changed");
Console.WriteLine($"{catalogue["en"].Count} captions × 3 languages, 30 locale choices, 65,536 colour/alpha pairs passed.");
