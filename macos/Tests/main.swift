import Foundation

func rejected(_ action: () throws -> Void) {
    do {
        try action()
        fatalError("operation should have been rejected")
    } catch {}
}

let folder = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true).resolvingSymlinksInPath()
func file(_ name: String) -> URL { folder.appendingPathComponent(name) }
let managed = file("storage")
let fm = FileManager.default
let a = UUID(), b = UUID(), c = UUID()
let one = try Data(contentsOf: file("one.png"))
let two = try Data(contentsOf: file("two.png"))
#if os(macOS)
let encoded = try ReportImage.freeze(file("with-metadata.png"))
precondition(encoded.range(of: Data("fake_private_note".utf8)) == nil)
try fm.createSymbolicLink(at: file("linked.png"), withDestinationURL: file("one.png"))
rejected { _ = try ReportImage.freeze(file("linked.png")) }
rejected { _ = try ReportImage.freeze(file("test")) }
rejected { _ = try ReportImage.freeze(folder) }
try encoded.write(to: file("fresh.png"))
print("Apple ImageIO: converted local PNG, checked metadata and failed inputs")
#else
print("Linux: Apple ImageIO, SwiftUI and AppKit not exercised")
#endif

var draft = ReportDraft()
rejected { try draft.export(to: file("empty.html"), outside: managed, rtl: false) }
rejected { try draft.add(a, png: Data()) }
try draft.add(a, png: one)
try draft.add(b, png: two)
rejected { try draft.add(a, png: two) }
draft.setCaption("first 🧪", for: a)
draft.setCaption("图二 & <script>alert(\"x\")</script> صاحب", for: b)
try draft.add(c, png: one)
draft.setCaption(String(repeating: "👩🏻‍💻", count: 405), for: c)
precondition(draft.steps.last!.caption.count == 400)
draft.remove(c)
draft.move(a, by: -1)
draft.move(b, by: 1)
precondition(draft.steps.map(\.id) == [a,b])
draft.move(a, by: 1)
precondition(draft.steps.map(\.id) == [b,a])
draft.title = "عنوان <img src='file:///must-not-load'> & screenshots"
let dest = file("report.html")
try draft.export(to: dest, outside: managed, rtl: true)
let original = try Data(contentsOf: dest)
draft.title = "changed"
rejected { try draft.export(to: dest, outside: managed, rtl: false) }
let after = try Data(contentsOf: dest)
precondition(after == original)

try fm.createDirectory(at: file("storage/Originals"), withIntermediateDirectories: true)
try fm.createSymbolicLink(at: file("alias"), withDestinationURL: folder)
try fm.createSymbolicLink(at: file("other.html"), withDestinationURL: file("one.png"))
for name in ["storage/blocked.html", "storage/Originals/blocked.html", "alias/x.html",
             "other.html", "fake.png", ".hidden.html", "missing-directory/report.html"] {
    rejected { try draft.export(to: file(name), outside: managed, rtl: false) }
}
let oneAgain = try Data(contentsOf: file("one.png"))
precondition(one == oneAgain)

let locked = draft
let lock = NSLock()
var winners = 0
DispatchQueue.concurrentPerform(iterations: 16) { _ in
    do {
        try locked.export(to: file("race.html"), outside: managed, rtl: false)
        lock.lock()
        winners += 1
        lock.unlock()
    } catch {}
}
precondition(winners == 1)
let leftovers = try fm.contentsOfDirectory(atPath: folder.path).filter { $0.hasSuffix(".partial") }
precondition(leftovers.isEmpty)
var limit = ReportDraft()
for _ in 1...32 { try limit.add(UUID(), png: one) }
rejected { try limit.add(UUID(), png: one) }
rejected { try draft.add(c, png: Data(count: ReportDraft.maxBytes)) }
print("Selection, limits, numbering, path guards and 1/16 exclusive save passed")

