using System.Buffers.Binary;
using System.IO;
using System.IO.Compression;
using System.Xml;
using System.Xml.Linq;

namespace Snapline.Core;

/// <summary>One reviewed, in-memory PNG. Source paths never enter the document builder.</summary>
internal sealed record ReportImage(Guid Id, byte[] Png, string Caption);

/// <summary>Writes an editable, offline A4 Word document. No Office install or temporary image files.</summary>
internal static class CaptureReport
{
    internal const int MaxImages = 32;
    internal const int MaxBytes = 96 * 1024 * 1024;
    internal const int MaxPixels = 24_000_000;
    private const string Rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships";
    private const string Drawing = "http://schemas.openxmlformats.org/drawingml/2006";
    private static readonly XNamespace W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main";
    private static readonly XNamespace Rels = "http://schemas.openxmlformats.org/package/2006/relationships";

    // Originals.Sweep removes stray files in the backup directory on the next launch.
    // Require a new local document outside app storage, without traversing directory links.
    internal static void CheckDestination(string destination, params string[] managedFolders)
    {
        string path = Path.GetFullPath(destination);
        if (OperatingSystem.IsWindows() && (path.StartsWith(@"\\", StringComparison.Ordinal)
            || new DriveInfo(Path.GetPathRoot(path)!).DriveType == DriveType.Network))
            throw new IOException();
        var roots = managedFolders.Select(folder => Path.TrimEndingDirectorySeparator(Path.GetFullPath(folder)))
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        for (var dir = new DirectoryInfo(Path.GetDirectoryName(path)!); dir != null; dir = dir.Parent)
            if (roots.Contains(Path.TrimEndingDirectorySeparator(dir.FullName))
                || (dir.Attributes & FileAttributes.ReparsePoint) != 0)
                throw new IOException();
    }

