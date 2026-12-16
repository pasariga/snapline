import Foundation
#if canImport(Darwin)
import Darwin
#else
import Glibc
#endif

/// Holds only an explicitly selected, fresh PNG and its caption. Never a
/// source URL, file name or pointer back to the live line.
struct ReportDraft: Sendable {
    enum Failure: Error { case selection, tooLarge, destination, save }
    struct Step: Identifiable, Sendable {
        let id: UUID
        let png: Data
        var caption = ""
    }

    static let maxBytes = 48 * 1024 * 1024
    var title = ""
    private(set) var steps: [Step] = []

    func index(_ id: UUID) -> Int? { steps.firstIndex { $0.id == id } }

    mutating func add(_ id: UUID, png: Data) throws {
        guard index(id) == nil, !png.isEmpty else { throw Failure.selection }
        guard steps.count < 32, png.count <= Self.maxBytes - steps.reduce(0, { $0 + $1.png.count }) else {
            throw Failure.tooLarge
        }
        steps.append(Step(id: id, png: png))
    }

    /// Work on a copy until every selection has been decoded. No import
    /// bookmarks or paths survive in the result, and a failure adds nothing.
    func importing(_ urls: [URL], outside managed: URL,
                   freeze: (URL) throws -> Data) throws -> ReportDraft {
        guard !urls.isEmpty else { throw Failure.selection }
        guard urls.count <= 32 - steps.count else { throw Failure.tooLarge }
        let storage = managed.resolvingSymlinksInPath().path.lowercased()
        var result = self
        var seen = Set<URL>()
        for url in urls {
            guard url.isFileURL, !url.path.utf8.contains(0),
                  seen.insert(url.standardizedFileURL).inserted else { throw Failure.selection }
            let canonical = url.resolvingSymlinksInPath().path
            guard url.path == canonical, canonical.lowercased() != storage,
                  !canonical.lowercased().hasPrefix(storage + "/") else { throw Failure.selection }
            try result.add(UUID(), png: freeze(url))
        }
        return result
    }

    mutating func remove(_ id: UUID) { steps.removeAll { $0.id == id } }

    mutating func move(_ id: UUID, by offset: Int) {
        guard let from = index(id), offset == 1 || offset == -1,
              steps.indices.contains(from + offset) else { return }
        steps.swapAt(from, from + offset)
    }

    mutating func setCaption(_ value: String, for id: UUID) {
        guard let i = index(id) else { return }
        steps[i].caption = String(value.prefix(400))
    }

    enum Format: String, Sendable { case html, docx }

    /// Write one step at a time, avoiding a second in-memory report copy.
    func export(to url: URL, outside managedFolder: URL, rtl: Bool, format: Format = .html) throws {
        guard !steps.isEmpty else { throw Failure.selection }
        try ReportFile.create(url, outside: managedFolder, format: format) { output in
            if format == .docx {
                return try ReportDOCX.write(self, rtl: rtl, to: output)
            }
            func write(_ str: String) throws { try output.write(contentsOf: Data(str.utf8)) }

            let heading = Self.escaped(String(title.prefix(160)).trimmingCharacters(in: .whitespacesAndNewlines))
            try write("""
            <!doctype html>
            <html lang="\(rtl ? "ar" : "en")" dir="\(rtl ? "rtl" : "ltr")">
            <head>
            <meta charset="utf-8">
            <meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>\(heading.isEmpty ? "Snapline" : heading)</title>
            <style>
            body { margin: auto; padding: 4vw; max-width: 56rem; font: 1rem/1.5 system-ui, sans-serif;
                   color: #192433; background: #f2f6fa; overflow-wrap: anywhere }
            h1 { line-height: 1.2; margin: 0 0 2rem }
            figure { margin: 0 0 2rem; padding: 1rem; border-radius: 16px; background: white;
                     border: 1px solid #dce4ed; break-inside: avoid }
            img { display: block; margin: auto; max-width: 100%; height: auto }
            figcaption { display: flex; gap: .75rem; align-items: baseline; padding-top: .8rem }
            strong { color: #1d5086; font-variant-numeric: tabular-nums }
            bdi { white-space: pre-wrap }
            @media print {
              body { padding: 0; background: white; font-size: 10pt }
              figure { padding: 0; border: 0; margin-bottom: 7mm }
              img { max-height: 60vh; object-fit: contain }
            }
            </style></head><body>
            """)
            if !heading.isEmpty { try write("<h1 dir=\"auto\">\(heading)</h1>") }
            for (i, step) in steps.enumerated() {
                let caption = Self.escaped(step.caption)
                try write("<figure><img alt=\"\(caption)\" src=\"data:image/png;base64,")
                try output.write(contentsOf: step.png.base64EncodedData())
                try write("\"><figcaption><strong>\(i + 1)</strong><bdi>\(caption)</bdi></figcaption></figure>\n")
            }
            try write("</body></html>\n")
        }
    }

