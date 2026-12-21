# Project status

Last updated: 2026-12-21 (branch `feature/phase0-research-and-duwanlink`).

| Phase | State | Evidence |
|-------|-------|----------|
| 0 Research and feasibility | Done (public-source level) | `documentation/research/*`, `documentation/FEASIBILITY_ASSESSMENT.md` |
| 1 Architecture and capability reports | Partly | Reports written; architecture doc not yet |
| 2 iPhone camera engine | Scaffold written, **never compiled** | `ios/` (XcodeGen project, SwiftUI app: permissions, preview, device/format list, camera switch; `DuwanLinkKit` Swift package). Verification = `ios-build` workflow on a macOS runner; it was still queued with no runner when last checked |
| 3 Windows desktop foundation | **Not started** | needs Visual Studio |
| 4 DUWANLINK | Spec + Python reference done | 23 passing tests (`shared/DUWANLINK/reference`) |
| 5-12 | Not started | |

## What is verified vs not

- Verified: the Python reference implementation (framing, AEAD session, pairing, replay, fragmentation, capability validation) via pytest in the authoring Linux environment.
- Not built, not signed, not tested on hardware: everything else. **No IPA, no EXE, no installer exists.**

## Build environments

| Task | Where |
|------|-------|
| Protocol reference + tests | Anywhere with Python 3 + `cryptography` + `pytest` |
| iOS app, IPA, signing | macOS + Xcode (or a macOS CI runner) + Apple Developer account; real iPhone for capture tests |
| Windows app, virtual camera, installer | Windows 11 + Visual Studio + Windows SDK |

iOS: `cd ios && xcodegen generate` on a Mac, open `DuwanCamera.xcodeproj`. Set your own bundle id and `DEVELOPMENT_TEAM` in `ios/project.yml` before running on a device. The app only enumerates real device formats; it cannot stream or record yet.

Run protocol tests: `cd shared/DUWANLINK/reference && python3 -m pytest -q`
