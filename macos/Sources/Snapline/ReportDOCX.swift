import Foundation

/// The same self-contained, editable A4 layout as the Windows and Linux
/// exporters. No template, executable child process or Office install needed.
enum ReportDOCX {
    private static let rel = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    private static let pkg = "http://schemas.openxmlformats.org/package/2006/relationships"
    private static let draw = "http://schemas.openxmlformats.org/drawingml/2006"

    static func write(_ draft: ReportDraft, rtl: Bool, to output: FileHandle) throws {
        var zip = ReportArchive(output: output)
        try zip.add("[Content_Types].xml", Data("""
            <Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
              <Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
              <Default Extension="png" ContentType="image/png"/>
              <Default Extension="xml" ContentType="application/xml"/>
              <Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
            </Types>
            """.utf8))
        try zip.add("_rels/.rels", Data("""
            <Relationships xmlns="\(pkg)">
              <Relationship Id="main" Type="\(rel)/officeDocument" Target="word/document.xml"/>
            </Relationships>
            """.utf8))

        var links = "<Relationships xmlns=\"\(pkg)\">"
        var document = """
            <w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"
              xmlns:wp="\(draw)/wordprocessingDrawing" xmlns:a="\(draw)/main"
              xmlns:pic="\(draw)/picture" xmlns:r="\(rel)"><w:body>
            """
        let title = try text(String(draft.title.prefix(160)))
        if !title.isEmpty { document += heading(title, size: 34, rtl: rtl) }
        for (i, step) in draft.steps.enumerated() {
            let key = String(format: "%03d", i + 1)
            let caption = try text(step.caption)
            let label = caption.isEmpty ? key : key + "   " + caption
            document += heading(label, size: 23, rtl: rtl)
            document += try image(step.png, id: i + 1, key: key, label: label)
            let target = "media/step-\(key).png"
            links += "<Relationship Id=\"img\(key)\" Type=\"\(rel)/image\" Target=\"\(target)\"/>"
            try zip.add("word/" + target, step.png)
        }
        document += """
            <w:sectPr><w:pgSz w:w="11906" w:h="16838"/>
              <w:pgMar w:top="1134" w:right="1134" w:bottom="1134" w:left="1134"
                w:header="500" w:footer="500" w:gutter="0"/>
            </w:sectPr></w:body></w:document>
            """
        links += "</Relationships>"
        try zip.add("word/_rels/document.xml.rels", Data(links.utf8))
        try zip.add("word/document.xml", Data(document.utf8))
        try zip.finish()
    }

    /// Escape once for both the paragraph and image description. A composed
    /// grapheme can have arbitrarily many scalars, so also bound UTF-8 bytes.
    private static func text(_ string: String) throws -> String {
        guard string.utf8.count <= 16_384 else { throw ReportDraft.Failure.tooLarge }
        var clean = ""
        for c in string.trimmingCharacters(in: .whitespacesAndNewlines).unicodeScalars {
            switch c.value {
            case 9, 10, 13: clean.append(" ")
            case 0..<32, 0xFFFE, 0xFFFF: clean.append("\u{FFFD}")
            default: clean.unicodeScalars.append(c)
            }
        }
        return ReportDraft.escaped(clean)
    }

    private static func heading(_ escaped: String, size: Int, rtl: Bool) -> String {
        """
        <w:p><w:pPr><w:keepNext/><w:keepLines/>\(rtl ? "<w:bidi/>" : "")
          <w:spacing w:before="180" w:after="90"/></w:pPr>
          <w:r><w:rPr><w:b/><w:bCs/><w:color w:val="214462"/>
            <w:sz w:val="\(size)"/><w:szCs w:val="\(size)"/></w:rPr>
            <w:t xml:space="preserve">\(escaped)</w:t></w:r></w:p>
        """
    }