// Same fixture and ordering as ci/staging/check_docx.py. Generate the draft
// in a different order and move the portrait step to the end.
var word = ReportDraft()
func saveWord(_ value: ReportDraft, _ name: String, rtl: Bool = false) throws {
    try value.export(to: file(name), outside: managed, rtl: rtl, format: .docx)
}
rejected { try saveWord(word, "empty.docx") }
word.title = "Offline walkthrough"
let colors = ["green", "blue", "red"]
for (id, color) in zip([c, a, b], colors) {
    let source = file("private-synthetic-source-\(color).png")
    try word.add(id, png: Data(contentsOf: source))
}
word.setCaption("Start <sample> & inspect", for: a)
word.setCaption("实验记录 · 中文", for: b)
word.setCaption("Result \"42\"", for: c)
word.move(c, by: 1)
word.move(c, by: 1)
try saveWord(word, "report.docx")
try saveWord(word, "same.DOCX")
try fm.createSymbolicLink(at: file("linked.docx"), withDestinationURL: file("one.png"))
for name in ["report.docx", "linked.docx", "storage/blocked.docx", "alias/out.docx",
             "wrong.html", ".hidden.docx", "report.docx.html"] {
    rejected { try saveWord(locked, name) }
}
rejected { try word.export(to: file("wrong.docx"), outside: managed, rtl: false) }
var bad = ReportDraft()
try bad.add(a, png: one)
try bad.add(b, png: Data([0]))
rejected { try saveWord(bad, "partial.docx") }
precondition(!fm.fileExists(atPath: file("partial.docx").path))
var rtlDraft = locked
rtlDraft.setCaption("أهلا\n文本\u{0} & \"'", for: a)
let frozen = rtlDraft
var wordWinners = 0
DispatchQueue.concurrentPerform(iterations: 16) { _ in
    do {
        try saveWord(frozen, "race.docx", rtl: true)
        lock.lock()
        wordWinners += 1
        lock.unlock()
    } catch {}
}
precondition(wordWinners == 1)
try saveWord(limit, "max.docx")
let wordLeftovers = try fm.contentsOfDirectory(atPath: folder.path).filter { $0.hasSuffix(".partial") }
precondition(wordLeftovers.isEmpty)
print("DOCX: order, format mismatch, path guards, partial cleanup, 32 steps and 1/16 save passed")

// Simulate a picker returning two images with the same filename from
// different folders. ImageIO is covered separately on macOS.
let left = file("left/capture.png"), right = file("right/capture.png")
for url in [left, right] {
    try fm.createDirectory(at: url.deletingLastPathComponent(), withIntermediateDirectories: true)
}
try one.write(to: left)
try two.write(to: right)
func load(_ url: URL) throws -> Data { try Data(contentsOf: url) }
let mixed = try locked.importing([right, left], outside: managed, freeze: load)
precondition(mixed.steps.map(\.png) == [two, one, two, one])
precondition(Set(mixed.steps.map(\.id)).count == 4)
for urls in [[], [left, left], [left, file("not-there.png")],
             [file("alias/one.png")], [file("storage/Originals/one.png")]] {
    rejected { _ = try locked.importing(urls, outside: managed, freeze: load) }
}
rejected { _ = try limit.importing([left], outside: managed) { _ in fatalError("decoded past limit") } }
precondition(locked.steps.map(\.png) == [two, one])
try fm.moveItem(at: left, to: file("moved.png"))
try saveWord(mixed, "mixed.docx")
#if os(macOS)
let picked = try locked.importing([right], outside: managed, freeze: ReportImage.freeze)
precondition(picked.steps.count == 3)
let large = try ReportImage.freeze(file("private-synthetic-source-green.png"))
let thumbnail = try ReportImage.thumbnail(large)
try thumbnail.write(to: file("thumbnail.png"))
#endif
print("Batch picker model: draft isolation, same-name order, failure rollback, frozen export passed")
