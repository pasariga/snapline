import AppKit
import SwiftUI
import UniformTypeIdentifiers

/// A single draft, separate from Settings and the mutable line.
@MainActor
final class ReportWindow: NSObject, NSWindowDelegate, ObservableObject {
    private static var current: ReportWindow?
    private var window: NSWindow?
    @Published var busy = false

    static func show(line: Line) {
        if let open = current?.window {
            NSApp.activate(ignoringOtherApps: true)
            open.makeKeyAndOrderFront(nil)
            return
        }
        let owner = ReportWindow()
        let w = NSWindow(contentRect: NSRect(x: 0, y: 0, width: 680, height: 520),
                         styleMask: [.titled, .resizable, .closable], backing: .buffered, defer: false)
        w.isReleasedWhenClosed = false
        w.isRestorable = false
        w.title = "\(AppChannel.current.displayName) · \(L("Picture report"))"
        w.delegate = owner
        w.contentViewController = NSHostingController(rootView: ReportComposer(line: line, owner: owner))
        owner.window = w
        current = owner
        w.center()
        NSApp.activate(ignoringOtherApps: true)
        w.makeKeyAndOrderFront(nil)
    }

    func windowShouldClose(_ sender: NSWindow) -> Bool { !busy }

    func windowWillClose(_ notification: Notification) {
        window?.contentViewController = nil
        window = nil
        Self.current = nil
    }

    func close() { window?.performClose(nil) }
}

@MainActor
private struct ReportComposer: View {
    @ObservedObject var line: Line
    @ObservedObject var owner: ReportWindow
    @State private var draft = ReportDraft()
    @State private var failure: String?
    @State private var preview: ReportDraft.Step?
    @State private var thumbs: [UUID: NSImage] = [:]

