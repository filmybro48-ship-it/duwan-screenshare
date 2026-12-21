# DUWANLINK v1 (draft, original design)

Internal project identifier only. The Python package in `reference/` is the executable specification; `reference/tests` is the conformance suite. Swift/C# implementations must match it byte for byte.

## 1. Framing
24-byte big-endian header, then payload.

| Offset | Size | Field |
|-------:|-----:|-------|
| 0 | 4 | magic `DWLK` |
| 4 | 1 | version (1) |
| 5 | 1 | channel: 0 control, 1 video, 2 audio, 3 telemetry |
| 6 | 1 | message type (table below) |
| 7 | 1 | flags: 0x01 encrypted, 0x02 ack required |
| 8 | 4 | sequence number, per direction, never wraps (session ends at 2^31) |
| 12 | 8 | sender timestamp, microseconds |
| 20 | 4 | payload length (ciphertext + 16-byte tag when encrypted) |

Max payload 4 MiB. Receivers reject bad magic, unsupported version, oversize or truncated frames with `MALFORMED_FRAME` / `UNSUPPORTED_VERSION`.

## 2. Message types
HELLO 1, PAIR 2, AUTHENTICATE 3, CAPABILITIES 4, CONFIGURE_CAMERA 5, START_STREAM 6, STOP_STREAM 7, START_RECORDING 8, STOP_RECORDING 9, CAMERA_CONTROL 10, LENS_CONTROL 11, ZOOM_CONTROL 12, FOCUS_CONTROL 13, EXPOSURE_CONTROL 14, WHITE_BALANCE_CONTROL 15, CINEMATIC_CONTROL 16, AUDIO_CONTROL 17, TELEMETRY 18, HEARTBEAT 19, ERROR 20, ACK 21 (added; carries applied state), VIDEO_PACKET 32, AUDIO_PACKET 33.

Control payloads are compact JSON (sorted keys). Media payloads are binary and never JSON.

## 3. Session establishment
1. Client sends plaintext HELLO `{versions, client_id, eph}`; server replies HELLO `{version, device_id, eph, already_paired}`. Highest common version wins; none -> `UNSUPPORTED_VERSION` with the supported list.
2. Both derive `transcript = SHA256(len||clientHello || len||serverHello)` and X25519 shared secret. Session keys: HKDF-SHA256(shared, salt=transcript, info="DWLK v1 session keys") -> 32-byte key per direction.
3. All later frames are ChaCha20-Poly1305. Nonce = direction (u32) || seq (u64). The 24-byte header is the AAD, so channel, type, flags, seq and timestamp are authenticated.
4. First contact: PAIR with HMAC proof keyed by HKDF(shared || PIN, transcript). Server proves PIN knowledge back and returns a 32-byte long-term pairing secret. 5 failed attempts lock pairing until the user resets the PIN on the phone.
5. Later contact: AUTHENTICATE with HMAC(pairing_secret, "client-auth" || transcript) and mutual server proof. The fresh ephemeral keys in the transcript prevent replay of old proofs.

Replay protection: 64-entry sliding window, updated only after the tag verifies. Reordering within the window is accepted (needed for media); duplicates are `REPLAY_DETECTED`.

## 4. Commands, acknowledgements, errors
Every state-changing command sets "ack required". The device answers with ACK `{ref_seq, ok, state}` (state = what is *actually* applied) or ERROR `{code, name, message, details, ref_seq, state}`. A desktop UI must display `state`, never the requested value.
Codes: MALFORMED_FRAME 1, UNSUPPORTED_VERSION 2, AUTH_REQUIRED 3, AUTH_FAILED 4, PAIRING_FAILED 5, PAIRING_LOCKED 6, REPLAY_DETECTED 7, DECRYPT_FAILED 8, UNKNOWN_COMMAND 9, INVALID_ARGUMENT 10, UNSUPPORTED_FORMAT 11, UNSUPPORTED_CONTROL 12, OUT_OF_RANGE 13, DEVICE_BUSY 14, INTERNAL 15.

## 5. Capabilities
The phone sends a CAPABILITIES document built from real `AVCaptureDevice.Format` data (cameras -> formats -> width/height/fps range/codecs/hdr/cinematic, and control ranges). The phone validates every CONFIGURE_CAMERA / control request against it *before* touching the capture session. See `reference/duwanlink/capabilities.py`.

## 6. Video packets
20-byte header (codec, flags keyframe/config, frame id, pts, fragment index/count) + up to 1100 bytes of encoded Annex-B data. The receiver reassembles, drops incomplete frames when newer ones complete or too many are in flight, and raises `need_keyframe` so the controller can request an IDR. Audio packet format: **not yet specified**.

## 7. Not decided / not done
Transport (TCP vs UDP vs RTP vs WebRTC), audio packet format, reconnection/resume tokens, telemetry schema, USB carrier, PAKE replacement for PIN scheme, Swift and C# implementations, JSON schemas in `ProtocolSchemas/`.
