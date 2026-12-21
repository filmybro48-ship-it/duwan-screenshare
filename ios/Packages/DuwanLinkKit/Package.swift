// swift-tools-version:5.9
import PackageDescription

let package = Package(
    name: "DuwanLinkKit",
    platforms: [.iOS(.v17), .macOS(.v13)],
    products: [.library(name: "DuwanLinkKit", targets: ["DuwanLinkKit"])],
    targets: [
        .target(name: "DuwanLinkKit"),
        .testTarget(name: "DuwanLinkKitTests", dependencies: ["DuwanLinkKit"]),
    ]
)
