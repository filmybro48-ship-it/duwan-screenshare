# API research

"Verified" = read in official documentation or an Apple/Microsoft/NVIDIA page during Phase 0. "Not re-verified" = from general knowledge; must be checked in Xcode docs/Microsoft Learn before use.

| Technology | Status | Finding |
|-----------|--------|---------|
| `AVCaptureDeviceInput.isCinematicVideoCaptureSupported/Enabled` | Verified (Apple docs + WWDC25 #319) | iOS 26+. Enable only with a supporting format; focus mode locked; set before running; use Cinematic framework for playback/edit. Exact placement of the per-format "supported" flag (format vs input) differs between sources: **confirm in Xcode**. |
| `AVCaptureDepthDataOutput` | Verified exists (Apple docs) | Provides depth in the device's `activeDepthDataFormat`. Coexistence with Cinematic unverified (see IPHONE_CAPABILITY_REPORT). |
| AVFoundation capture classes, `AVCaptureDevice.Format`, `AVCaptureVideoDataOutput`, `AVCaptureMovieFileOutput`, `AVCapturePhotoOutput` | Not re-verified | Standard capture stack. Use format enumeration, never hard-coded sizes. |
| VideoToolbox, Core Media, Core Video, Metal | Not re-verified | Hardware H.264/HEVC encode via `VTCompressionSession`; check supported properties at runtime. |
| Network.framework | Not re-verified | `NWListener`/`NWConnection`, Bonjour, TCP/UDP/QUIC, TLS. Local Network privacy permission needed (confirmed by DouWan help page). |
| External Accessory | Verified (Apple DTS forum) | Needs MFi hardware; does not give raw USB; a PC cannot act as an MFi accessory. **Not usable** for this product. |
| usbmuxd-style USB tunnelling | Verified statement (Apple DTS) | Apple says the technique "is not supported" and recommends avoiding it; iOS provides no APIs for direct USB communication. **Not a foundation for this project.** |
| USB networking (supported-by-design options) | Partially verified | Apple DTS says an off-the-shelf USB Ethernet dongle works on iOS with standard networking APIs. iPhone Personal Hotspot over USB gives the PC an Ethernet-type adapter (needs Apple's driver on Windows; users report setup problems). A forum post asks about USB-C NCM accessory mode; unresolved. All are Phase 10 spikes needing hardware. |
| `MFCreateVirtualCamera`, `IMFVirtualCamera` | Verified (Microsoft Learn) | See WINDOWS_CAPABILITY_REPORT. Win build 22000+, software camera source only. |
| Media Foundation decode/encode, D3D11/12, WASAPI | Not re-verified | Plan: MF decode with D3D11 surfaces. |
| NVIDIA Video Codec SDK 13.x | Verified (NVIDIA pages) | NVENC H.264/HEVC/AV1; NVDEC incl. H.264/HEVC/VP9/AV1; Blackwell adds 4:2:2 and 10-bit H.264 encode. Licence acceptance required; redistribution not reviewed; RTX 5070 encoder count unverified. |
| FFmpeg | Not re-verified | LGPL vs GPL builds differ; enabling GPL or non-free codecs affects redistribution. Decide only with a licence review. |
| WebRTC / RTP | Not evaluated | Candidates to benchmark against the custom binary transport (DUWANLINK over TCP/UDP). No transport has been selected or measured; the user requires testing before choosing. |

## Transport decision status

**Undecided.** Current plan: control channel over TCP with the DUWANLINK secure channel; video as DUWANLINK packets (UDP or TCP, to be benchmarked); WebRTC and RTP evaluated as alternatives in Phase 5 with real measurements.
