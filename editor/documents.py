# -*- coding: utf-8 -*-

"""
editor.documents
___________________________________________________________________________________________________
File infos:

    - Author: Franck Lafiteau
    - Version: 1.0
___________________________________________________________________________________________________
Description:
    A file opened in the editor, and what an action has just changed.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from __future__ import annotations
from dataclasses import dataclass, field

# import editor
from .tile_ops import Cell


@dataclass
class Document:
    """A file opened in the editor."""
    kind: str
    name: str
    data: dict
    state: int = 0                      # changes with each action, comes back when undone
    saved_state: int | None = 0         # None: not on the disk yet

    @property
    def dirty(self) -> bool:
        """It differs from its file."""
        return self.state != self.saved_state


@dataclass(frozen=True)
class Change:
    """What an action, its undo or its redo has just modified."""
    kind: str                           # "tiles" | "map" | "level" | "type" | "script" | "dialog" | "cinematic" |
                                        # "open"
    tilemap: str | None = None
    cells: frozenset[Cell] = field(default_factory=frozenset)
