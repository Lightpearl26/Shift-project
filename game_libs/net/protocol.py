# -*- coding: utf-8 -*-

"""
game_libs.net.protocol
___________________________________________________________________________________________________
Description:
    Form of the messages between two games: JSON objects, each after its size. Nothing read there is
    trusted: whatever is not a message is refused.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from hashlib import sha256
import json
from pathlib import Path
import struct

VERSION: int = 1            # of the messages: changes with their form
PORT: int = 50505
MAX_SIZE: int = 1 << 20     # bytes of a message
FOLDERS: tuple[str, ...] = ("levels", "tilemaps", "tilesets/data", "blueprints", "sprites", "dialogs", "cinematics",
                            "ai_scripts")
EXTENSIONS: tuple[str, ...] = (".json", ".dlg", ".ai")
_SIZE = struct.Struct(">I")


class ProtocolError(ValueError):
    """What the other game says makes no sense."""


def encode(message: dict) -> bytes:
    """A message ready to be sent."""
    body = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    if len(body) > MAX_SIZE:
        raise ProtocolError(f"message of {len(body)} bytes")
    return _SIZE.pack(len(body)) + body


def _refuse(constant: str) -> None:
    raise ValueError(f"{constant} is not a number")


# ----- Decoder class ----- #
class Decoder:
    """Decoder object: gives back the messages, however they were cut on the way."""

    def __init__(self) -> None:
        self._data: bytearray = bytearray()

    def feed(self, data: bytes) -> list[dict]:
        """The messages completed by these bytes."""
        self._data += data
        messages = []
        while len(self._data) >= _SIZE.size:
            size, = _SIZE.unpack_from(self._data)
            if size > MAX_SIZE:
                raise ProtocolError(f"message of {size} bytes")
            end = _SIZE.size + size
            if len(self._data) < end:
                break
            messages.append(self._read(bytes(self._data[_SIZE.size:end])))
            del self._data[:end]
        return messages

    @staticmethod
    def _read(body: bytes) -> dict:
        try:
            message = json.loads(body.decode("utf-8"), parse_constant=_refuse)
        except (ValueError, RecursionError) as e:
            raise ProtocolError(f"unreadable message: {type(e).__name__}") from e
        if not isinstance(message, dict) or not isinstance(message.get("kind"), str):
            raise ProtocolError("not a message")
        return message


# ----- Files ----- #
def fingerprint(root: str = "assets") -> str:
    """What tells two versions of the files of the game apart; the way lines end does not count."""
    digest, base = sha256(), Path(root)
    for folder in FOLDERS:
        for path in sorted((base / folder).rglob("*"), key=lambda p: p.relative_to(base).as_posix()):
            if path.suffix in EXTENSIONS and path.is_file():
                content = path.read_bytes().replace(b"\r\n", b"\n")
                digest.update(f"{path.relative_to(base).as_posix()}\0{len(content)}\0".encode("utf-8"))
                digest.update(content)
    return digest.hexdigest()