    static func escaped(_ source: String) -> String {
        source.replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<", with: "&lt;")
            .replacingOccurrences(of: ">", with: "&gt;")
            .replacingOccurrences(of: "\"", with: "&quot;")
            .replacingOccurrences(of: "'", with: "&#39;")
    }
}

/// Keep the final name absent until the whole report is flushed. linkat
/// publishes without replacing a prior file, even if two saves race. A
/// filesystem without hard links fails closed rather than overwriting.
private enum ReportFile {
    static func create(_ url: URL, outside managed: URL, format: ReportDraft.Format, write: (FileHandle) throws -> Void) throws {
        guard url.isFileURL, url.pathExtension.lowercased() == format.rawValue,
              !url.lastPathComponent.hasPrefix("."), !url.path.utf8.contains(0) else {
            throw ReportDraft.Failure.destination
        }
        let parent = url.deletingLastPathComponent()
        let canonical = parent.resolvingSymlinksInPath()
        let managedPath = managed.resolvingSymlinksInPath().path.lowercased()
        let path = canonical.path.lowercased()
        guard parent.path == canonical.path, path != managedPath, !path.hasPrefix(managedPath + "/") else {
            throw ReportDraft.Failure.destination
        }
        #if os(macOS)
        guard (try? canonical.resourceValues(forKeys: [.volumeIsLocalKey]).volumeIsLocal) == true else {
            throw ReportDraft.Failure.destination
        }
        #endif
        let directory = try openFolder(canonical)
        defer { close(directory) }

        // A common retry should not write another copy of every image.
        // This check is only an optimization. linkat below is authoritative.
        var info = stat()
        guard fstatat(directory, url.lastPathComponent, &info, AT_SYMLINK_NOFOLLOW) != 0,
              errno == ENOENT else { throw ReportDraft.Failure.save }

        let tmp = ".snapline-" + UUID().uuidString + ".partial"
        let fd = openat(directory, tmp, O_CREAT | O_EXCL | O_WRONLY | O_CLOEXEC | O_NOFOLLOW, 0o600)
        guard fd >= 0 else { throw ReportDraft.Failure.save }
        defer { _ = unlinkat(directory, tmp, 0) }
        let output = FileHandle(fileDescriptor: fd, closeOnDealloc: true)
        try write(output)
        try output.synchronize()
        try output.close()
        guard linkat(directory, tmp, directory, url.lastPathComponent, 0) == 0 else {
            throw ReportDraft.Failure.save
        }
    }

    private static func openFolder(_ url: URL) throws -> Int32 {
        let flags = O_RDONLY | O_DIRECTORY | O_NOFOLLOW | O_CLOEXEC
        var handle = open("/", flags)
        guard handle >= 0 else { throw ReportDraft.Failure.destination }
        for component in url.pathComponents.dropFirst() {
            let child = openat(handle, component, flags)
            close(handle)
            guard child >= 0 else { throw ReportDraft.Failure.destination }
            handle = child
        }
        return handle
    }
}
