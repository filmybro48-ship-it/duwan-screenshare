# Technical feasibility assessment (Phase 0)

Based on public DouWan pages, Apple/Microsoft/NVIDIA documentation read on 2026-12-21. Details and sources: `documentation/research/`.

1. **What DouWan functionality can be independently implemented.** Wi-Fi discovery/connect, front/rear switching, HEVC/H.264 streaming, a Windows client with GPU decode, and a Media Foundation virtual camera are all implementable with documented APIs. DouWan publishes no frame-rate, audio or control details, so parity beyond "4K/60 H.265 webcam" cannot be measured.
2. **What the iPhone supports.** Per Apple specs: three rear cameras, 18 MP front camera, 4K up to 120 fps (Fusion Main), HEVC/H.264, Cinematic up to 4K30. Real availability comes from `AVCaptureDevice.formats` at runtime (unverified on iOS 27.3).
3. **What the PC supports.** Windows 11 meets the virtual-camera minimum (build 22000). RTX 5070 is Blackwell (NVENC/NVDEC available). PC hardware not inspected; RTX 5070 encoder count unverified.
4. **What iOS prevents or restricts.** No raw USB API, External Accessory needs MFi, foreground-only capture, no physical aperture control, Cinematic format/focus limits.
5. **What requires a Mac.** Compiling, signing and archiving the IPA; Xcode previews; on-device debugging. A GitHub-hosted macOS runner is a candidate (this repo is on GitHub); availability and signing setup are not yet verified. Windows-only users still need an Apple Developer account for signing.
6. **What requires additional hardware.** An actual iPhone for every capture/Cinematic/thermal/USB test; optionally a USB-Ethernet adapter for the USB-network spike.
7. **USB methods feasible.** Supported-by-design candidates only: IP over USB (Personal Hotspot over USB, or USB-C/Ethernet-class networking) using standard sockets. usbmuxd and External Accessory are excluded. All unproven until tested on hardware.
8. **Streaming methods feasible.** Custom DUWANLINK packets over TCP/UDP (reference codec done), RTP, or WebRTC. To be benchmarked, not chosen.
9. **Third-party dependencies.** `cryptography` (reference only); likely FFmpeg (licence review), NVIDIA Video Codec SDK (licence acceptance), optional ONNX Runtime/TensorRT for AI. Register in `documentation/DEPENDENCIES.md` when added.
10. **What cannot be implemented reliably.** See `research/TECHNICAL_LIMITATIONS.md` (background capture, guaranteed 4K60 on arbitrary Wi-Fi, unverified compatibility claims).

## Honest scope statement

The full request (two native apps, signed IPA, virtual camera driver component, installer, AI features) is multi-month engineering that needs a Mac build path and real hardware loops. From this Linux environment the achievable and verifiable part is documentation, the protocol specification, and a tested reference implementation. Swift and C# code written here would be uncompiled; each stage is gated on the user's build environments.
