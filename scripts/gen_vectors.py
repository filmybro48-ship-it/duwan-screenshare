"""Generate deterministic cross-language vectors from the Python reference.
Usage: python3 scripts/gen_vectors.py  (writes shared/TestVectors/frame_vectors.json)"""
import json, pathlib, sys
root = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(root / "shared/DUWANLINK/reference"))
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from duwanlink.frame import Frame, Channel, MsgType, FLAG_ENCRYPTED, FLAG_ACK_REQUIRED
from duwanlink.crypto import _nonce

key = bytes(range(32))
plain = Frame(Channel.CONTROL, MsgType.HEARTBEAT, 0, 7, 123456789, b'{"n":1}')
out = {"plain_frame": {"channel": 0, "msg_type": 19, "flags": 0, "seq": 7, "ts_us": 123456789,
                       "payload_hex": plain.payload.hex(), "wire_hex": plain.encode().hex()}}
sealed = []
for direction, seq, ts, mtype, flags, pt in [
    (0, 0, 1000, MsgType.CONFIGURE_CAMERA, FLAG_ACK_REQUIRED, b'{"camera_id":"back-main","fps":60}'),
    (1, 5, 2000, MsgType.ACK, 0, b'{"ok":true}'),
]:
    flags |= FLAG_ENCRYPTED
    header = Frame(Channel.CONTROL, mtype, flags, seq, ts, b"\0" * (len(pt) + 16)).header()
    ct = ChaCha20Poly1305(key).encrypt(_nonce(direction, seq), pt, header)
    wire = Frame(Channel.CONTROL, mtype, flags, seq, ts, ct).encode()
    sealed.append({"direction": direction, "seq": seq, "ts_us": ts, "msg_type": int(mtype),
                   "flags": flags, "plaintext_hex": pt.hex(), "wire_hex": wire.hex()})
out["key_hex"] = key.hex()
out["sealed_frames"] = sealed
dest = root / "shared/TestVectors/frame_vectors.json"
dest.write_text(json.dumps(out, indent=2) + "\n")
print("wrote", dest)
