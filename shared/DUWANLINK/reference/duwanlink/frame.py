"""DUWANLINK v1 frame format: fixed 24-byte big-endian header + payload.

Header layout (24 bytes):
    magic      4s   b"DWLK"
    version    B    protocol version (1)
    channel    B    Channel
    msg_type   B    MsgType
    flags      B    FLAG_*
    seq        I    per-direction sequence number (never wraps within a session)
    ts_us      Q    sender monotonic microseconds
    length     I    payload length in bytes (ciphertext+tag when encrypted)
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum

from .errors import ErrorCode, LinkError

MAGIC = b"DWLK"
VERSION = 1
_HEADER = struct.Struct(">4sBBBBIQI")
HEADER_SIZE = _HEADER.size  # 24
MAX_PAYLOAD = 4 * 1024 * 1024

FLAG_ENCRYPTED = 0x01
FLAG_ACK_REQUIRED = 0x02


class Channel(IntEnum):
    CONTROL = 0
    VIDEO = 1
    AUDIO = 2
    TELEMETRY = 3


class MsgType(IntEnum):
    HELLO = 1
    PAIR = 2
    AUTHENTICATE = 3
    CAPABILITIES = 4
    CONFIGURE_CAMERA = 5
    START_STREAM = 6
    STOP_STREAM = 7
    START_RECORDING = 8
    STOP_RECORDING = 9
    CAMERA_CONTROL = 10
    LENS_CONTROL = 11
    ZOOM_CONTROL = 12
    FOCUS_CONTROL = 13
    EXPOSURE_CONTROL = 14
    WHITE_BALANCE_CONTROL = 15
    CINEMATIC_CONTROL = 16
    AUDIO_CONTROL = 17
    TELEMETRY = 18
    HEARTBEAT = 19
    ERROR = 20
    ACK = 21  # reply to a command: carries the *actual* applied device state
    VIDEO_PACKET = 32
    AUDIO_PACKET = 33


@dataclass(frozen=True)
class Frame:
    channel: Channel
    msg_type: MsgType
    flags: int
    seq: int
    timestamp_us: int
    payload: bytes

    def header(self) -> bytes:
        return _HEADER.pack(
            MAGIC, VERSION, int(self.channel), int(self.msg_type),
            self.flags, self.seq, self.timestamp_us, len(self.payload),
        )

    def encode(self) -> bytes:
        return self.header() + self.payload


def decode_header(buf: bytes) -> tuple[Channel, MsgType, int, int, int, int]:
    if len(buf) < HEADER_SIZE:
        raise LinkError(ErrorCode.MALFORMED_FRAME, "short header")
    magic, ver, chan, mtype, flags, seq, ts, length = _HEADER.unpack_from(buf)
    if magic != MAGIC:
        raise LinkError(ErrorCode.MALFORMED_FRAME, "bad magic")
    if ver != VERSION:
        raise LinkError(ErrorCode.UNSUPPORTED_VERSION, f"frame version {ver}", {"supported": [VERSION]})
    if length > MAX_PAYLOAD:
        raise LinkError(ErrorCode.MALFORMED_FRAME, "payload too large")
    try:
        return Channel(chan), MsgType(mtype), flags, seq, ts, length
    except ValueError as exc:
        raise LinkError(ErrorCode.MALFORMED_FRAME, str(exc)) from exc


def decode(buf: bytes) -> Frame:
    chan, mtype, flags, seq, ts, length = decode_header(buf)
    if len(buf) != HEADER_SIZE + length:
        raise LinkError(ErrorCode.MALFORMED_FRAME, "length mismatch")
    return Frame(chan, mtype, flags, seq, ts, bytes(buf[HEADER_SIZE:]))


class FrameDecoder:
    """Incremental decoder for a byte stream (TCP)."""

    def __init__(self) -> None:
        self._buf = bytearray()

    def feed(self, data: bytes) -> list[Frame]:
        self._buf += data
        out: list[Frame] = []
        while len(self._buf) >= HEADER_SIZE:
            _, _, _, _, _, length = decode_header(bytes(self._buf[:HEADER_SIZE]))
            total = HEADER_SIZE + length
            if len(self._buf) < total:
                break
            out.append(decode(bytes(self._buf[:total])))
            del self._buf[:total]
        return out
