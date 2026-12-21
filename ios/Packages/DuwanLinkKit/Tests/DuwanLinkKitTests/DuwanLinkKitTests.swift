import XCTest
@testable import DuwanLinkKit

private func hex(_ s: String) -> [UInt8] {
    stride(from: 0, to: s.count, by: 2).map {
        let a = s.index(s.startIndex, offsetBy: $0)
        return UInt8(s[a..<s.index(a, offsetBy: 2)], radix: 16)!
    }
}

private struct Vectors: Decodable {
    struct Plain: Decodable { let wire_hex: String; let payload_hex: String; let seq: UInt32; let ts_us: UInt64 }
    struct Sealed: Decodable {
        let direction: UInt32; let seq: UInt32; let ts_us: UInt64; let msg_type: UInt8
        let flags: UInt8; let plaintext_hex: String; let wire_hex: String
    }
    let key_hex: String
    let plain_frame: Plain
    let sealed_frames: [Sealed]
}

private func loadVectors() throws -> Vectors {
    // .../ios/Packages/DuwanLinkKit/Tests/DuwanLinkKitTests/<this file> -> repo root is 6 levels up
    var url = URL(fileURLWithPath: #filePath)
    for _ in 0..<6 { url.deleteLastPathComponent() }
    url.appendPathComponent("shared/TestVectors/frame_vectors.json")
    return try JSONDecoder().decode(Vectors.self, from: Data(contentsOf: url))
}

final class FrameTests: XCTestCase {
    func testPlainFrameMatchesPythonVector() throws {
        let v = try loadVectors().plain_frame
        let wire = hex(v.wire_hex)
        let f = try Frame.decode(wire)
        XCTAssertEqual(f.seq, v.seq)
        XCTAssertEqual(f.timestampUs, v.ts_us)
        XCTAssertEqual(f.payload, hex(v.payload_hex))
        XCTAssertEqual(f.encode(), wire, "Swift encoding must be byte-identical to the Python reference")
        XCTAssertEqual(headerSize, 24)
    }

    func testMalformedFramesRejected() {
        XCTAssertThrowsError(try Frame.decode([1, 2, 3]))
        var bad = Frame(channel: .control, msgType: .heartbeat, flags: 0, seq: 1, timestampUs: 1, payload: [1]).encode()
        bad[0] = 0x58
        XCTAssertThrowsError(try Frame.decode(bad))
        var ver = Frame(channel: .control, msgType: .heartbeat, flags: 0, seq: 1, timestampUs: 1, payload: [1]).encode()
        ver[4] = 9
        XCTAssertThrowsError(try Frame.decode(ver)) { XCTAssertEqual($0 as? LinkError, .unsupportedVersion(9)) }
    }
}

final class SecureChannelTests: XCTestCase {
    func testOpensPythonSealedFramesAndReSealsIdentically() throws {
        let vec = try loadVectors()
        let key = hex(vec.key_hex)
        for s in vec.sealed_frames {
            // Receiver direction is opposite of the sender's.
            let rx = SecureChannel(sendKey: key, recvKey: key, sendDirection: 1 - s.direction)
            let frame = try Frame.decode(hex(s.wire_hex))
            XCTAssertEqual(try rx.open(frame), hex(s.plaintext_hex))
            // Re-seal with the same direction/seq: bring a sender to the vector's sequence number.
            let tx = SecureChannel(sendKey: key, recvKey: key, sendDirection: s.direction)
            var produced: Frame?
            for _ in 0...s.seq {
                produced = try tx.seal(channel: .control, msgType: MsgType(rawValue: s.msg_type)!,
                                       payload: hex(s.plaintext_hex), timestampUs: s.ts_us,
                                       flags: s.flags & ~flagEncrypted)
            }
            XCTAssertEqual(produced?.encode(), hex(s.wire_hex), "Swift AEAD output must match Python")
        }
    }

    func testTamperingAndReplayRejected() throws {
        let key = [UInt8](repeating: 7, count: 32)
        let tx = SecureChannel(sendKey: key, recvKey: key, sendDirection: 0)
        let rx = SecureChannel(sendKey: key, recvKey: key, sendDirection: 1)
        let f0 = try tx.seal(channel: .control, msgType: .heartbeat, payload: [1, 2, 3], timestampUs: 1)
        let f1 = try tx.seal(channel: .control, msgType: .heartbeat, payload: [4], timestampUs: 2)
        var tampered = f0; tampered.timestampUs += 1
        XCTAssertThrowsError(try rx.open(tampered)) { XCTAssertEqual($0 as? LinkError, .decryptFailed) }
        XCTAssertEqual(try rx.open(f1), [4])          // reorder allowed
        XCTAssertEqual(try rx.open(f0), [1, 2, 3])
        XCTAssertThrowsError(try rx.open(f1)) { XCTAssertEqual($0 as? LinkError, .replayDetected(1)) }
    }

    func testReflectedFrameRejected() throws {
        let key = [UInt8](repeating: 9, count: 32)
        let tx = SecureChannel(sendKey: key, recvKey: key, sendDirection: 0)
        let f = try tx.seal(channel: .control, msgType: .heartbeat, payload: [1], timestampUs: 1)
        XCTAssertThrowsError(try tx.open(f))
    }
}

final class CapabilityTests: XCTestCase {
    let caps = [CameraCapability(id: "back-main", formats: [
        FormatCapability(width: 3840, height: 2160, fpsMin: 24, fpsMax: 60, codecs: ["hevc", "h264"], hdr: true),
        FormatCapability(width: 3840, height: 2160, fpsMin: 24, fpsMax: 30, codecs: ["hevc"], cinematic: true),
    ], controls: ["iso": ControlRange(min: 50, max: 3200)])]

    func testRealFormatAcceptedUnsupportedRejected() throws {
        _ = try CapabilityValidator.validate(caps, .init(cameraID: "back-main", width: 3840, height: 2160, fps: 60, codec: "hevc"))
        XCTAssertThrowsError(try CapabilityValidator.validate(caps, .init(cameraID: "back-main", width: 3840, height: 2160, fps: 120, codec: "hevc")))
        XCTAssertThrowsError(try CapabilityValidator.validate(caps, .init(cameraID: "nope", width: 1, height: 1, fps: 1, codec: "hevc")))
    }

    func testCinematicRequiresACinematicFormat() throws {
        // Regression: first matching non-cinematic format must not mask a later cinematic one.
        _ = try CapabilityValidator.validate(caps, .init(cameraID: "back-main", width: 3840, height: 2160, fps: 30, codec: "hevc", cinematic: true))
        XCTAssertThrowsError(try CapabilityValidator.validate(caps, .init(cameraID: "back-main", width: 3840, height: 2160, fps: 60, codec: "hevc", cinematic: true)))
    }

    func testControlRanges() throws {
        XCTAssertEqual(try CapabilityValidator.validateControl(caps, camera: "back-main", control: "iso", value: 400), 400)
        XCTAssertThrowsError(try CapabilityValidator.validateControl(caps, camera: "back-main", control: "iso", value: 9999))
        XCTAssertThrowsError(try CapabilityValidator.validateControl(caps, camera: "back-main", control: "aperture", value: 1.4))
    }
}
