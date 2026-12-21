import SwiftUI

@main
struct DuwanCameraApp: App {
    @StateObject private var camera = CameraModel()

    var body: some Scene {
        WindowGroup {
            ContentView()
                .environmentObject(camera)
        }
    }
}
