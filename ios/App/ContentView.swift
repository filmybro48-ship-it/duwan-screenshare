import SwiftUI

struct ContentView: View {
    @EnvironmentObject var camera: CameraModel

    var body: some View {
        VStack(spacing: 12) {
            PreviewView(session: camera.session)
                .background(Color.black)
                .clipShape(RoundedRectangle(cornerRadius: 12))
                .frame(maxHeight: 360)

            Text(camera.status).font(.footnote).foregroundStyle(.secondary)
            Text("Active: \(camera.activeDescription)").font(.footnote.monospaced())

            if !camera.cameras.isEmpty {
                ScrollView(.horizontal, showsIndicators: false) {
                    HStack {
                        ForEach(camera.cameras) { cam in
                            Button(cam.name) { camera.select(cam.id) }
                                .buttonStyle(.bordered)
                                .tint(cam.id == camera.selectedID ? .accentColor : .gray)
                        }
                    }
                }
            }

            if let current = camera.cameras.first(where: { $0.id == camera.selectedID }) {
                List {
                    Section("Formats reported by \(current.name) (\(current.formats.count))") {
                        ForEach(current.formats) { f in
                            HStack {
                                Text(f.label)
                                Spacer()
                                Text(f.pixelFormat).font(.caption.monospaced()).foregroundStyle(.secondary)
                                if f.hdr { Text("HDR").font(.caption2).foregroundStyle(.orange) }
                            }
                        }
                    }
                }
                .listStyle(.plain)
            } else {
                Spacer()
            }
        }
        .padding()
        .task { await camera.start() }
    }
}
