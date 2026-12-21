"""Binary video packetisation: fragment encoded frames, reassemble with loss accounting.

VideoPacket header (20 bytes, big-endian):
    codec      B   1 = H.264, 2 = HEVC
    pflags     B   PF_KEYFRAME | PF_CONFIG | PF_END
    reserved   H   0
    frame_id   I
    pts_us     Q
    frag_idx   H
    frag_count H
Encoded video is carried as-is (Annex-B access units); never JSON/base64.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

from .errors import ErrorCode, LinkError

_VP = struct.Struct(">BBHIQHH")
VP_SIZE = _VP.size  # 20

CODEC_H264 = 1
CODEC_HEVC = 2
PF_KEYFRAME = 0x01
PF_CONFIG = 0x02   # contains parameter sets (SPS/PPS/VPS)
DEFAULT_FRAGMENT = 1100  # payload bytes per packet, keeps UDP datagrams under typical MTU after overhead


def fragment(codec: int, frame_id: int, pts_us: int, data: bytes, keyframe: bool,
             has_config: bool = False, max_payload: int = DEFAULT_FRAGMENT) -> list[bytes]:
    if codec not in (CODEC_H264, CODEC_HEVC):
        raise LinkError(ErrorCode.INVALID_ARGUMENT, f"unknown codec {codec}")
    if not data:
        raise LinkError(ErrorCode.INVALID_ARGUMENT, "empty frame")
    count = (len(data) + max_payload - 1) // max_payload
    if count > 0xFFFF:
        raise LinkError(ErrorCode.INVALID_ARGUMENT, "frame needs too many fragments")
    flags = (PF_KEYFRAME if keyframe else 0) | (PF_CONFIG if has_config else 0)
    return [
        _VP.pack(codec, flags, 0, frame_id, pts_us, i, count) + data[i * max_payload:(i + 1) * max_payload]
        for i in range(count)
    ]


@dataclass
class CompletedFrame:
    codec: int
    frame_id: int
    pts_us: int
    keyframe: bool
    has_config: bool
    data: bytes


@dataclass
class Reassembler:
    max_inflight: int = 4
    dropped_frames: int = 0
    need_keyframe: bool = False
    _frames: dict[int, dict] = field(default_factory=dict)
    _last_emitted: int = -1

    def add(self, packet: bytes) -> CompletedFrame | None:
        if len(packet) <= VP_SIZE:
            raise LinkError(ErrorCode.MALFORMED_FRAME, "video packet too short")
        codec, pflags, _, fid, pts, idx, count = _VP.unpack_from(packet)
        if count == 0 or idx >= count:
            raise LinkError(ErrorCode.MALFORMED_FRAME, "bad fragment index")
        if fid <= self._last_emitted:
            return None  # late duplicate of an already emitted/abandoned frame
        slot = self._frames.setdefault(
            fid, {"codec": codec, "pts": pts, "flags": pflags, "count": count, "parts": {}})
        if slot["count"] != count:
            raise LinkError(ErrorCode.MALFORMED_FRAME, "inconsistent fragment count")
        slot["parts"][idx] = packet[VP_SIZE:]
        slot["flags"] |= pflags
        if len(slot["parts"]) == count:
            return self._emit(fid)
        self._evict_if_needed()
        return None

    def _emit(self, fid: int) -> CompletedFrame:
        slot = self._frames.pop(fid)
        # anything older than this frame that is still incomplete is lost
        for old in [k for k in self._frames if k < fid]:
            del self._frames[old]
            self._lost()
        self._last_emitted = fid
        keyframe = bool(slot["flags"] & PF_KEYFRAME)
        if keyframe:
            self.need_keyframe = False
        data = b"".join(slot["parts"][i] for i in range(slot["count"]))
        return CompletedFrame(slot["codec"], fid, slot["pts"], keyframe,
                              bool(slot["flags"] & PF_CONFIG), data)

    def _evict_if_needed(self) -> None:
        while len(self._frames) > self.max_inflight:
            oldest = min(self._frames)
            del self._frames[oldest]
            self._last_emitted = max(self._last_emitted, oldest)
            self._lost()

    def _lost(self) -> None:
        self.dropped_frames += 1
        self.need_keyframe = True  # receiver should ask the sender for a keyframe
