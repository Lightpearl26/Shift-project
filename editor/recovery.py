# -*- coding: utf-8 -*-

"""
editor.recovery
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    Copies of the work not saved yet, written from time to time in cache/editor/, to take it
    back after a crash. Never touches the files of the project.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime
from json import dumps, loads
from pathlib import Path
from typing import BinaryIO
import msvcrt
import os

# import game_libs
from game_libs import logger

# import editor
from .model import Document, EditorModel
from .storage import replace_file

FILE: str = "session.json"
LOCK: str = "lock"


@dataclass
class RecoveredSession:
    """Work left by an editor that stopped without saving."""
    level: str
    date: datetime
    documents: list[Document]
    hashes: dict[tuple[str, str], str | None]   # files as that editor had read them
    folder: Path


# ----- Recovery class ----- #
class Recovery:
    """
    Recovery object

    Each running editor has its own folder, with a file it keeps locked: when the lock is free,
    the editor that made the folder no longer runs.
    """

    def __init__(self, folder: Path = Path("cache/editor"), interval: float = 60.0) -> None:
        self.folder: Path = Path(folder)
        self.interval: float = interval
        self._own: Path | None = None           # made with the first copy
        self._lock: BinaryIO | None = None
        self._found: RecoveredSession | None = None
        self._written: tuple | None = None      # states of the documents in the last copy
        self._time: float = 0.0
        self._warned: bool = False

    # ----- Copies ----- #
    def update(self, dt: float, model: EditorModel) -> str | None:
        """
        Write a copy every interval seconds while something is not saved, and remove it once
        saved. Returns a message to show the first time it fails.
        """
        if model.level is None or not model.dirty:
            self._time = 0.0
            self.clear()
            return None
        self._time += dt
        if self._time < self.interval:
            return None
        return self.write(model)

    def write(self, model: EditorModel) -> str | None:
        """Write a copy now if something changed since the last one; same result as update()."""
        self._time = 0.0
        states = tuple((*key, doc.state) for key, doc in model.documents.items())
        if not model.dirty or states == self._written:
            return None
        content = {
            "level": model.level.name,
            "date": datetime.now().isoformat(timespec="seconds"),
            "documents": [{"kind": doc.kind, "name": doc.name, "dirty": doc.dirty,
                           "new": doc.saved_state is None,
                           "hash": model.storage.seen(doc.kind, doc.name), "data": doc.data}
                          for doc in model.documents.values()],
        }
        try:
            self._make_folder()
            replace_file(self._own / FILE, dumps(content, ensure_ascii=False).encode("utf-8"))
        except OSError as e:
            logger.warning(f"[Editor] Recovery copy not written: {e}")
            if self._warned:
                return None
            self._warned = True
            return ("La copie de secours n'a pas pu être écrite. Vous pouvez continuer, mais "
                    "enregistrez souvent.")
        self._written = states
        return None

    def _make_folder(self) -> None:
        if self._own is not None:
            return
        own = self.folder / f"{datetime.now():%Y%m%d-%H%M%S-%f}-{os.getpid()}"
        own.mkdir(parents=True)
        self._lock = _take(own)
        self._own = own

    def clear(self) -> None:
        """Remove the copy of this editor: the work is saved, or given up by the user."""
        self._written = None
        own = self._own
        if own is not None:
            self.release()
            _remove(own)

    def release(self) -> None:
        """Leave the copy where it is for the next editor."""
        if self._lock is not None:
            self._lock.close()
        self._lock = self._own = self._written = None

    # ----- After a crash ----- #
    def pending(self) -> RecoveredSession | None:
        """Last work left by an editor that no longer runs. Unreadable copies are put aside."""
        self._found = None
        for folder in sorted(self.folder.glob("*/"), reverse=True):
            if folder == self._own:
                continue
            try:
                lock = _take(folder)
            except OSError:
                continue                        # its editor is running
            lock.close()
            path = folder / FILE
            if not path.exists():
                _remove(folder)
                continue
            try:
                self._found = _parse(path)
                return self._found
            except Exception as e:              # whatever a damaged file makes the parser do
                logger.warning(f"[Editor] Recovery copy unreadable: {path}: {e!r}")
                try:
                    os.replace(path, path.with_suffix(".bad"))
                except OSError:
                    pass
        return None

    def restore(self, model: EditorModel) -> None:
        """Open the work found by pending(), as modified."""
        found = self._found
        for (kind, name), seen in found.hashes.items():
            model.storage.remember(kind, name, seen)
        model.open_documents(found.documents)
        self.write(model)
        if self._written is not None:           # the old copy is no longer the only one
            self.discard()

    def discard(self) -> None:
        """Remove the work found by pending()."""
        if self._found is not None:
            _remove(self._found.folder)
            self._found = None


# ----- Helpers ----- #
def _take(folder: Path) -> BinaryIO:
    """Lock a folder until the file returned is closed; OSError when another editor has it."""
    file = open(folder / LOCK, "a+b")
    try:
        file.seek(0)
        msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
    except OSError:
        file.close()
        raise
    return file


def _remove(folder: Path) -> None:
    """Remove a folder made here; one holding anything else, like a ".bad" copy, stays."""
    try:
        for name in (FILE, LOCK):
            (folder / name).unlink(missing_ok=True)
        folder.rmdir()
    except OSError:
        pass


def _parse(path: Path) -> RecoveredSession:
    content = loads(path.read_text(encoding="utf-8"))
    documents, hashes = [], {}
    for entry in content["documents"]:
        saved = None if entry["new"] else 0
        doc = Document(entry["kind"], entry["name"], entry["data"], int(entry["dirty"]), saved)
        documents.append(doc)
        hashes[(doc.kind, doc.name)] = entry["hash"]
    EditorModel.check_documents(documents)
    return RecoveredSession(content["level"], datetime.fromisoformat(content["date"]), documents,
                            hashes, path.parent)
