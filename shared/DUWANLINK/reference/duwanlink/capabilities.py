"""Capability model and validation.

The iPhone builds its capability document from real AVCaptureDevice.Format data;
every command is validated against it *before* the session is reconfigured.
A command that is not exactly supported is rejected with a structured error and
the device reports its actual state - the desktop must never show optimistic success.
"""
from __future__ import annotations

from .errors import ErrorCode, LinkError


def _camera(caps: dict, camera_id: str) -> dict:
    for cam in caps.get("cameras", []):
        if cam["id"] == camera_id:
            return cam
    raise LinkError(ErrorCode.INVALID_ARGUMENT, f"unknown camera {camera_id!r}",
                    {"available": [c["id"] for c in caps.get("cameras", [])]})


def validate_configure(caps: dict, req: dict) -> dict:
    """Return the normalised configuration or raise UNSUPPORTED_FORMAT."""
    cam = _camera(caps, req["camera_id"])
    w, h, fps, codec = req["width"], req["height"], req["fps"], req["codec"]
    want_cine, want_hdr = bool(req.get("cinematic")), bool(req.get("hdr"))
    base_match = []
    for fmt in cam["formats"]:
        if fmt["width"] == w and fmt["height"] == h and fmt["fps_min"] <= fps <= fmt["fps_max"] \
                and codec in fmt["codecs"]:
            base_match.append(fmt)
            # A single format must satisfy *all* requested features at once.
            if (not want_cine or fmt.get("cinematic", False)) and (not want_hdr or fmt.get("hdr", False)):
                return {"camera_id": cam["id"], "width": w, "height": h, "fps": fps, "codec": codec,
                        "cinematic": want_cine, "hdr": want_hdr}
    if base_match:
        raise LinkError(ErrorCode.UNSUPPORTED_FORMAT,
                        "resolution/fps/codec exist, but not together with the requested "
                        "Cinematic/HDR option",
                        {"requested": req})
    raise LinkError(ErrorCode.UNSUPPORTED_FORMAT,
                    f"{w}x{h}@{fps} {codec} is not offered by camera {cam['id']}",
                    {"requested": req})


def validate_control(caps: dict, camera_id: str, control: str, value: float) -> float:
    cam = _camera(caps, camera_id)
    spec = cam.get("controls", {}).get(control)
    if spec is None:
        raise LinkError(ErrorCode.UNSUPPORTED_CONTROL, f"{control} not supported by {camera_id}",
                        {"supported": sorted(cam.get("controls", {}))})
    lo, hi = spec["min"], spec["max"]
    if not lo <= value <= hi:
        raise LinkError(ErrorCode.OUT_OF_RANGE, f"{control}={value} outside [{lo}, {hi}]",
                        {"min": lo, "max": hi})
    return value
