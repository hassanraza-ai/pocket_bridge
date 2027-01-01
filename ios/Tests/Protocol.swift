// Run as a Swift script after Wire.swift.
let pin = String(repeating: "a", count: 64)
let source = "https://192.168.42.10:8443/#pb1=" + pin
precondition(Desktop(qr: source)?.origin == "https://192.168.42.10:8443")
for bad in ["1.1.1.1", "127.0.0.1", "192.168.00.1", "172.32.1.1", "10.0.0.300", "localhost"] {
    precondition(Desktop(qr: source.replacingOccurrences(of: "192.168.42.10", with: bad)) == nil)
}
precondition(Desktop(qr: source + "/") == nil)
precondition(Desktop(qr: String(source.dropLast())) == nil)
precondition(Wire.code("ABCD 1234 5678 90ab") == "abcd1234567890ab")
precondition(Wire.code("abcd") == nil)
let packet = Wire.motion(100, acceleration: [0, 0, -1], gyro: [Double.pi, 0, Double.pi/2])!
precondition(packet.first == 3)
let values = try JSONDecoder().decode([Double?].self, from: packet.dropFirst())
precondition(values == [100, 0, 0, 9.80665, 90, 180, 0])
let missing = Wire.motion(101, acceleration: nil, gyro: [0, 0, 0])!
let decoded = try JSONDecoder().decode([Double?].self, from: missing.dropFirst())
precondition(decoded[1] == nil && decoded[4] == 0)
var audio = AudioBlocks()
var packets: [Data] = []
audio.append(Data(repeating: 3, count: 100)) { packets.append($0) }
precondition(packets.isEmpty)
audio.append(Data(repeating: 4, count: 3740)) { packets.append($0) }
precondition(packets.count == 2 && packets.allSatisfy { $0.count == 1921 && $0.first == 2 })
precondition(packets[0][100] == 3 && packets[0][101] == 4 && packets[1][1] == 4)
print("Swift pairing and wire checks passed")