    private var eligible: [Pegged] {
        line.items.filter { !$0.isNote && !$0.falling && !$0.flying }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            TextField(L("Report title"), text: Binding(
                get: { draft.title }, set: { draft.title = String($0.prefix(160)) }
            )).font(.title2).textFieldStyle(.plain)
            HStack {
                Text(L("Only the steps below will be saved.")).foregroundStyle(.secondary)
                Spacer()
                Button(L("Add saved images…")) { chooseFiles() }
                    .keyboardShortcut("o", modifiers: .command)
            }
            ScrollView(.horizontal) {
                HStack {
                    ForEach(eligible) { item in
                        Button { add(item) } label: {
                            Image(nsImage: item.thumb).resizable().scaledToFit().frame(width: 84, height: 56)
                        }
                        .disabled(draft.index(item.id) != nil)
                        .accessibilityLabel(Text(L("Add capture")))
                    }
                }.padding(3)
            }.frame(height: 76)

            if draft.steps.isEmpty {
                ContentUnavailableView(L("No steps selected"), systemImage: "photo.on.rectangle.angled",
                    description: Text(L("Select a capture above or add saved images.")))
            } else {
                ScrollView {
                    VStack(spacing: 8) {
                        ForEach(draft.steps) { step in row(step) }
                    }.padding(4)
                }
            }

            Divider()
            Text(L("Review each frozen image before sharing. Closing discards this draft."))
                .font(.callout).foregroundStyle(.secondary)
            HStack {
                Button(L("Close draft")) { owner.close() }.keyboardShortcut(.cancelAction)
                Spacer()
                if owner.busy { ProgressView().controlSize(.small) }
                Button(L("Save offline HTML…")) { save(.html) }
                    .disabled(draft.steps.isEmpty)
                Button(L("Save editable DOCX…")) { save(.docx) }
                    .disabled(draft.steps.isEmpty).buttonStyle(.borderedProminent)
            }
        }
        .disabled(owner.busy)
        .padding(20)
        .frame(minWidth: 600, minHeight: 460)
        .sheet(item: $preview) { step in
            VStack {
                if let image = NSImage(data: step.png) {
                    Image(nsImage: image).resizable().scaledToFit()
                        .frame(maxWidth: 720, maxHeight: 470)
                }
                Button(L("Back to report")) { preview = nil }.keyboardShortcut(.cancelAction)
            }.padding()
        }
        .alert(L("Picture report"), isPresented: Binding(
            get: { failure != nil }, set: { if !$0 { failure = nil } }
        )) {
            Button(L("OK")) { failure = nil }
        } message: { Text(failure ?? "") }
        .environment(\.layoutDirection, Localization.isRTL ? .rightToLeft : .leftToRight)
    }

    @ViewBuilder
    private func row(_ step: ReportDraft.Step) -> some View {
        let id = step.id
        let i = draft.index(id) ?? 0
        HStack {
            Text("\(i + 1)").monospacedDigit().frame(width: 26)
            Button { preview = step } label: {
                if let thumb = thumbs[id] {
                    Image(nsImage: thumb).resizable().scaledToFit().frame(width: 84, height: 58)
                }
            }.accessibilityLabel(Text(L("Preview image")))
            TextField(L("Caption"), text: Binding(
                get: { draft.steps.first { $0.id == id }?.caption ?? "" },
                set: { draft.setCaption($0, for: id) }
            ), axis: .vertical).lineLimit(1...3)
            Button { draft.move(id, by: -1) } label: {
                Label(L("Move up"), systemImage: "arrow.up")
            }.disabled(i == 0)
            Button { draft.move(id, by: 1) } label: {
                Label(L("Move down"), systemImage: "arrow.down")
            }.disabled(i + 1 == draft.steps.count)
            Button { draft.remove(id); thumbs[id] = nil } label: {
                Label(L("Remove step"), systemImage: "minus.circle")
            }
        }.labelStyle(.iconOnly)
    }

    private func add(_ item: Pegged) {
        guard !owner.busy, eligible.contains(where: { $0.id == item.id }) else { return }
        let url = item.url
        owner.busy = true
        Task { @MainActor in
            defer { owner.busy = false }
            do {
                let (png, previewData) = try await Task.detached(priority: .userInitiated) {
                    let png = try ReportImage.freeze(url)
                    return (png, try ReportImage.thumbnail(png))
                }.value
                guard eligible.contains(where: { $0.id == item.id }),
                      let thumb = NSImage(data: previewData) else {
                    throw ReportDraft.Failure.selection
                }
                try draft.add(item.id, png: png)
                thumbs[item.id] = thumb
            } catch ReportDraft.Failure.tooLarge {
                failure = L("Start a new report after 32 steps or 48 MiB of images.")
            } catch {
                failure = L("Cannot add this capture. Use a local still up to 24 MP and 32 MiB.")
            }
        }
    }

    private func chooseFiles() {
        guard !owner.busy else { return }
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.png, .jpeg, .heic, .tiff]
        panel.canChooseDirectories = false
        panel.allowsMultipleSelection = true
        panel.resolvesAliases = false
        guard panel.runModal() == .OK else { return }
        let urls = panel.urls
        guard !urls.contains(where: { AppChannel.current.blocksStableStorage($0, in: Settings.support) }) else {
            failure = L("No files added. Choose local stills outside Snapline storage, up to 24 MP and 32 MiB each.")
            return
        }
        let before = draft
        let storage = Settings.folder
        owner.busy = true
        Task { @MainActor in
            defer { owner.busy = false }
            do {
                let (updated, thumbnails) = try await Task.detached(priority: .userInitiated) {
                    let batch = try before.importing(urls, outside: storage) { url in
                        try autoreleasepool { try ReportImage.freeze(url) }
                    }
                    var small: [UUID: Data] = [:]
                    for step in batch.steps.dropFirst(before.steps.count) {
                        small[step.id] = try autoreleasepool { try ReportImage.thumbnail(step.png) }
                    }
                    return (batch, small)
                }.value
                var previews = thumbs
                for (id, png) in thumbnails {
                    guard let image = NSImage(data: png) else { throw ReportDraft.Failure.selection }
                    previews[id] = image
                }
                thumbs = previews
                draft = updated
            } catch ReportDraft.Failure.tooLarge {
                failure = L("Start a new report after 32 steps or 48 MiB of images.")
            } catch {
                failure = L("No files added. Choose local stills outside Snapline storage, up to 24 MP and 32 MiB each.")
            }
        }
    }

    private func save(_ format: ReportDraft.Format) {
        guard !owner.busy, !draft.steps.isEmpty else { return }
        let panel = NSSavePanel()
        panel.nameFieldStringValue = "Snapline." + format.rawValue
        panel.allowedContentTypes = [UTType(filenameExtension: format.rawValue) ?? .data]
        panel.message = L("Choose a new name in a local folder outside Snapline storage.")
        guard panel.runModal() == .OK, let url = panel.url else { return }
        guard !AppChannel.current.blocksStableStorage(url.deletingLastPathComponent(), in: Settings.support) else {
            failure = L("Not saved. Try a new name in a local, unlinked folder outside Snapline.")
            return
        }
        let snapshot = draft
        let folder = Settings.folder
        let rtl = Localization.isRTL
        owner.busy = true
        Task { @MainActor in
            defer { owner.busy = false }
            do {
                try await Task.detached(priority: .userInitiated) {
                    try snapshot.export(to: url, outside: folder, rtl: rtl, format: format)
                }.value
                NSWorkspace.shared.activateFileViewerSelecting([url])
            } catch {
                failure = L("Not saved. Try a new name in a local, unlinked folder outside Snapline.")
            }
        }
    }
}
