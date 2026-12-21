# iPhone capability report

Target: iPhone 17 Pro Max, iOS 27.3 (as stated by the user). Hardware facts below come from Apple's iPhone 17 Pro tech-spec pages (apple.com/*/iphone-17-pro/specs). Anything about iOS 27.3 behaviour is **unverified**: no iOS 27 documentation was reviewed, only iOS 26-era docs and WWDC25/WWDC26 material.

## Hardware (Apple specs)

- Rear: 48 MP Fusion Main, 48 MP Fusion Ultra Wide, 48 MP Fusion Telephoto (4x/100 mm; also 2x and 8x optical-quality crops). Digital zoom up to 40x.
- Front: 18 MP Center Stage camera, f/1.9, autofocus.
- Video: 4K Dolby Vision at 24/25/30/60 fps, plus 100 and 120 fps on Fusion Main. Slo-mo 1080p up to 240 fps. Video codecs recorded: HEVC, H.264, ProRes, ProRes RAW. ProRes 4K120 needs external recording.
- Cinematic mode: Apple's spec lists up to 4K Dolby Vision at 30 fps.
- USB-C. A19 Pro chip.

**These are Apple marketing specs for the Camera app.** Third-party apps only get what `AVCaptureDevice.formats` exposes. A developer forum thread reports Pro models missing 4K60 in `formats` for some device/type selections, so enumeration must be done at runtime and never hard-coded.

## Capture API facts (official docs / WWDC25)

- Cinematic capture: `AVCaptureDeviceInput.isCinematicVideoCaptureEnabled` (iOS 26+). Requires a supported format; default false; while enabled, changing the device focus mode raises `NSInvalidArgumentException`; enabling forces continuous autofocus; it needs a lengthy pipeline reconfiguration, so set it before the session starts running. Files are playable/editable with the Cinematic framework.
- WWDC25 states Dual Wide (rear) and TrueDepth (front) both support 1080p and 4K at 30 fps for Cinematic. Whether the triple-camera 17 Pro Max exposes other device types or fps for Cinematic is **unknown until run on the device**.
- Depth interaction: a forum report says `isCinematicVideoCaptureEnabled` reported "not supported" for the Dual/Dual Wide device configured for depth output. The mutual exclusivity of `AVCaptureDepthDataOutput` and Cinematic is therefore **unverified**. Plan: build a capability probe (isolated PoC) that tries both orders on the real phone and records results before the session manager is finalised. Do not remove depth output on assumption.

## What the phone app can do (design intent, none built yet)

Enumerate cameras/formats, validate before reconfigure, expose only supported combos, HEVC/H.264 via VideoToolbox, manual controls within reported ranges, stabilization reporting the *active* mode. Monitoring tools run on processed preview frames (Metal), not on raw sensor data.

## Hard iOS constraints

- Camera capture stops when the app is not in the foreground in normal iPhone use (a webcam-app developer states Apple doesn't allow background camera apps; consistent with AVFoundation interruption behaviour, to be tested). Keep the screen awake and the app foregrounded.
- No official API for raw USB to a PC. See API_RESEARCH.md.
- Physical aperture cannot be changed; only simulated depth-of-field.

## Needs real-device measurement

Format list per lens, thermal behaviour at 4K60 streaming + recording, encoder bitrate limits, interruption recovery, Cinematic + streaming concurrency.
