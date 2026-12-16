using System.IO.Compression;
using System.Security.Cryptography;
using Snapline.Core;

if (args.Length != 1) throw new ArgumentException("Expected a new synthetic fixture directory.");
string dir = Path.GetFullPath(args[0]);
string Dest(string name) => Path.Combine(dir, name);
byte[] Read(int id) => File.ReadAllBytes(Dest($"fixture{id}.png"));
var entries = new[]
{
    new ReportImage(Guid.NewGuid(), Read(3), "Start <sample> & inspect"),
    new ReportImage(Guid.NewGuid(), Read(1), "实验记录 · 中文"),
    new ReportImage(Guid.NewGuid(), Read(2), "Result \"42\""),
};
void Reject<T>(Action action) where T : Exception
{
    try { action(); }
    catch (T) { return; }
    throw new Exception($"Expected {typeof(T).Name}");
}
var settings = Directory.CreateDirectory(Dest("Snapline Windows"));
var originals = settings.CreateSubdirectory("Originals");
var inbox = Directory.CreateDirectory(Dest("Inbox"));
Reject<IOException>(() => CaptureReport.CheckDestination(Path.Combine(originals.FullName, "report.docx"),
    settings.FullName, inbox.FullName));
Reject<IOException>(() => CaptureReport.CheckDestination(Path.Combine(inbox.FullName, "report.docx"),
    settings.FullName, inbox.FullName));
CaptureReport.CheckDestination(Dest("report.docx"), settings.FullName, inbox.FullName);
var target = Dest("report.docx");
var invalid = Dest("invalid.docx");
CaptureReport.SaveNew(target, "Offline walkthrough", entries, false);
var hash = SHA256.HashData(File.ReadAllBytes(target));
Reject<IOException>(() => CaptureReport.SaveNew(target, "Must not replace", [entries[2]], true));
// An occupied name must be rejected before the writer starts building a report.
var malformed = entries[0] with { Caption = "\u0001" };
Reject<IOException>(() => CaptureReport.SaveNew(target, "", [entries[1], malformed], false));
var occupiedDirectory = Directory.CreateDirectory(Dest("folder.docx"));
Reject<IOException>(() => CaptureReport.SaveNew(occupiedDirectory.FullName, "", [malformed], false));
var raced = Dest("raced.docx");
var late = new LateCollision(entries, () => File.WriteAllText(raced, "other writer"));
Reject<IOException>(() => CaptureReport.SaveNew(raced, "", late, false));
if (File.ReadAllText(raced) != "other writer") throw new Exception("Late collision overwritten");
if (!SHA256.HashData(File.ReadAllBytes(target)).SequenceEqual(hash)) throw new Exception("Overwritten");
Reject<ArgumentException>(() => CaptureReport.SaveNew(Dest("fixture1.png"), "bad extension", entries, false));
Reject<ArgumentException>(() => CaptureReport.SaveNew(invalid, "", [], false));
Reject<ArgumentException>(() => CaptureReport.SaveNew(invalid, "", [entries[1], entries[1]], false));
Reject<ArgumentException>(() => CaptureReport.SaveNew(invalid, "", Enumerable.Range(1, 33)
    .Select(_ => entries[0] with { Id = Guid.NewGuid() }).ToArray(), false));
Reject<InvalidDataException>(() => CaptureReport.SaveNew(invalid, "", [entries[0], entries[1] with { Png = [] }], false));
Reject<System.Xml.XmlException>(() => CaptureReport.SaveNew(invalid, "", [entries[0], entries[1] with { Caption = "\u0001" }], false));
if (File.Exists(invalid) || Directory.GetFiles(dir, "*.tmp").Any()) throw new Exception("Partial output");
using (var zip = ZipFile.OpenRead(target))
{
    for (int i = 0; i < entries.Length; i++)
    {
        using var stream = zip.GetEntry($"word/media/step-{i + 1:D3}.png")!.Open();
        if (!SHA256.HashData(stream).SequenceEqual(SHA256.HashData(entries[i].Png))) throw new Exception("Reordered");
    }
}
CaptureReport.SaveNew(Dest("rtl.docx"), "تجربة", [entries[1] with { Caption = "صورة" }], true);
Console.WriteLine("Writer checks passed: orders, no overwrite, format, selection, mid-write failure cleanup, RTL export.");

// Simulate another writer taking the destination after validation, during packaging.
sealed class LateCollision(ReportImage[] images, Action takeName) : IReadOnlyList<ReportImage>
{
    public int Count => images.Length;
    public ReportImage this[int index]
    {
        get
        {
            if (index == 0) takeName();
            return images[index];
        }
    }
    public IEnumerator<ReportImage> GetEnumerator() => ((IEnumerable<ReportImage>)images).GetEnumerator();
    System.Collections.IEnumerator System.Collections.IEnumerable.GetEnumerator() => GetEnumerator();
}
