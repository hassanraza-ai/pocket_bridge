import Foundation

struct Desktop {
    let address: String
    let fingerprint: String
    var origin: String { "https://\(address):8443" }

    init?(qr: String) {
        let parts = qr.components(separatedBy: ":8443/#pb1=")
        guard parts.count == 2, parts[0].hasPrefix("https://"),
              parts[1].utf8.count == 64, parts[1].allSatisfy({ "0123456789abcdef".contains($0) })
        else { return nil }
        let ip = String(parts[0].dropFirst(8))
        let numbers = ip.split(separator: ".", omittingEmptySubsequences: false).compactMap { UInt8($0) }
        guard numbers.count == 4, numbers.map({ String($0) }).joined(separator: ".") == ip,
              numbers[0] == 10 || (numbers[0] == 172 && (16...31).contains(numbers[1]))
                || (numbers[0] == 192 && numbers[1] == 168)
        else { return nil }
        address = ip
        fingerprint = parts[1]
    }
}

enum Wire {
    static func code(_ text: String) -> String? {
        let value = text.lowercased().filter { !$0.isWhitespace }
        guard value.utf8.count == 16 && value.allSatisfy({ "0123456789abcdef".contains($0) })
        else { return nil }
        return value
    }

    static func motion(_ milliseconds: Double, acceleration: [Double]?, gyro: [Double]?) -> Data? {
        guard (acceleration?.count ?? 3) == 3, (gyro?.count ?? 3) == 3,
              milliseconds >= 0 else { return nil }
        let degrees = 180 / Double.pi
        // Core Motion reports g and radians/s. Match Android axes and browser alpha/beta/gamma.
        var values: [Double?] = [milliseconds]
        for axis in 0...2 { values.append(acceleration.map { -9.80665 * $0[axis] }) }
        for axis in [2, 0, 1] { values.append(gyro.map { degrees * $0[axis] }) }
        guard let body = try? JSONEncoder().encode(values) else { return nil }
        return Data([3]) + body
    }
}

struct AudioBlocks {
    private var pending = Data()

    mutating func append(_ bytes: Data, emit: (Data) -> Void) {
        pending.append(bytes)
        while pending.count >= 1920 {
            emit(Data([2]) + pending.prefix(1920))
            pending.removeFirst(1920)
        }
    }
}
