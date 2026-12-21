import json
import random

import pytest

from duwanlink import ErrorCode, LinkError
from duwanlink import frame as fr
from duwanlink import capabilities as caps_mod
from duwanlink import media
from duwanlink.frame import Channel, Frame, FrameDecoder, MsgType
from duwanlink.handshake import ClientEndpoint, ServerEndpoint, MAX_PIN_ATTEMPTS

CAPS = {
    "cameras": [{
        "id": "back-main", "formats": [
            {"width": 3840, "height": 2160, "fps_min": 24, "fps_max": 60, "codecs": ["hevc", "h264"], "hdr": True},
            {"width": 3840, "height": 2160, "fps_min": 24, "fps_max": 30, "codecs": ["hevc"], "cinematic": True},
            {"width": 1920, "height": 1080, "fps_min": 24, "fps_max": 120, "codecs": ["hevc", "h264"]},
        ],
        "controls": {"iso": {"min": 50, "max": 3200}, "zoom": {"min": 1.0, "max": 15.0}},
    }]
}


def connect(server=None, client=None):
    server = server or ServerEndpoint("iphone-1", pin="123456")
    client = client or ClientEndpoint("pc-1")
    ch = client.hello()
    sh = server.on_hello(ch)
    client.on_server_hello(sh)
    return server, client


# ---- frame codec ---------------------------------------------------------
def test_header_is_24_bytes_and_roundtrips():
    f = Frame(Channel.CONTROL, MsgType.HEARTBEAT, 0, 7, 123456789, b"abc")
    raw = f.encode()
    assert fr.HEADER_SIZE == 24 and len(raw) == 24 + 3
    assert fr.decode(raw) == f


@pytest.mark.parametrize("mutate,code", [
    (lambda b: b"XXXX" + b[4:], ErrorCode.MALFORMED_FRAME),
    (lambda b: b[:4] + bytes([9]) + b[5:], ErrorCode.UNSUPPORTED_VERSION),
    (lambda b: b[:-1], ErrorCode.MALFORMED_FRAME),
])
def test_malformed_frames_rejected(mutate, code):
    raw = Frame(Channel.CONTROL, MsgType.HEARTBEAT, 0, 1, 1, b"abc").encode()
    with pytest.raises(LinkError) as e:
        fr.decode(mutate(raw))
    assert e.value.code == code


def test_stream_decoder_handles_arbitrary_chunking():
    frames = [Frame(Channel.CONTROL, MsgType.HEARTBEAT, 0, i, i, bytes([i]) * i) for i in range(1, 30)]
    blob = b"".join(f.encode() for f in frames)
    dec, out, pos = FrameDecoder(), [], 0
    rng = random.Random(1)
    while pos < len(blob):
        n = rng.randint(1, 17)
        out += dec.feed(blob[pos:pos + n])
        pos += n
    assert out == frames


# ---- handshake / pairing -------------------------------------------------
def test_pair_then_authenticate_new_session():
    server, client = connect()
    reply = server.on_pair(client.pair_request("123456"))
    client.on_pair_reply(reply)
    assert client.pairing_secret == server.paired["pc-1"]
    # brand new session using stored secret, no PIN
    server2, client2 = connect(server, ClientEndpoint("pc-1", pairing_secret=client.pairing_secret))
    client2.on_auth_reply(server2.on_authenticate(client2.auth_request()))


def test_wrong_pin_rejected_and_locks():
    server, client = connect()
    for i in range(MAX_PIN_ATTEMPTS):
        server, client = connect(server, ClientEndpoint("pc-1"))
        with pytest.raises(LinkError) as e:
            server.on_pair(client.pair_request("000000"))
        assert e.value.code == ErrorCode.PAIRING_FAILED
    server, client = connect(server, ClientEndpoint("pc-1"))
    with pytest.raises(LinkError) as e:
        server.on_pair(client.pair_request("123456"))  # even the right PIN is now locked out
    assert e.value.code == ErrorCode.PAIRING_LOCKED
    server.reset_pin("654321")
    server, client = connect(server, ClientEndpoint("pc-1"))
    client.on_pair_reply(server.on_pair(client.pair_request("654321")))


def test_unpaired_client_cannot_authenticate():
    server, client = connect()
    client.pairing_secret = b"\x01" * 32
    with pytest.raises(LinkError) as e:
        server.on_authenticate(client.auth_request())
    assert e.value.code == ErrorCode.AUTH_REQUIRED


def test_wrong_secret_fails_authentication():
    server, client = connect()
    client.on_pair_reply(server.on_pair(client.pair_request("123456")))
    server2, client2 = connect(server, ClientEndpoint("pc-1", pairing_secret=b"\x02" * 32))
    with pytest.raises(LinkError) as e:
        server2.on_authenticate(client2.auth_request())
    assert e.value.code == ErrorCode.AUTH_FAILED


