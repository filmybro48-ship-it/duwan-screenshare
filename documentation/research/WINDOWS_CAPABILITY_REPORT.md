# Windows capability report

Target PC (as stated by the user): Windows 11 Pro, Ryzen 9 9900X3D, GeForce RTX 5070, 32 GB DDR5-6000. **None of this was inspected**; this workspace is Linux. All figures about the PC are the user's statements.

## Virtual camera (the major requirement)

Verified from Microsoft's `MFCreateVirtualCamera` page:
- Minimum Windows build **22000** (Windows 11), header `mfvirtualcamera.h`, library `mfsensorgroup.lib`.
- Only `MFVirtualCameraType_SoftwareCameraSource` is supported.
- Lifetime `Session` (disappears when the object is released) or `System` (persists across reboots).
- Access `CurrentUser` or `AllUsers`; `AllUsers` needs administrator rights.
- You supply the CLSID of a custom **media source**; Windows appends "Windows Virtual Camera" to the friendly name, so the displayed name will not be exactly ours.
- Packaged/UWP apps need the `webcam` capability and must not call it on the UI thread.

**Not stated on that page** (must be confirmed from Microsoft's own sample before design is frozen): how the media-source COM class must be registered, which process hosts it, signing requirements, and how frames get from our desktop app into it (likely cross-process shared memory/textures). Until a spike is built and tested in OBS/Zoom/Teams/Discord/browsers, virtual camera support is **unproven**.

Note: DouWan advertises a WHQL-certified driver (S2). This project's route is the user-mode Media Foundation API, which does not require a kernel driver.

## GPU (NVIDIA)

- Video Codec SDK 13.x exposes NVENC (H.264, HEVC, AV1) and NVDEC (H.264, HEVC, VP9, AV1, ...). Blackwell adds 4:2:2 H.264/HEVC encode/decode and 10-bit H.264 encode.
- NVIDIA material I found highlights extra encoders on RTX 5080/5090; **how many NVENC engines an RTX 5070 has was not verified.** Check NVIDIA's support matrix before promising simultaneous streams.
- Downloading the SDK requires accepting NVIDIA's licence; redistribution terms are **not yet reviewed**.
- Recommendation: decode first through Media Foundation/D3D11 video decode (no SDK, vendor-neutral). Add direct NVDEC/NVENC only if measurements justify it.

## Build/deploy facts

- Visual Studio + Windows SDK required for the .NET/C++ solution (not verified here).
- Installer signing: an unsigned installer triggers SmartScreen; signing needs a certificate the user must obtain. No credentials are in this repo.
- Firewall: DouWan documents allowing the client on private/public networks; we will need an equivalent rule and clear messaging.

## To measure on the PC

Decode fps at 1080p60/4K60 (HEVC, H.264), CPU/GPU/VRAM use, display latency, virtual-camera frame delivery latency.
