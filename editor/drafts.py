# -*- coding: utf-8 -*-

"""
editor.drafts
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    What the editor saves waits in a folder of its own, laid out as the project: the game only
    changes when it is published. A file removed leaves a mark there until then.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
from json import dumps, loads
from pathlib import Path
from typing import Iterable
import os
import tempfile

# import game_libs
from game_libs.assets_registry import ASSET_FILES, DELETED

BASES: str = "bases.json"       # file -> hash of the one of the game when its draft was begun, or null
NEW, CHANGED, REMOVED = "nouveau", "modifie", "supprime"


@dataclass(frozen=True)
class Draft:
    """A file waiting to be published."""
    kind: str
    name: str
    what: str                   # NEW, CHANGED or REMOVED
    conflict: bool              # the one of the game has changed since


# ----- Drafts class ----- #
class Drafts:
    """Drafts object: the files waiting in a folder, for the project at root."""

    def __init__(self, root: Path, folder: Path) -> None:
        self.root, self.folder = Path(root), Path(folder)

    # ----- Places ----- #
    def path(self, kind: str, name: str) -> Path:
        """Where the draft of a file is, or would be."""
        folder, ext = ASSET_FILES[kind]
        return self.folder / folder / f"{name}{ext}"

    def stable(self, kind: str, name: str) -> Path:
        """Where the one of the game is."""
        folder, ext = ASSET_FILES[kind]
        return self.root / folder / f"{name}{ext}"

    def holds(self, kind: str, name: str) -> bool:
        """This file is not the one of the game: changed, new or removed."""
        path = self.path(kind, name)
        return path.exists() or _mark(path).exists()

    def names(self, kind: str) -> tuple[set[str], set[str]]:
        """(names of the drafts of a kind, names removed)"""
        folder, ext = ASSET_FILES[kind]
        files = [path.name for path in (self.folder / folder).glob("*")]
        return ({name.removesuffix(ext) for name in files if name.endswith(ext)},
                {name.removesuffix(ext + DELETED) for name in files if name.endswith(ext + DELETED)})

    # ----- Changes ----- #
    def write(self, kind: str, name: str, raw: bytes) -> None:
        """Keep a file; one that is again as in the game is no longer a draft."""
        path, stable = self.path(kind, name), self.stable(kind, name)
        if stable.exists() and _same(stable.read_bytes(), raw):
            self.forget(kind, name)
            return
        self._begin(kind, name)
        replace_file(path, raw)
        _mark(path).unlink(missing_ok=True)

    def remove(self, kind: str, name: str) -> None:
        """Remove a file, from the game too once published."""
        path = self.path(kind, name)
        if self.stable(kind, name).exists():
            self._begin(kind, name)
            replace_file(_mark(path), b"")
            path.unlink(missing_ok=True)
        else:
            self.forget(kind, name)

    def forget(self, kind: str, name: str) -> None:
        """Go back to the file of the game."""
        path = self.path(kind, name)
        path.unlink(missing_ok=True)
        _mark(path).unlink(missing_ok=True)
        bases = self._bases()
        if bases.pop(_id(kind, name), "") != "":
            self._keep(bases)

    # ----- Publishing ----- #
    def all(self) -> list[Draft]:
        """Everything that waits, the levels last."""
        bases, found = self._bases(), []
        for kind in ASSET_FILES:
            kept, removed = self.names(kind)
            for name in sorted(kept | removed, key=str.casefold):
                now = _print_of(self.stable(kind, name))
                what = REMOVED if name not in kept else CHANGED if now is not None else NEW
                found.append(Draft(kind, name, what, bases.get(_id(kind, name), now) != now))
        return sorted(found, key=lambda draft: draft.kind == "level")

    def publish(self, drafts: Iterable[Draft]) -> None:
        """Put these drafts in the game, all of them or none: OSError when one cannot be."""
        drafts = list(drafts)
        before = {}
        try:
            for draft in drafts:
                stable = self.stable(draft.kind, draft.name)
                old = stable.read_bytes() if stable.exists() else None
                if draft.what == REMOVED:
                    before[stable] = old
                    stable.unlink(missing_ok=True)
                else:
                    raw = self.path(draft.kind, draft.name).read_bytes()
                    before[stable] = old
                    replace_file(stable, raw)
        except OSError:
            for stable, old in before.items():
                if old is None:
                    stable.unlink(missing_ok=True)
                elif not stable.exists() or stable.read_bytes() != old:
                    replace_file(stable, old)
            raise
        for draft in drafts:
            self.forget(draft.kind, draft.name)

    # ----- Beginnings ----- #
    def _bases(self) -> dict[str, str | None]:
        try:
            bases = loads((self.folder / BASES).read_text(encoding="utf-8"))
            return bases if isinstance(bases, dict) else {}
        except (OSError, ValueError):
            return {}                           # nobody will be warned, nothing is lost

    def _keep(self, bases: dict[str, str | None]) -> None:
        if bases:
            replace_file(self.folder / BASES, dumps(bases, indent=4).encode("utf-8"))
        else:
            (self.folder / BASES).unlink(missing_ok=True)

    def _begin(self, kind: str, name: str) -> None:
        """Remember the file of the game a new draft comes from."""
        if self.holds(kind, name):
            return
        self._keep({**self._bases(), _id(kind, name): _print_of(self.stable(kind, name))})


# ----- Helpers ----- #
def replace_file(path: Path, raw: bytes) -> None:
    """Write a file beside the original, then put it in its place in one step."""
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temporary = tempfile.mkstemp(prefix=".", suffix=".tmp", dir=path.parent)
    try:
        with os.fdopen(handle, "wb") as file:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, path)
    except BaseException:
        os.unlink(temporary)
        raise


def _mark(path: Path) -> Path:
    """What says that a file is removed."""
    return path.with_name(path.name + DELETED)


def _id(kind: str, name: str) -> str:
    return f"{kind}/{name.casefold()}"


def _lines(raw: bytes) -> bytes:
    return raw.replace(b"\r\n", b"\n")          # Git writes them again its own way


def _same(one: bytes, other: bytes) -> bool:
    return _lines(one) == _lines(other)


def _print_of(path: Path) -> str | None:
    return sha256(_lines(path.read_bytes())).hexdigest() if path.exists() else None