    internal static void SaveNew(string destination, string title, IReadOnlyList<ReportImage> images, bool rtl)
    {
        string path = Path.GetFullPath(destination);
        if (!string.Equals(Path.GetExtension(path), ".docx", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("Expected a .docx file.");
        if (images.Count is 0 or > MaxImages || images.Sum(i => i.Png.LongLength) > MaxBytes
            || images.DistinctBy(i => i.Id).Count() != images.Count)
            throw new ArgumentException("Invalid selection.");
        // Retrying the default name shouldn't write up to 96 MiB just to discard it.
        // This is a fast path only: Move below still guards against a concurrent save.
        if (Path.Exists(path)) throw new IOException("The destination already exists.");
        // Stage alongside the destination. Never truncate another file, even after a save-dialog race.
        string stage = Path.Combine(Path.GetDirectoryName(path)!, $".snapline-{Guid.NewGuid():N}.tmp");
        bool created = false;
        try
        {
            using (var stream = new FileStream(stage, FileMode.CreateNew, FileAccess.Write, FileShare.None))
            {
                created = true;
                using var zip = new ZipArchive(stream, ZipArchiveMode.Create);
                Write(zip, title, images, rtl);
            }
            File.Move(stage, path, overwrite: false);
            created = false;
        }
        finally
        {
            if (created) File.Delete(stage);
        }
    }

    private static void Xml(ZipArchive zip, string path, XElement root)
    {
        using var stream = zip.CreateEntry(path).Open();
        root.Save(stream, SaveOptions.DisableFormatting);
    }

    private static XElement Relationship(string id, string type, string target) =>
        new(Rels + "Relationship", new XAttribute("Id", id), new XAttribute("Type", $"{Rel}/{type}"),
            new XAttribute("Target", target));

    private static void Write(ZipArchive zip, string title, IReadOnlyList<ReportImage> images, bool rtl)
    {
        Xml(zip, "[Content_Types].xml", XElement.Parse("""
            <Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
              <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
              <Default Extension="png" ContentType="image/png"/>
              <Default Extension="xml" ContentType="application/xml"/>
              <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
            </Types>
            """));
        Xml(zip, "_rels/.rels", new XElement(Rels + "Relationships", Relationship("main", "officeDocument", "word/document.xml")));
        var links = new XElement(Rels + "Relationships");
        var body = new XElement(W + "body");
        if (!string.IsNullOrWhiteSpace(title)) body.Add(Heading(title.Trim(), 34, rtl));
        for (var i = 0; i < images.Count; ++i)
        {
            ReportImage image = images[i];
            var number = FormattableString.Invariant($"{i + 1:D3}");
            var media = $"media/step-{number}.png";
            var caption = image.Caption.Trim();
            var label = caption.Length == 0 ? number : $"{number}   {caption}";
            body.Add(Heading(label, 23, rtl));
            body.Add(Picture(image.Png, number, i + 1, label));
            links.Add(Relationship($"img{number}", "image", media));
            using var data = zip.CreateEntry("word/" + media, CompressionLevel.NoCompression).Open();
            data.Write(image.Png);
        }
        body.Add(new XElement(W + "sectPr",
            new XElement(W + "pgSz", new XAttribute(W + "w", 11906), new XAttribute(W + "h", 16838)),
            new XElement(W + "pgMar", new[] { "top", "right", "bottom", "left" }.Select(side => new XAttribute(W + side, 1134)),
                new XAttribute(W + "header", 500), new XAttribute(W + "footer", 500), new XAttribute(W + "gutter", 0))));
        Xml(zip, "word/_rels/document.xml.rels", links);
        Xml(zip, "word/document.xml", new XElement(W + "document", new XAttribute(XNamespace.Xmlns + "w", W), body));
    }

    private static XElement Heading(string text, int size, bool rtl) =>
        new(W + "p", new XElement(W + "pPr", new XElement(W + "keepNext"),
            new XElement(W + "keepLines"), rtl ? new XElement(W + "bidi") : null,
            new XElement(W + "spacing", new XAttribute(W + "before", 180), new XAttribute(W + "after", 90))),
            new XElement(W + "r", new XElement(W + "rPr", new XElement(W + "b"), new XElement(W + "bCs"),
                new XElement(W + "color", new XAttribute(W + "val", "214462")),
                new XElement(W + "sz", new XAttribute(W + "val", size)),
                new XElement(W + "szCs", new XAttribute(W + "val", size))),
                new XElement(W + "t", XmlConvert.VerifyXmlChars(text))));

    private static XElement Picture(byte[] data, string number, int index, string label)
    {
        // Inputs come from the pixel-only WPF encoder; the IHDR drives aspect-preserving display size.
        if (data.Length < 33 || !data.AsSpan(0, 8).SequenceEqual(new byte[] {137, 80, 78, 71, 13, 10, 26, 10})
            || !data.AsSpan(8, 8).SequenceEqual("\0\0\0\rIHDR"u8))
            throw new InvalidDataException();
        int w = BinaryPrimitives.ReadInt32BigEndian(data.AsSpan(16));
        int h = BinaryPrimitives.ReadInt32BigEndian(data.AsSpan(20));
        if (w < 1 || h < 1 || (long)w * h > MaxPixels) throw new InvalidDataException();
        // 160 x 208 mm maximum, allowing room for the title and captions. Never enlarge beyond 96 dpi.
        double scale = Math.Min(9525d, Math.Min(5_760_000d / w, 7_488_000d / h));
        long cx = Math.Max(1, (long)(w * scale)), cy = Math.Max(1, (long)(h * scale));
        var inline = XElement.Parse(FormattableString.Invariant($"""
            <wp:inline xmlns:wp="{Drawing}/wordprocessingDrawing" xmlns:a="{Drawing}/main"
                xmlns:pic="{Drawing}/picture" xmlns:r="{Rel}">
              <wp:extent cx="{cx}" cy="{cy}"/>
              <wp:docPr id="{index}" name="Step {number}"/>
              <wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>
              <a:graphic><a:graphicData uri="{Drawing}/picture"><pic:pic>
                <pic:nvPicPr><pic:cNvPr id="{index}" name="step-{number}.png"/><pic:cNvPicPr/></pic:nvPicPr>
                <pic:blipFill><a:blip r:embed="img{number}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
                <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>
                  <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
              </pic:pic></a:graphicData></a:graphic>
            </wp:inline>
            """));
        inline.Element(XName.Get("docPr", Drawing + "/wordprocessingDrawing"))!.SetAttributeValue("descr", label);
        return new XElement(W + "p", new XElement(W + "pPr", new XElement(W + "jc", new XAttribute(W + "val", "center"))),
            new XElement(W + "r", new XElement(W + "drawing", inline)));
    }
}
