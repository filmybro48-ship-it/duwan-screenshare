# Technical limitations and open risks

Living document. IDs are stable so commits and tests can refer to them.

## Environment limits (this session)

- **L-ENV-1** The workspace is Linux with no Xcode, Swift, .NET or MSBuild, and no package installs. Swift and C# code can be *written* here but **cannot be compiled or run**. Anything written that way is "unbuilt" until verified on a Mac runner / the user's PC.
- **L-ENV-2** No IPA exists. Producing one needs macOS + Xcode and an Apple Developer signing identity; nothing here has been built, signed or verified. Never describe an IPA as ready before that.
- **L-ENV-3** No iPhone or Windows hardware is reachable from here, so no performance, USB, virtual-camera or Cinematic results exist.

## Platform limits

- **L-IOS-1** iOS has no supported raw-USB API to a PC; External Accessory needs MFi; usbmuxd tunnelling is unsupported per Apple DTS. USB is a Phase 10 investigation, not a promise.
- **L-IOS-2** Camera capture needs the app in the foreground; plan for screen-on, keep-awake use. (Per developer statements, to be tested.)
- **L-IOS-3** Aperture is simulated depth-of-field only. UI must never say the lens aperture changes.
- **L-IOS-4** Cinematic: limited formats (30 fps in WWDC25), focus mode locked while enabled, heavy reconfiguration. Concurrency with depth output and streaming is unverified.
- **L-IOS-5** Formats seen by apps may differ from the Camera app's marketing specs (forum report on missing 4K60 formats). Enumerate at runtime.
- **L-WIN-1** Virtual camera registration/IPC details are not on the API page. Unproven until tested in OBS, Zoom, Teams, Discord and a browser.
- **L-WIN-2** Windows appends "Windows Virtual Camera" to the camera name; we cannot fully control the display name.
- **L-WIN-3** Installer signing and SmartScreen reputation need user-provided certificates.
- **L-GPU-1** RTX 5070 NVENC engine count and AI-feature throughput unmeasured. No AI feature is assumed to run at 4K60.

## Protocol limits

- **L-NET-1** Pairing uses a PIN mixed into an ephemeral-DH-derived key (reference implementation). It is not a PAKE. An active attacker gets one guess per session and the server locks after 5; a PAKE (e.g. SPAKE2) should replace it before release.
- **L-NET-2** The Python reference is a test oracle. Swift/C# implementations do not exist and must pass the same vectors before interop is claimed.
- **L-NET-3** No transport benchmarks exist; WebRTC/RTP/custom UDP are unmeasured.
- **L-NET-4** Third-party evidence of DouWan USB instability (one App Store review) suggests USB soak testing is mandatory.

## Cannot be done reliably / honestly

- Guaranteed 4K60 over Wi-Fi for every network.
- Background streaming on iOS.
- "Works with Zoom/Teams/Discord" before external-app tests pass.
- Any latency or fps figure before measurement.
