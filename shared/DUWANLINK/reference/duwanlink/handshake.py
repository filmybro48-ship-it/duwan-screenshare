"""HELLO / PAIR / AUTHENTICATE state machines (client and server)."""
from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass, field

from . import crypto
from .errors import ErrorCode, LinkError
from .frame import VERSION

MAX_PIN_ATTEMPTS = 5
SUPPORTED_VERSIONS = [VERSION]


def _j(obj: dict) -> bytes:
    return json.dumps(obj, separators=(",", ":"), sort_keys=True).encode()


def new_pin() -> str:
    return f"{secrets.randbelow(10**6):06d}"


@dataclass
class ServerEndpoint:
    device_id: str
    pin: str
    paired: dict[str, bytes] = field(default_factory=dict)  # client_id -> long-term secret
    failed_attempts: int = 0
    # per-session
    _priv: object = None
    _client_hello: bytes = b""
    _server_hello: bytes = b""
    _shared: bytes = b""
    _client_id: str = ""
    transcript: bytes = b""
    channel: crypto.SecureChannel | None = None

    def on_hello(self, client_hello: bytes) -> bytes:
        msg = json.loads(client_hello)
        common = sorted(set(msg.get("versions", [])) & set(SUPPORTED_VERSIONS))
        if not common:
            raise LinkError(ErrorCode.UNSUPPORTED_VERSION, "no common protocol version",
                            {"supported": SUPPORTED_VERSIONS, "offered": msg.get("versions", [])})
        self._priv, pub = crypto.new_ephemeral()
        self._client_id = msg["client_id"]
        server_hello = _j({
            "version": common[-1], "device_id": self.device_id, "eph": pub.hex(),
            "already_paired": self._client_id in self.paired,
        })
        self._client_hello, self._server_hello = client_hello, server_hello
        self._shared = crypto.dh(self._priv, bytes.fromhex(msg["eph"]))
        self.transcript = crypto.transcript_hash(client_hello, server_hello)
        c2s, s2c = crypto.derive_session_keys(self._shared, self.transcript)
        self.channel = crypto.SecureChannel(send_key=s2c, recv_key=c2s,
                                            send_dir=crypto.DIR_SERVER_TO_CLIENT)
        return server_hello

    def on_pair(self, payload: dict) -> dict:
        if self.failed_attempts >= MAX_PIN_ATTEMPTS:
            raise LinkError(ErrorCode.PAIRING_LOCKED, "too many failed pairing attempts")
        key = crypto.pair_key(self._shared, self.pin, self.transcript)
        if not crypto.proof_ok(key, b"client", self.transcript, bytes.fromhex(payload["proof"])):
            self.failed_attempts += 1
            raise LinkError(ErrorCode.PAIRING_FAILED, "PIN proof rejected",
                            {"attempts_left": MAX_PIN_ATTEMPTS - self.failed_attempts})
        self.failed_attempts = 0
        secret = os.urandom(32)
        self.paired[self._client_id] = secret
        return {"server_proof": crypto.proof(key, b"server", self.transcript).hex(),
                "pairing_secret": secret.hex()}

    def on_authenticate(self, payload: dict) -> dict:
        secret = self.paired.get(self._client_id)
        if secret is None:
            raise LinkError(ErrorCode.AUTH_REQUIRED, "client not paired")
        if not crypto.proof_ok(secret, b"client-auth", self.transcript, bytes.fromhex(payload["proof"])):
            raise LinkError(ErrorCode.AUTH_FAILED, "authentication proof rejected")
        return {"server_proof": crypto.proof(secret, b"server-auth", self.transcript).hex()}

    def reset_pin(self, pin: str | None = None) -> None:
        self.pin = pin or new_pin()
        self.failed_attempts = 0


@dataclass
class ClientEndpoint:
    client_id: str
    pairing_secret: bytes | None = None
    _priv: object = None
    _client_hello: bytes = b""
    _shared: bytes = b""
    transcript: bytes = b""
    channel: crypto.SecureChannel | None = None
    negotiated_version: int = 0

    def hello(self, versions: list[int] | None = None) -> bytes:
        self._priv, pub = crypto.new_ephemeral()
        self._client_hello = _j({
            "versions": versions or SUPPORTED_VERSIONS, "client_id": self.client_id, "eph": pub.hex(),
        })
        return self._client_hello

    def on_server_hello(self, server_hello: bytes) -> None:
        msg = json.loads(server_hello)
        self.negotiated_version = msg["version"]
        self._shared = crypto.dh(self._priv, bytes.fromhex(msg["eph"]))
        self.transcript = crypto.transcript_hash(self._client_hello, server_hello)
        c2s, s2c = crypto.derive_session_keys(self._shared, self.transcript)
        self.channel = crypto.SecureChannel(send_key=c2s, recv_key=s2c,
                                            send_dir=crypto.DIR_CLIENT_TO_SERVER)

    def pair_request(self, pin: str) -> dict:
        key = crypto.pair_key(self._shared, pin, self.transcript)
        self._pair_key = key
        return {"proof": crypto.proof(key, b"client", self.transcript).hex()}

    def on_pair_reply(self, reply: dict) -> None:
        if not crypto.proof_ok(self._pair_key, b"server", self.transcript, bytes.fromhex(reply["server_proof"])):
            raise LinkError(ErrorCode.PAIRING_FAILED, "server failed to prove PIN knowledge")
        self.pairing_secret = bytes.fromhex(reply["pairing_secret"])

    def auth_request(self) -> dict:
        if self.pairing_secret is None:
            raise LinkError(ErrorCode.AUTH_REQUIRED, "not paired")
        return {"proof": crypto.proof(self.pairing_secret, b"client-auth", self.transcript).hex()}

    def on_auth_reply(self, reply: dict) -> None:
        assert self.pairing_secret is not None
        if not crypto.proof_ok(self.pairing_secret, b"server-auth", self.transcript,
                               bytes.fromhex(reply["server_proof"])):
            raise LinkError(ErrorCode.AUTH_FAILED, "server authentication failed")
