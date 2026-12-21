# DUWAN research (Phase 0)

Date: 2026-12-21. Method: public web pages only (no binaries decompiled, no traffic captured, no proprietary internals studied).

**Naming note.** The public product matching "Duwan" is **DouWan Camera** (都玩相机) by XinDawn Company Limited. This project uses it only as a *feature reference*. All code, protocol, UI and branding here are original.

## Sources

| ID | Source | Used for |
|----|--------|----------|
| S1 | https://www.douwan.video/en/ | Product page: claims, platforms, pricing |
| S2 | https://www.douwan.video/camera_help.html | Help page: connection methods, virtual camera, troubleshooting |
| S3 | https://apps.apple.com/in/app/douwan-camera/id6757630679 | App Store listing: iOS requirement, size, review |
| S4 | https://mwm.ai/apps/douwan-camera/6757630679 | Third-party store analytics (first release date) |

Two other apps surfaced in search (iVCam, Iriun, OBS.Camera). They are **not** references for this project and were not analysed beyond noting that Apple-side USB webcam apps in this category exist.

## Verified (stated on the sources above)

- Turns an iPhone/iPad (and Android) into a PC webcam. Claims 4K/60 fps with H.265 and "ultra-low latency" (S1, S3). *Claims only; no measurements are published.*
- Connection: USB (Lightning or USB-C) or automatic wireless on the same LAN (S1, S2).
- Wi-Fi: same LAN, cellular off on the phone, client auto-discovers phones, manual IP entry as fallback, 5 GHz recommended, iOS "Local Network" permission required (S2).
- Wi-Fi failure causes listed: AP/client isolation, VPN/proxy on PC, different subnets, restrictive networks (S2).
- USB on iPhone: requires iTunes/Apple drivers on the PC, phone unlocked and trusted, app open on the phone (S2). A "near-zero latency" claim is made without numbers.
- Virtual camera named `DouWan Media Camera`, installed by the installer, usable by several apps at once; driver claimed WHQL-certified (S2). Apps must be restarted to see it.
- Front/rear camera switching (S1).
- Client options: resolution setting, GPU hardware-acceleration toggle (S2).
- Windows client only for Camera (v1.0.0.2 listed); no macOS build listed (S1).
- iOS app: requires iOS 12+, 7.7 MB, free (S3). First released 16 Apr 2026 per S4 (third party).
- Pricing: free tier with watermark; VIP $9.99/12 months removes watermark (S1). The main DouWan plan table lists a 2-minute limit on the free virtual webcam; it is **unclear** whether that applies to Camera (S1).
- Privacy claim: direct local connection, video not routed through a cloud (S1).
- Public review (S3): USB connection drops randomly on long sessions. One review only; weak evidence, but it matches the known fragility of USB approaches (see TECHNICAL_LIMITATIONS.md).

## Not stated anywhere reviewed (do not assume)

Frame rates other than "60", codecs other than H.265, bitrates, audio/microphone support, lens selection, manual exposure/focus/white balance, remote camera control from the PC, Cinematic mode, recording on the PC, Android/iOS minimum versions for the PC client, measured latency, how the USB transport works internally.

**Consequence:** most of the user's feature list (manual controls, Cinematic, monitoring tools, DUWANLINK remote control, AI features) goes *beyond* anything DouWan publicly documents. Those are this project's own requirements, not DouWan parity.

## Inference (clearly labelled, not verified)

S2 says iPhone USB mode needs iTunes/Apple drivers. That is *consistent with* using Apple's USB multiplexing service, but DouWan does not say so. We do not rely on it (Apple DTS calls usbmuxd-style approaches unsupported; see API_RESEARCH.md).

## Per-feature records

See `DUWAN_FEATURE_MATRIX.md` (all nine requested fields per feature).
