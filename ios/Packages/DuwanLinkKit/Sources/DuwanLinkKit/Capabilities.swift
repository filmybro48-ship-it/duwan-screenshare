import Foundation

/// Capability model + validation, semantics identical to reference capabilities.py.
public struct FormatCapability: Codable, Equatable {
    public var width: Int
    public var height: Int
    public var fpsMin: Double
    public var fpsMax: Double
    public var codecs: [String]
    public var hdr: Bool
    public var cinematic: Bool

    public init(width: Int, height: Int, fpsMin: Double, fpsMax: Double,
                codecs: [String], hdr: Bool = false, cinematic: Bool = false) {
        self.width = width; self.height = height; self.fpsMin = fpsMin; self.fpsMax = fpsMax
        self.codecs = codecs; self.hdr = hdr; self.cinematic = cinematic
    }

    enum CodingKeys: String, CodingKey {
        case width, height, codecs, hdr, cinematic
        case fpsMin = "fps_min", fpsMax = "fps_max"
    }
}

public struct ControlRange: Codable, Equatable {
    public var min: Double
    public var max: Double
    public init(min: Double, max: Double) { self.min = min; self.max = max }
}

public struct CameraCapability: Codable, Equatable {
    public var id: String
    public var formats: [FormatCapability]
    public var controls: [String: ControlRange]
    public init(id: String, formats: [FormatCapability], controls: [String: ControlRange] = [:]) {
        self.id = id; self.formats = formats; self.controls = controls
    }
}

public struct ConfigureRequest: Equatable {
    public var cameraID: String
    public var width: Int
    public var height: Int
    public var fps: Double
    public var codec: String
    public var cinematic = false
    public var hdr = false
    public init(cameraID: String, width: Int, height: Int, fps: Double, codec: String,
                cinematic: Bool = false, hdr: Bool = false) {
        self.cameraID = cameraID; self.width = width; self.height = height; self.fps = fps
        self.codec = codec; self.cinematic = cinematic; self.hdr = hdr
    }
}

public enum CapabilityValidator {
    static func camera(_ caps: [CameraCapability], _ id: String) throws -> CameraCapability {
        guard let cam = caps.first(where: { $0.id == id }) else {
            throw LinkError.invalidArgument("unknown camera \(id)")
        }
        return cam
    }

    /// A single format must satisfy resolution, fps, codec AND every requested feature.
    public static func validate(_ caps: [CameraCapability], _ req: ConfigureRequest) throws -> FormatCapability {
        let cam = try camera(caps, req.cameraID)
        var baseMatch = false
        for f in cam.formats where f.width == req.width && f.height == req.height
            && f.fpsMin <= req.fps && req.fps <= f.fpsMax && f.codecs.contains(req.codec) {
            baseMatch = true
            if (!req.cinematic || f.cinematic) && (!req.hdr || f.hdr) { return f }
        }
        if baseMatch {
            throw LinkError.unsupportedFormat("resolution/fps/codec exist, but not together with the requested Cinematic/HDR option")
        }
        throw LinkError.unsupportedFormat("\(req.width)x\(req.height)@\(req.fps) \(req.codec) is not offered by \(req.cameraID)")
    }

    public static func validateControl(_ caps: [CameraCapability], camera id: String,
                                       control: String, value: Double) throws -> Double {
        let cam = try camera(caps, id)
        guard let r = cam.controls[control] else { throw LinkError.unsupportedControl(control) }
        guard r.min <= value && value <= r.max else {
            throw LinkError.outOfRange("\(control)=\(value) outside [\(r.min), \(r.max)]")
        }
        return value
    }
}
