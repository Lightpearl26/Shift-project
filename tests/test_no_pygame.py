# -*- coding: utf-8 -*-

"""
tests.test_no_pygame
___________________________________________________________________________________________________
Description:
    The project no longer depends on pygame nor OpenGL, and only the managers, the
    renderers and the asset caches talk to pyvkgame.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = [p for p in ROOT.rglob("*.py")
           if not {".venv", "build", "dist", ".superpowers"} & set(p.relative_to(ROOT).parts)]


def _importing(pattern: str, files, indented: bool = True) -> list[str]:
    """Files importing a module (indented: also imports inside blocks, like TYPE_CHECKING)."""
    regex = re.compile(rf"^{'\\s*' if indented else ''}(import|from)\s+({pattern})\b", re.M)
    return [str(p.relative_to(ROOT)) for p in files if regex.search(p.read_text(encoding="utf-8"))]


def test_no_pygame_imports() -> None:
    assert _importing("pygame|OpenGL", SOURCES) == []


def test_pyvkgame_confined() -> None:
    folders = ("scenes", "transitions", "dialog", "ecs_core", "level")
    files = [p for p in SOURCES if p.parent.name in folders or p.parent.parent.name in folders]
    # type-only imports under TYPE_CHECKING are indented and allowed
    assert _importing("pyvkgame", files, indented=False) == []
