import Foundation

/// Opting in watches future changes, not the clipboard that was already there.
/// Every observed change replaces the previous ticket. A pending delayed
/// capture must not survive opt-out, even if the user opts back in immediately.
struct ClipboardConsent {
    private var lastCount: Int?
    private var ticket: UUID?

    mutating func enable(at current: Int) {
        lastCount = current
        ticket = nil
    }

    mutating func disable() {
        lastCount = nil
        ticket = nil
    }

    mutating func observe(_ current: Int) -> UUID? {
        guard let lastCount, lastCount != current else { return nil }
        self.lastCount = current
        let request = UUID()
        ticket = request
        return request
    }

    func permits(_ request: UUID, at current: Int) -> Bool {
        ticket == request && lastCount == current
    }

    mutating func consume(_ request: UUID, at current: Int) -> Bool {
        guard permits(request, at: current) else { return false }
        ticket = nil
        return true
    }
}