    private static func image(_ png: Data, id: Int, key: String, label: String) throws -> String {
        // Only ReportImage.freeze supplies these bytes. Read the final PNG's
        // IHDR, not a thumbnail's point size or the display's Retina scale.
        guard png.count >= 33, png.starts(with: [137, 80, 78, 71, 13, 10, 26, 10, 0, 0, 0, 13, 73, 72, 68, 82])
        else { throw ReportDraft.Failure.selection }
        let width = png.dropFirst(16).prefix(4).reduce(0) { ($0 << 8) | Int($1) }
        let height = png.dropFirst(20).prefix(4).reduce(0) { ($0 << 8) | Int($1) }
        guard (1...2400).contains(width), (1...2400).contains(height) else {
            throw ReportDraft.Failure.selection
        }
        // Limit to 160 × 208 mm or 96 dpi, preserving aspect ratio.
        let scale = min(9525, 5_760_000 / Double(width), 7_488_000 / Double(height))
        let cx = Int(Double(width) * scale), cy = Int(Double(height) * scale)
        return """
        <w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:drawing><wp:inline>
          <wp:extent cx="\(cx)" cy="\(cy)"/>
          <wp:docPr id="\(id)" name="Step \(key)" descr="\(label)"/>
          <wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>
          <a:graphic><a:graphicData uri="\(draw)/picture"><pic:pic>
            <pic:nvPicPr><pic:cNvPr id="\(id)" name="step-\(key).png"/><pic:cNvPicPr/></pic:nvPicPr>
            <pic:blipFill><a:blip r:embed="img\(key)"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>
            <pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="\(cx)" cy="\(cy)"/></a:xfrm>
              <a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>
          </pic:pic></a:graphicData></a:graphic>
        </wp:inline></w:drawing></w:r></w:p>
        """
    }
}

/// Minimal ZIP32 writer for at most 36 fixed, ASCII-named parts. PNGs are
/// already compressed. Store them directly rather than duplicating the draft
/// in memory. No filenames, timestamps or permissions from the source files.
private struct ReportArchive {
    let output: FileHandle
    private var directory = Data()
    private var count: UInt16 = 0
    private var offset: UInt32 = 0

    init(output: FileHandle) { self.output = output }

    private static let crcTable: [UInt32] = (0..<256).map { byte in
        var c = UInt32(byte)
        for _ in 0..<8 { c = (c >> 1) ^ ((c & 1) == 0 ? 0 : 0xEDB88320) }
        return c
    }

    private static func checksum(_ data: Data) -> UInt32 {
        data.withUnsafeBytes { bytes in
            var crc = UInt32.max
            for byte in bytes {
                crc = (crc >> 8) ^ crcTable[Int(UInt8(truncatingIfNeeded: crc) ^ byte)]
            }
            return ~crc
        }
    }

    mutating func add(_ path: String, _ data: Data) throws {
        let name = Data(path.utf8)
        let size = UInt32(data.count)
        var common = Data()
        common.le16(20) // minimum version 2.0
        common.le16(0)  // flags
        common.le16(0)  // store
        common.le16(0)  // time
        common.le16(33) // January 1, 1980
        common.le32(Self.checksum(data))
        common.le32(size)
        common.le32(size)
        common.le16(UInt16(name.count))
        common.le16(0) // no extra fields

        var local = Data()
        local.le32(0x04034B50)
        local.append(common)
        local.append(name)
        try output.write(contentsOf: local)
        try output.write(contentsOf: data)

        directory.le32(0x02014B50)
        directory.le16(20) // made by
        directory.append(common)
        directory.le16(0) // comment
        directory.le16(0) // disk
        directory.le16(0) // internal attributes
        directory.le32(0) // external attributes
        directory.le32(offset)
        directory.append(name)
        offset += UInt32(local.count) + size
        count += 1
    }

    func finish() throws {
        try output.write(contentsOf: directory)
        var end = Data()
        end.le32(0x06054B50)
        end.le16(0)
        end.le16(0)
        end.le16(count)
        end.le16(count)
        end.le32(UInt32(directory.count))
        end.le32(offset)
        end.le16(0)
        try output.write(contentsOf: end)
    }
}

private extension Data {
    mutating func le16(_ number: UInt16) {
        Swift.withUnsafeBytes(of: number.littleEndian) { append(contentsOf: $0) }
    }

    mutating func le32(_ number: UInt32) {
        Swift.withUnsafeBytes(of: number.littleEndian) { append(contentsOf: $0) }
    }
}
