import Foundation

/// DUWANLINK v1 framing. Must stay byte-compatible with shared/DUWANLINK/reference (Python).
public enum LinkError: Error, Equatable {
    case malformedFrame(String)
    case unsupportedVersion(UInt8)
    case authRequired
    case decryptFailed
    case replayDetected(UInt32)
    case sequenceExhausted
    case unsupportedFormat(String)
    case unsupportedControl(String)
    case outOfRange(String)
    case invalidArgument(String)
}

public enum Channel: UInt8 { case control = 0, video = 1, audio = 2, telemetry = 3 }

public enum MsgType: UInt8 {
    case hello = 1, pair, authenticate, capabilities, configureCamera, startStream, stopStream
    case startRecording, stopRecording, cameraControl, lensControl, zoomControl, focusControl
    case exposureControl, whiteBalanceControl, cinematicControl, audioControl, telemetry
    case heartbeat, error, ack
    case videoPacket = 32, audioPacket = 33
}

public let frameMagic: [UInt8] = Array("DWLK".utf8)
public let protocolVersion: UInt8 = 1
public let headerSize = 24
public let maxPayload = 4 * 1024 * 1024
public let flagEncrypted: UInt8 = 0x01
public let flagAckRequired: UInt8 = 0x02

public struct Frame: Equatable {
    public var channel: Channel
    public var msgType: MsgType
    public var flags: UInt8
    public var seq: UInt32
    public var timestampUs: UInt64
    public var payload: [UInt8]

    public init(channel: Channel, msgType: MsgType, flags: UInt8, seq: UInt32,
                timestampUs: UInt64, payload: [UInt8]) {
        self.channel = channel; self.msgType = msgType; self.flags = flags
        self.seq = seq; self.timestampUs = timestampUs; self.payload = payload
    }

    /// Header for an explicit payload length (used as AEAD associated data).
    public func header(payloadLength: Int? = nil) -> [UInt8] {
        var h = frameMagic
        h.append(protocolVersion)
        h.append(channel.rawValue)
        h.append(msgType.rawValue)
        h.append(flags)
        h += be(seq)
        h += be(timestampUs)
        h += be(UInt32(payloadLength ?? payload.count))
        return h
    }

    public func encode() -> [UInt8] { header() + payload }

    public static func decode(_ bytes: [UInt8]) throws -> Frame {
        guard bytes.count >= headerSize else { throw LinkError.malformedFrame("short header") }
        guard Array(bytes[0..<4]) == frameMagic else { throw LinkError.malformedFrame("bad magic") }
        guard bytes[4] == protocolVersion else { throw LinkError.unsupportedVersion(bytes[4]) }
        guard let channel = Channel(rawValue: bytes[5]) else { throw LinkError.malformedFrame("bad channel") }
        guard let type = MsgType(rawValue: bytes[6]) else { throw LinkError.malformedFrame("bad type") }
        let seq = UInt32(readBE(bytes, 8, 4))
        let ts = readBE(bytes, 12, 8)
        let length = Int(readBE(bytes, 20, 4))
        guard length <= maxPayload else { throw LinkError.malformedFrame("payload too large") }
        guard bytes.count == headerSize + length else { throw LinkError.malformedFrame("length mismatch") }
        return Frame(channel: channel, msgType: type, flags: bytes[7], seq: seq,
                     timestampUs: ts, payload: Array(bytes[headerSize...]))
    }
}

func be(_ v: UInt32) -> [UInt8] { (0..<4).map { UInt8((v >> UInt32(8 * (3 - $0))) & 0xFF) } }
func be(_ v: UInt64) -> [UInt8] { (0..<8).map { UInt8((v >> UInt64(8 * (7 - $0))) & 0xFF) } }
func readBE(_ b: [UInt8], _ offset: Int, _ count: Int) -> UInt64 {
    var v: UInt64 = 0
    for i in 0..<count { v = (v << 8) | UInt64(b[offset + i]) }
    return v
}
