import Foundation

/// Only an explicitly packaged stable application may use the stable profile.
/// A preview or an unbundled executable gets separate storage and cannot
/// change system screenshot preferences or register itself at login.
struct AppChannel: Sendable {
    static let current = AppChannel(bundleID: Bundle.main.bundleIdentifier)
    static let stableID = "app.snapline.Snapline"
    static let previewID = "app.snapline.Snapline.preview"

    let isPreview: Bool
    init(bundleID: String?) { isPreview = bundleID != Self.stableID }

    var displayName: String { isPreview ? "Snapline Preview" : "Snapline" }

    func storage(in base: URL) -> URL {
        base.appendingPathComponent(displayName, isDirectory: true)
    }

    /// A second installation may have redirected macOS into its inbox. Never
    /// treat that inbox as a source of new captures in the preview.
    func blocksStableStorage(_ url: URL, in base: URL) -> Bool {
        guard isPreview, url.isFileURL else { return false }
        let root = base.appendingPathComponent("Snapline", isDirectory: true)
            .resolvingSymlinksInPath().path.lowercased()
        let candidate = url.resolvingSymlinksInPath().path.lowercased()
        return candidate == root || candidate.hasPrefix(root + "/")
    }
}
