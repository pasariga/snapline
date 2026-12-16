import Foundation

@main
struct CheckIsolation {
    static func main() throws {
        let base = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
        let stable = AppChannel(bundleID: "app.snapline.Snapline")
        precondition(AppChannel.previewID == "app.snapline.Snapline.preview")
        let preview = AppChannel(bundleID: AppChannel.previewID)
        let bare = AppChannel(bundleID: nil)
        precondition(!stable.isPreview && preview.isPreview && bare.isPreview)
        precondition(stable.storage(in: base).lastPathComponent == "Snapline")
        precondition(preview.storage(in: base).lastPathComponent == "Snapline Preview")
        precondition(bare.storage(in: base) == preview.storage(in: base))
        let stableRoot = stable.storage(in: base)
        let live = stableRoot.appendingPathComponent("Screenshots", isDirectory: true)
        let alias = base.appendingPathComponent("linked", isDirectory: true)
        try FileManager.default.createDirectory(at: live, withIntermediateDirectories: true)
        try FileManager.default.createSymbolicLink(at: alias, withDestinationURL: live)
        precondition(!stable.blocksStableStorage(live, in: base))
        for channel in [preview, bare] {
            precondition(channel.blocksStableStorage(stableRoot, in: base))
            precondition(channel.blocksStableStorage(live, in: base))
            precondition(channel.blocksStableStorage(alias, in: base))
            precondition(!channel.blocksStableStorage(preview.storage(in: base), in: base))
            precondition(!channel.blocksStableStorage(base.appendingPathComponent("Snapline2"), in: base))
        }
        var gate = ClipboardConsent()
        precondition(gate.observe(20) == nil)
        gate.enable(at: 20)
        precondition(gate.observe(20) == nil)
        let cancelled = gate.observe(21)!
        precondition(gate.permits(cancelled, at: 21))
        gate.disable()
        precondition(!gate.permits(cancelled, at: 21))
        gate.enable(at: 21)
        precondition(!gate.consume(cancelled, at: 21))
        precondition(gate.observe(21) == nil)
        let previous = gate.observe(22)!
        precondition(!gate.permits(previous, at: 23))
        let latest = gate.observe(23)!
        precondition(!gate.consume(previous, at: 23))
        precondition(gate.consume(latest, at: 23))
        precondition(!gate.consume(latest, at: 23))
        print("Clipboard consent: future changes only, opt-out, re-enable, replacement, single use passed")
        print("Channel isolation: stable, preview and unbundled storage, links and boundary passed")
    }
}
