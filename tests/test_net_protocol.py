# -*- coding: utf-8 -*-

"""
tests.test_net_protocol
___________________________________________________________________________________________________
Description:
    The messages between two games, and what tells that both have the same files.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import struct

# import external modules
import pytest

# import game_libs
from game_libs.net.protocol import MAX_SIZE, Decoder, ProtocolError, encode, fingerprint


def _framed(body: bytes) -> bytes:
    return struct.pack(">I", len(body)) + body


def test_messages_survive_any_cut() -> None:
    sent = [{"kind": "state", "x": 1.5}, {"kind": "keys", "text": "\u00e9 « »"}]
    data, decoder, got = b"".join(map(encode, sent)), Decoder(), []
    for i in range(len(data)):
        got += decoder.feed(data[i:i + 1])
    assert got == sent
    assert Decoder().feed(data) == sent


@pytest.mark.parametrize("data", [
    struct.pack(">I", MAX_SIZE + 1), _framed(b"{oops"), _framed(b"[1]"), _framed(b'{"kind": 3}'), _framed(b"\xff\xfe"),
    _framed(b"[" * 100_000), _framed(b'{"kind": "state", "x": NaN}')])
def test_a_bad_message_is_refused(data) -> None:
    with pytest.raises(ProtocolError):
        Decoder().feed(data)


def test_a_message_too_long_is_not_sent() -> None:
    with pytest.raises(ProtocolError):
        encode({"kind": "state", "text": "a" * MAX_SIZE})


def test_fingerprint_sees_content_not_line_ends(tmp_path) -> None:
    (tmp_path / "levels").mkdir()
    file = tmp_path / "levels" / "a.json"
    file.write_bytes(b"{\n}")
    first = fingerprint(str(tmp_path))
    file.write_bytes(b"{\r\n}")
    assert fingerprint(str(tmp_path)) == first
    file.write_bytes(b"{\n1}")
    assert fingerprint(str(tmp_path)) != first


def test_fingerprint_sees_names(tmp_path) -> None:
    (tmp_path / "dialogs").mkdir()
    (tmp_path / "dialogs" / "a.dlg").write_bytes(b"x")
    first = fingerprint(str(tmp_path))
    (tmp_path / "dialogs" / "a.dlg").rename(tmp_path / "dialogs" / "b.dlg")
    assert fingerprint(str(tmp_path)) != first
