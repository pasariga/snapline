// Headless review → draft → production DOCX test. Only synthetic 6 × 4 PNGs.
using System.IO.Compression;
using System.Xml.Linq;
using Snapline.Core;

static void Check(bool pass, string reason)
{
    if (!pass) throw new Exception(reason);
}
static void Reject(Action action)
{
    try { action(); }
    catch (ArgumentException) { return; }
    throw new Exception("Invalid review accepted");
}
static ReportImage Image(string png, string label) => new(Guid.NewGuid(), Convert.FromBase64String(png), label);
var red = Image("iVBORw0KGgoAAAANSUhEUgAAAAYAAAAECAIAAAAiZtkUAAAAEklEQVR4nGP8z4AOmDBEiBQCAEwxAQdOPbOMAAAAAElFTkSuQmCC", "red");
var green = Image("iVBORw0KGgoAAAANSUhEUgAAAAYAAAAECAIAAAAiZtkUAAAAE0lEQVR4nGNkaGBAA0zoAsQKAQAmfACIHQ+8MQAAAABJRU5ErkJggg==", "green");
var blue = Image("iVBORw0KGgoAAAANSUhEUgAAAAYAAAAECAIAAAAiZtkUAAAAFElEQVR4nGNkYPjPgAqYGDAAcUIASjMBB9Hi+psAAAAASUVORK5CYII=", "blue");
ReportImage?[] rows = [null, red, null, green, null, blue];
Reject(() => new ReportStoryboard([null]));
Reject(() => new ReportStoryboard([red, red]));
Reject(() => new ReportStoryboard(rows, Guid.Empty));
Reject(() => new ReportStoryboard(Enumerable.Range(0, 33).Select(i => green with { Id = Guid.NewGuid() })));
var one = new ReportStoryboard([null, green]);
Check(!one.Step(-1, false) && !one.Step(1, true) && one.Current == green, "Single step");
var cancelled = new ReportStoryboard(rows, red.Id);
cancelled.SetCaption("should not persist");
cancelled.Step(1, true);
Check(rows[1] == red && red.Caption == "red" && rows[3] == green, "Cancel changed the underlying draft");

var review = new ReportStoryboard(rows, blue.Id);
Check(review.Count == 3 && review.Index == 2 && !review.Step(1, true), "Start from checked step");
review.SetCaption("实验 & <步骤>");
Check(review.Step(-1, true) && review.Step(-1, true) && !review.Step(-1, false), "Reorder to start");
Check(review.Current.Png == blue.Png && review.Index == 0, "Caption lost its pixels");
Check(review.Step(1, false) && review.Current.Id == red.Id, "Next");
review.SetCaption("بداية");
Check(review.Step(-1, false) && review.Current.Caption == "实验 & <步骤>", "Previous restores caption");
foreach (var (slot, image) in review.Changes()) rows[slot] = image;
Check(rows[0] == null && rows[2] == null && rows[4] == null, "Moved an unchecked slot");
var export = rows.OfType<ReportImage>().ToArray();
Check(export.Select(x => x.Id).SequenceEqual([blue.Id, red.Id, green.Id]), "Wrong export order");

string path = Path.Combine(Path.GetTempPath(), $"storyboard-{Guid.NewGuid():N}.docx");
CaptureReport.SaveNew(path, "Hand-off", export, false);
try
{
    using var zip = ZipFile.OpenRead(path);
    using var xml = zip.GetEntry("word/document.xml")!.Open();
    XNamespace w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
    var labels = XDocument.Load(xml).Descendants(w + "t").Select(x => x.Value);
    Check(labels.SequenceEqual(["Hand-off", "001   实验 & <步骤>", "002   بداية", "003   green"]), "DOCX headings");
    for (int i = 0; i < export.Length; ++i)
    {
        using var input = zip.GetEntry($"word/media/step-{i + 1:D3}.png")!.Open();
        using var data = new MemoryStream();
        input.CopyTo(data);
        Check(data.ToArray().SequenceEqual(new[] { blue, red, green }[i].Png), "DOCX image order");
    }
}
finally { File.Delete(path); }

// Every supported draft size: shuffle at both edges and keep captions with the right pixels.
var random = new Random(84517);
for (int count = 1; count <= CaptureReport.MaxImages; count++)
{
    var reference = Enumerable.Range(1, count).Select(i => red with { Id = Guid.NewGuid(), Caption = i.ToString() }).ToList();
    var draft = new ReportStoryboard(reference);
    int cursor = 0;
    for (int i = 0; i < 200; ++i)
    {
        int delta = random.Next(2) == 0 ? 1 : -1;
        bool change = random.Next(2) == 1;
        int next = cursor + delta;
        bool valid = next >= 0 && next < count;
        Check(draft.Step(delta, change) == valid, "Wrong boundary decision");
        if (valid)
        {
            var step = reference[cursor];
            if (change) { reference.RemoveAt(cursor); reference.Insert(next, step); }
            cursor = next;
        }
        Check(draft.Index == cursor && draft.Current == reference[cursor], "Wrong active step");
        Check(draft.Changes().Select(x => x.Image).SequenceEqual(reference), "Lost or duplicated step");
    }
}
Console.WriteLine("Storyboard: cancel, skipped rows, caption ownership, editable DOCX, 6,400 navigation/reorder checks passed.");
