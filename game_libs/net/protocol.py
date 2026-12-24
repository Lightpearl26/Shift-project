# -*- coding: utf-8 -*-

"""
game_libs.net.protocol
___________________________________________________________________________________________________
Description:
    Form of the messages between two games: JSON objects, compressed. Nothing read there is trusted:
    whatever is not a message is refused.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from hashlib import sha256
import json
from pathlib import Path
import zlib

VERSION: int = 8            # of the messages: changes with their form
PORT: int = 50505           # UDP
MAX_SIZE: int = 1 << 20     # bytes of a message
FOLDERS: tuple[str, ...] = ("levels", "tilemaps", "tilesets/data", "blueprints", "sprites", "dialogs", "cinematics",
                            "ai_scripts")
EXTENSIONS: tuple[str, ...] = (".json", ".dlg", ".ai")


class ProtocolError(ValueError):
    """What the other game says makes no sense."""


# ----- Messages ----- #
def write(content: object) -> bytes:
    """Something ready to be sent."""
    text = json.dumps(content, separators=(",", ":"), ensure_ascii=False).encode("utf-8", "replace")
    if len(text) > MAX_SIZE:
        raise ProtocolError(f"message of {len(text)} bytes")
    return text


def _refuse(constant: str) -> None:
    raise ValueError(f"{constant} is not a number")


def read(data: bytes) -> object:
    """What write() was given."""
    try:
        return json.loads(data.decode("utf-8"), parse_constant=_refuse)
    except (ValueError, RecursionError) as e:
        raise ProtocolError(f"unreadable message: {type(e).__name__}") from e


def is_message(content: object) -> dict:
    """The message itself, or ProtocolError when it is not one."""
    if not isinstance(content, dict) or not isinstance(content.get("kind"), str):
        raise ProtocolError("not a message")
    return content


def pack(message: dict) -> bytes:
    """A message, compressed."""
    return zlib.compress(write(message), 6)


def unpack(data: bytes) -> dict:
    """The message pack() was given."""
    reader = zlib.decompressobj()
    try:
        text = reader.decompress(data, MAX_SIZE)
    except zlib.error as e:
        raise ProtocolError("unreadable message") from e
    if reader.unconsumed_tail or not reader.eof:
        raise ProtocolError("message cut, or too long")
    return is_message(read(text))


# ----- Files ----- #
def fingerprint(root: str = "assets") -> str:
    """
    What tells two versions of the files of the game apart; the way lines end does not count. A game
    that reads the drafts of the editor is another version.
    """
    from ..assets_registry import AssetsRegistry
    known = _print_of(Path(root), EXTENSIONS)
    if AssetsRegistry.drafts is not None:
        known = sha256((known + _print_of(Path(AssetsRegistry.drafts) / root, None)).encode("ascii")).hexdigest()
    return known


def _print_of(base: Path, extensions: tuple[str, ...] | None) -> str:
    """The same for one folder; extensions: None for every file."""
    digest = sha256()
    for folder in FOLDERS:
        for path in sorted((base / folder).rglob("*"), key=lambda p: p.relative_to(base).as_posix()):
            if (extensions is None or path.suffix in extensions) and path.is_file():
                content = path.read_bytes().replace(b"\r\n", b"\n")
                digest.update(f"{path.relative_to(base).as_posix()}\0{len(content)}\0".encode("utf-8"))
                digest.update(content)
    return digest.hexdigest()