def test_version_negotiation_failure():
    server = ServerEndpoint("iphone-1", pin="123456")
    client = ClientEndpoint("pc-1")
    with pytest.raises(LinkError) as e:
        server.on_hello(client.hello(versions=[7, 8]))
    assert e.value.code == ErrorCode.UNSUPPORTED_VERSION
    assert e.value.details["supported"] == [1]


# ---- secure channel ------------------------------------------------------
def test_encrypted_roundtrip_both_directions():
    server, client = connect()
    f = client.channel.seal(Channel.CONTROL, MsgType.HEARTBEAT, b'{"n":1}', 10)
    assert b'"n"' not in f.payload
    assert server.channel.open(fr.decode(f.encode())) == b'{"n":1}'
    g = server.channel.seal(Channel.CONTROL, MsgType.ACK, b"ok", 11)
    assert client.channel.open(g) == b"ok"


def test_tampered_header_or_payload_fails():
    server, client = connect()
    f = client.channel.seal(Channel.CONTROL, MsgType.HEARTBEAT, b"hello", 1)
    bad_payload = Frame(f.channel, f.msg_type, f.flags, f.seq, f.timestamp_us, bytes([f.payload[0] ^ 1]) + f.payload[1:])
    bad_ts = Frame(f.channel, f.msg_type, f.flags, f.seq, f.timestamp_us + 1, f.payload)
    bad_type = Frame(f.channel, MsgType.STOP_STREAM, f.flags, f.seq, f.timestamp_us, f.payload)
    for bad in (bad_payload, bad_ts, bad_type):
        with pytest.raises(LinkError) as e:
            server.channel.open(bad)
        assert e.value.code == ErrorCode.DECRYPT_FAILED


def test_replay_and_reorder_window():
    server, client = connect()
    frames = [client.channel.seal(Channel.VIDEO, MsgType.VIDEO_PACKET, bytes([i]), i) for i in range(5)]
    for f in (frames[0], frames[2], frames[1]):  # reorder is allowed
        server.channel.open(f)
    with pytest.raises(LinkError) as e:
        server.channel.open(frames[2])  # replay
    assert e.value.code == ErrorCode.REPLAY_DETECTED
    server.channel.open(frames[4])
    server.channel.open(frames[3])


def test_cross_session_frames_do_not_decrypt():
    s1, c1 = connect()
    s2, c2 = connect()
    f = c1.channel.seal(Channel.CONTROL, MsgType.HEARTBEAT, b"x", 1)
    with pytest.raises(LinkError):
        s2.channel.open(f)


def test_reflection_attack_rejected():
    server, client = connect()
    f = client.channel.seal(Channel.CONTROL, MsgType.HEARTBEAT, b"x", 1)
    with pytest.raises(LinkError):  # a client frame bounced back to the client
        client.channel.open(f)


# ---- media ---------------------------------------------------------------
def _frame_data(n, seed):
    return random.Random(seed).randbytes(n)


def test_video_fragment_reassemble_in_and_out_of_order():
    data = _frame_data(10_000, 1)
    pkts = media.fragment(media.CODEC_HEVC, 1, 1000, data, keyframe=True, has_config=True)
    assert len(pkts) > 1 and all(len(p) <= media.VP_SIZE + media.DEFAULT_FRAGMENT for p in pkts)
    random.Random(3).shuffle(pkts)
    r, out = media.Reassembler(), None
    for p in pkts:
        out = r.add(p) or out
    assert out.data == data and out.keyframe and out.has_config and r.dropped_frames == 0


def test_packet_loss_drops_frame_and_requests_keyframe():
    r = media.Reassembler()
    f1 = media.fragment(media.CODEC_H264, 1, 0, _frame_data(5000, 1), keyframe=True)
    f2 = media.fragment(media.CODEC_H264, 2, 33, _frame_data(5000, 2), keyframe=False)
    f3 = media.fragment(media.CODEC_H264, 3, 66, _frame_data(3000, 3), keyframe=False)
    for p in f1:
        r.add(p)
    for p in f2[:-1]:        # last fragment of frame 2 never arrives
        assert r.add(p) is None
    done = None
    for p in f3:
        done = r.add(p) or done
    assert done.frame_id == 3 and r.dropped_frames == 1 and r.need_keyframe
    r.add(f2[-1])            # late fragment must not resurrect frame 2
    assert r.dropped_frames == 1
    k = media.fragment(media.CODEC_H264, 4, 99, _frame_data(2000, 4), keyframe=True)
    for p in k:
        r.add(p)
    assert not r.need_keyframe


