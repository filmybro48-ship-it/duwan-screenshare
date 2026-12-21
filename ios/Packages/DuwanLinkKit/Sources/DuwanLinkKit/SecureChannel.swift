import CryptoKit
import Foundation

/// ChaCha20-Poly1305 session channel. Nonce = direction(u32) || seq(u64); header is AAD.
public final class SecureChannel {
    public static let directionClientToServer: UInt32 = 0
    public static let directionServerToClient: UInt32 = 1
    static let maxSeq: UInt32 = 0x7FFF_FFFF

    private let sendKey: SymmetricKey
    private let recvKey: SymmetricKey
    private let sendDir: UInt32
    private var nextSeq: UInt32 = 0
    private var window = ReplayWindow()

    public init(sendKey: [UInt8], recvKey: [UInt8], sendDirection: UInt32) {
        self.sendKey = SymmetricKey(data: sendKey)
        self.recvKey = SymmetricKey(data: recvKey)
        self.sendDir = sendDirection
    }

    private static func nonce(_ direction: UInt32, _ seq: UInt32) throws -> ChaChaPoly.Nonce {
        try ChaChaPoly.Nonce(data: Data(be(direction) + be(UInt64(seq))))
    }

    public func seal(channel: Channel, msgType: MsgType, payload: [UInt8],
                     timestampUs: UInt64, flags: UInt8 = 0) throws -> Frame {
        guard nextSeq < Self.maxSeq else { throw LinkError.sequenceExhausted }
        let seq = nextSeq
        nextSeq += 1
        let flags = flags | flagEncrypted
        let probe = Frame(channel: channel, msgType: msgType, flags: flags, seq: seq,
                          timestampUs: timestampUs, payload: [])
        let aad = probe.header(payloadLength: payload.count + 16)
        let box = try ChaChaPoly.seal(Data(payload), using: sendKey,
                                      nonce: Self.nonce(sendDir, seq), authenticating: Data(aad))
        return Frame(channel: channel, msgType: msgType, flags: flags, seq: seq,
                     timestampUs: timestampUs, payload: Array(box.ciphertext) + Array(box.tag))
    }

    public func open(_ frame: Frame) throws -> [UInt8] {
        guard frame.flags & flagEncrypted != 0 else { throw LinkError.authRequired }
        guard frame.payload.count >= 16 else { throw LinkError.decryptFailed }
        let ct = Data(frame.payload.dropLast(16))
        let tag = Data(frame.payload.suffix(16))
        let plain: Data
        do {
            let box = try ChaChaPoly.SealedBox(nonce: Self.nonce(1 - sendDir, frame.seq),
                                               ciphertext: ct, tag: tag)
            plain = try ChaChaPoly.open(box, using: recvKey, authenticating: Data(frame.header()))
        } catch {
            throw LinkError.decryptFailed
        }
        // Advance replay state only after authentication succeeded.
        guard window.checkAndUpdate(frame.seq) else { throw LinkError.replayDetected(frame.seq) }
        return Array(plain)
    }
}

struct ReplayWindow {
    private var maxSeq: Int64 = -1
    private var mask: UInt64 = 0

    mutating func checkAndUpdate(_ seq: UInt32) -> Bool {
        let s = Int64(seq)
        if s > maxSeq {
            let shift = s - maxSeq
            if maxSeq < 0 { mask = 1 } else { mask = (shift >= 64 ? 0 : mask << UInt64(shift)) | 1 }
            maxSeq = s
            return true
        }
        let offset = maxSeq - s
        if offset >= 64 { return false }
        let bit = UInt64(1) << UInt64(offset)
        if mask & bit != 0 { return false }
        mask |= bit
        return true
    }
}
