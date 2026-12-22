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
import zlib

# import external modules
import pytest

# import game_libs
from game_libs.net.protocol import MAX_SIZE, ProtocolError, fingerprint, pack, unpack


def test_a_message_comes_out_as_it_went_in() -> None:
    message = {"kind": "state", "x": 1.5, "text": "\u00e9 « »"}
    assert unpack(pack(message)) == message


@pytest.mark.parametrize("data", [
    b"", b"oops", zlib.compress(b"{oops"), zlib.compress(b"[1]"), zlib.compress(b'{"kind": 3}'), zlib.compress(b"\xff\xfe"),
    zlib.compress(b"[" * 100_000), zlib.compress(b'{"kind": "state", "x": NaN}'), pack({"kind": "state"})[:-3],
    zlib.compress(b" " * (MAX_SIZE + 1))])
def test_a_bad_message_is_refused(data) -> None:
    with pytest.raises(ProtocolError):
        unpack(data)


def test_a_message_too_long_is_not_sent() -> None:
    with pytest.raises(ProtocolError):
        pack({"kind": "state", "text": "a" * MAX_SIZE})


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