def test_inflight_limit_evicts_oldest():
    r = media.Reassembler(max_inflight=2)
    for fid in range(1, 6):  # only the first fragment of each of 5 frames
        r.add(media.fragment(media.CODEC_H264, fid, 0, _frame_data(5000, fid), False)[0])
    assert r.dropped_frames == 3


def test_media_rejects_garbage():
    with pytest.raises(LinkError):
        media.Reassembler().add(b"short")
    with pytest.raises(LinkError):
        media.fragment(9, 1, 0, b"x", False)


# ---- capabilities --------------------------------------------------------
def test_configure_accepts_only_real_formats():
    ok = caps_mod.validate_configure(CAPS, {"camera_id": "back-main", "width": 3840, "height": 2160,
                                            "fps": 60, "codec": "hevc"})
    assert ok["fps"] == 60
    for bad in (
        {"width": 3840, "height": 2160, "fps": 120, "codec": "hevc"},
        {"width": 3840, "height": 2160, "fps": 60, "codec": "av1"},
        {"width": 1280, "height": 720, "fps": 30, "codec": "h264"},
    ):
        with pytest.raises(LinkError) as e:
            caps_mod.validate_configure(CAPS, {"camera_id": "back-main", **bad})
        assert e.value.code == ErrorCode.UNSUPPORTED_FORMAT


def test_cinematic_only_on_cinematic_formats():
    base = {"camera_id": "back-main", "width": 3840, "height": 2160, "codec": "hevc", "cinematic": True}
    assert caps_mod.validate_configure(CAPS, {**base, "fps": 30})["cinematic"]
    with pytest.raises(LinkError):
        caps_mod.validate_configure(CAPS, {**base, "fps": 60})


def test_control_validation():
    assert caps_mod.validate_control(CAPS, "back-main", "iso", 400) == 400
    with pytest.raises(LinkError) as e:
        caps_mod.validate_control(CAPS, "back-main", "iso", 99999)
    assert e.value.code == ErrorCode.OUT_OF_RANGE
    with pytest.raises(LinkError) as e:
        caps_mod.validate_control(CAPS, "back-main", "aperture", 1.4)
    assert e.value.code == ErrorCode.UNSUPPORTED_CONTROL
    with pytest.raises(LinkError) as e:
        caps_mod.validate_control(CAPS, "nope", "iso", 100)
    assert e.value.code == ErrorCode.INVALID_ARGUMENT


# ---- end to end: a rejected command is reported as rejected --------------
def test_end_to_end_command_ack_and_error():
    server, client = connect()
    client.on_pair_reply(server.on_pair(client.pair_request("123456")))
    state = {"fps": 30}

    def device_handle(frame):
        body = json.loads(server.channel.open(frame))
        try:
            cfg = caps_mod.validate_configure(CAPS, body)
            state.update(fps=cfg["fps"])
            return server.channel.seal(Channel.CONTROL, MsgType.ACK,
                                       json.dumps({"ref_seq": frame.seq, "ok": True, "state": state}).encode(), 5)
        except LinkError as err:
            return server.channel.seal(Channel.CONTROL, MsgType.ERROR,
                                       json.dumps({**err.to_payload(frame.seq), "state": state}).encode(), 5)

    req = lambda fps: client.channel.seal(Channel.CONTROL, MsgType.CONFIGURE_CAMERA, json.dumps(
        {"camera_id": "back-main", "width": 3840, "height": 2160, "fps": fps, "codec": "hevc"}).encode(),
        1, fr.FLAG_ACK_REQUIRED)
    reply = device_handle(req(60))
    assert reply.msg_type == MsgType.ACK and json.loads(client.channel.open(reply))["state"]["fps"] == 60
    reply = device_handle(req(120))
    body = json.loads(client.channel.open(reply))
    assert reply.msg_type == MsgType.ERROR and body["name"] == "UNSUPPORTED_FORMAT"
    assert body["state"]["fps"] == 60  # actual device state still reported, unchanged


# ---- cross-language vectors ---------------------------------------------
def test_vectors_file_matches_reference():
    import pathlib
    from duwanlink.crypto import SecureChannel
    vec = json.loads((pathlib.Path(__file__).resolve().parents[3] / "TestVectors" / "frame_vectors.json").read_text())
    p = vec["plain_frame"]
    assert fr.decode(bytes.fromhex(p["wire_hex"])).payload.hex() == p["payload_hex"]
    key = bytes.fromhex(vec["key_hex"])
    for s in vec["sealed_frames"]:
        # receiver of direction d uses the opposite "send" direction
        rx = SecureChannel(send_key=b"\x00" * 32, recv_key=key, send_dir=1 - s["direction"])
        assert rx.open(fr.decode(bytes.fromhex(s["wire_hex"]))).hex() == s["plaintext_hex"]
