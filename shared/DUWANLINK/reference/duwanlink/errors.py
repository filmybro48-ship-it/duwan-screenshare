"""Structured error model for DUWANLINK (original design)."""
from __future__ import annotations

from enum import IntEnum


class ErrorCode(IntEnum):
    MALFORMED_FRAME = 1
    UNSUPPORTED_VERSION = 2
    AUTH_REQUIRED = 3
    AUTH_FAILED = 4
    PAIRING_FAILED = 5
    PAIRING_LOCKED = 6
    REPLAY_DETECTED = 7
    DECRYPT_FAILED = 8
    UNKNOWN_COMMAND = 9
    INVALID_ARGUMENT = 10
    UNSUPPORTED_FORMAT = 11
    UNSUPPORTED_CONTROL = 12
    OUT_OF_RANGE = 13
    DEVICE_BUSY = 14
    INTERNAL = 15


class LinkError(Exception):
    """Raised locally and serialisable into an ERROR frame payload."""

    def __init__(self, code: ErrorCode, message: str, details: dict | None = None):
        super().__init__(f"{code.name}: {message}")
        self.code = code
        self.message = message
        self.details = details or {}

    def to_payload(self, ref_seq: int | None = None) -> dict:
        return {
            "code": int(self.code),
            "name": self.code.name,
            "message": self.message,
            "details": self.details,
            "ref_seq": ref_seq,
        }
