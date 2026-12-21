import AVFoundation
import CoreMedia
import DuwanLinkKit
import SwiftUI

/// One real capture format as reported by AVCaptureDevice.formats (nothing is hard-coded).
struct FormatInfo: Identifiable, Equatable {
    let id: Int
    let width: Int
    let height: Int
    let fpsMin: Double
    let fpsMax: Double
    let pixelFormat: String
    let hdr: Bool

    var label: String {
        let fps = fpsMin == fpsMax ? "\(Int(fpsMax))" : "\(Int(fpsMin))-\(Int(fpsMax))"
        return "\(width)x\(height) @ \(fps) fps"
    }
}

struct CameraInfo: Identifiable, Equatable {
    let id: String            // AVCaptureDevice.uniqueID
    let name: String
    let position: String
    let formats: [FormatInfo]
}

@MainActor
final class CameraModel: ObservableObject {
    @Published private(set) var authorization: AVAuthorizationStatus =
        AVCaptureDevice.authorizationStatus(for: .video)
    @Published private(set) var cameras: [CameraInfo] = []
    @Published private(set) var selectedID: String?
    @Published private(set) var status = "Not started"
    @Published private(set) var activeDescription = "-"

    let session = AVCaptureSession()
    private let sessionQueue = DispatchQueue(label: "dev.duwanscreenshare.session")
    private var devicesByID: [String: AVCaptureDevice] = [:]

    func start() async {
        if authorization == .notDetermined {
            _ = await AVCaptureDevice.requestAccess(for: .video)
            authorization = AVCaptureDevice.authorizationStatus(for: .video)
        }
        guard authorization == .authorized else {
            status = "Camera access is \(authorization == .denied ? "denied" : "restricted"). Enable it in Settings."
            return
        }
        discover()
        guard let first = cameras.first(where: { $0.position == "back" }) ?? cameras.first else {
            status = "No camera found (the Simulator has none; run on an iPhone)."
            return
        }
        select(first.id)
    }

    private func discover() {
        let types: [AVCaptureDevice.DeviceType] = [
            .builtInWideAngleCamera, .builtInUltraWideCamera, .builtInTelephotoCamera, .builtInTrueDepthCamera,
        ]
        let found = AVCaptureDevice.DiscoverySession(deviceTypes: types, mediaType: .video, position: .unspecified).devices
        devicesByID = Dictionary(uniqueKeysWithValues: found.map { ($0.uniqueID, $0) })
        cameras = found.map { dev in
            let formats = dev.formats.enumerated().map { index, f -> FormatInfo in
                let dims = f.formatDescription.dimensions
                let lo = f.videoSupportedFrameRateRanges.map(\.minFrameRate).min() ?? 0
                let hi = f.videoSupportedFrameRateRanges.map(\.maxFrameRate).max() ?? 0
                let fourCC = fourCCString(CMFormatDescriptionGetMediaSubType(f.formatDescription))
                return FormatInfo(id: index, width: Int(dims.width), height: Int(dims.height),
                                  fpsMin: lo, fpsMax: hi, pixelFormat: fourCC, hdr: f.isVideoHDRSupported)
            }
            return CameraInfo(id: dev.uniqueID, name: dev.localizedName,
                              position: Self.positionName(dev.position), formats: formats)
        }
    }

    /// Switches the live session to the chosen camera. Only reports success after the input is attached.
    func select(_ id: String) {
        guard let device = devicesByID[id] else { status = "Unknown camera"; return }
        sessionQueue.async { [weak self, session] in
            guard let self else { return }
            do {
                let input = try AVCaptureDeviceInput(device: device)
                session.beginConfiguration()
                session.inputs.forEach { session.removeInput($0) }
                guard session.canAddInput(input) else {
                    session.commitConfiguration()
                    Task { @MainActor in self.status = "Cannot use \(device.localizedName) right now." }
                    return
                }
                session.addInput(input)
                session.commitConfiguration()
                if !session.isRunning { session.startRunning() }
                let f = device.activeFormat
                let d = f.formatDescription.dimensions
                let fps = device.activeVideoMinFrameDuration.seconds > 0
                    ? 1.0 / device.activeVideoMinFrameDuration.seconds : 0
                Task { @MainActor in
                    self.selectedID = id
                    self.status = "Running"
                    self.activeDescription = "\(d.width)x\(d.height) @ \(Int(fps.rounded())) fps (device-reported active format)"
                }
            } catch {
                Task { @MainActor in self.status = "Failed to open camera: \(error.localizedDescription)" }
            }
        }
    }

    private static func positionName(_ p: AVCaptureDevice.Position) -> String {
        switch p {
        case .back: return "back"
        case .front: return "front"
        default: return "unspecified"
        }
    }
}

func fourCCString(_ code: FourCharCode) -> String {
    let bytes = [24, 16, 8, 0].map { UInt8((code >> UInt32($0)) & 0xFF) }
    return String(bytes: bytes, encoding: .ascii) ?? "????"
}
