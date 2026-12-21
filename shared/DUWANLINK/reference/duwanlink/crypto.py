"""Session security for DUWANLINK v1.

Primitives (all from the `cryptography` package / stdlib):
  X25519 ephemeral key agreement, HKDF-SHA256, ChaCha20-Poly1305 AEAD, HMAC-SHA256.

Pairing uses a 6-digit PIN mixed into a key derived from the *ephemeral DH secret*,
so a passive eavesdropper cannot brute-force the PIN offline, and an active MITM
gets one PIN guess per session (server locks after MAX_PIN_ATTEMPTS).
This is a deliberate simplification; a real PAKE (SPAKE2/OPAQUE) is the production
target and is listed as a limitation in documentation/research/TECHNICAL_LIMITATIONS.md.
"""
from __future__ import annotations

import hashlib
import hmac
import struct

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from .errors import ErrorCode, LinkError
from .frame import FLAG_ENCRYPTED, Channel, Frame, MsgType, decode_header, HEADER_SIZE

DIR_CLIENT_TO_SERVER = 0
DIR_SERVER_TO_CLIENT = 1
REPLAY_WINDOW = 64
MAX_SEQ = 0x7FFFFFFF  # rekey (new session) before this; seq must never wrap


def new_ephemeral() -> tuple[X25519PrivateKey, bytes]:
    priv = X25519PrivateKey.generate()
    pub = priv.public_key().public_bytes(
        serialization.Encoding.Raw, serialization.PublicFormat.Raw)
    return priv, pub


def dh(priv: X25519PrivateKey, peer_pub: bytes) -> bytes:
    return priv.exchange(X25519PublicKey.from_public_bytes(peer_pub))


def transcript_hash(client_hello: bytes, server_hello: bytes) -> bytes:
    h = hashlib.sha256()
    for part in (client_hello, server_hello):
        h.update(struct.pack(">I", len(part)))
        h.update(part)
    return h.digest()


def _hkdf(secret: bytes, salt: bytes, info: bytes, length: int = 32) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=length, salt=salt, info=info).derive(secret)


def derive_session_keys(shared: bytes, transcript: bytes) -> tuple[bytes, bytes]:
    """Return (client_to_server_key, server_to_client_key)."""
    okm = _hkdf(shared, transcript, b"DWLK v1 session keys", 64)
    return okm[:32], okm[32:]


def pair_key(shared: bytes, pin: str, transcript: bytes) -> bytes:
    return _hkdf(shared + pin.encode("utf-8"), transcript, b"DWLK v1 pairing")


def proof(key: bytes, role: bytes, transcript: bytes) -> bytes:
    return hmac.new(key, role + transcript, hashlib.sha256).digest()


def proof_ok(key: bytes, role: bytes, transcript: bytes, candidate: bytes) -> bool:
    return hmac.compare_digest(proof(key, role, transcript), candidate)


class _ReplayWindow:
    def __init__(self) -> None:
        self._max = -1
        self._mask = 0

    def check_and_update(self, seq: int) -> bool:
        if seq > self._max:
            shift = seq - self._max
            self._mask = ((self._mask << shift) | 1) & ((1 << REPLAY_WINDOW) - 1) if self._max >= 0 else 1
            self._max = seq
            return True
        offset = self._max - seq
        if offset >= REPLAY_WINDOW:
            return False
        bit = 1 << offset
        if self._mask & bit:
            return False
        self._mask |= bit
        return True


def _nonce(direction: int, seq: int) -> bytes:
    return struct.pack(">IQ", direction, seq)


class SecureChannel:
    """Seals/opens frames. Header bytes are authenticated as AAD."""

    def __init__(self, send_key: bytes, recv_key: bytes, send_dir: int):
        self._send = ChaCha20Poly1305(send_key)
        self._recv = ChaCha20Poly1305(recv_key)
        self._send_dir = send_dir
        self._recv_dir = 1 - send_dir
        self._seq = 0
        self._window = _ReplayWindow()

    def seal(self, channel: Channel, msg_type: MsgType, payload: bytes,
             timestamp_us: int, flags: int = 0) -> Frame:
        seq = self._seq
        if seq >= MAX_SEQ:
            raise LinkError(ErrorCode.INTERNAL, "sequence space exhausted; re-establish session")
        self._seq += 1
        flags |= FLAG_ENCRYPTED
        # header with final ciphertext length is the AAD
        ct_len = len(payload) + 16
        placeholder = Frame(channel, msg_type, flags, seq, timestamp_us, b"\x00" * ct_len)
        aad = placeholder.header()
        ct = self._send.encrypt(_nonce(self._send_dir, seq), payload, aad)
        return Frame(channel, msg_type, flags, seq, timestamp_us, ct)

    def open(self, frame: Frame) -> bytes:
        if not frame.flags & FLAG_ENCRYPTED:
            raise LinkError(ErrorCode.AUTH_REQUIRED, "plaintext frame on secured session")
        try:
            pt = self._recv.decrypt(_nonce(self._recv_dir, frame.seq), frame.payload, frame.header())
        except InvalidTag as exc:
            raise LinkError(ErrorCode.DECRYPT_FAILED, "authentication tag mismatch") from exc
        # Only advance the replay window after authentication succeeded.
        if not self._window.check_and_update(frame.seq):
            raise LinkError(ErrorCode.REPLAY_DETECTED, f"seq {frame.seq} replayed or too old")
        return pt


__all__ = [
    "SecureChannel", "new_ephemeral", "dh", "transcript_hash", "derive_session_keys",
    "pair_key", "proof", "proof_ok", "DIR_CLIENT_TO_SERVER", "DIR_SERVER_TO_CLIENT",
    "decode_header", "HEADER_SIZE",
]
