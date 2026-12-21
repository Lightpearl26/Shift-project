# -*- coding: utf-8 -*-

"""
tests.helpers_editor
___________________________________________________________________________________________________
Description:
    A copy of the project files the editor tests may modify.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import shutil
from pathlib import Path

DATA_FOLDERS = ("levels", "tilemaps", "tilesets/data", "tilesets/graphics", "ai_scripts", "dialogs",
                "blueprints", "sprites")


def copy_project(root: Path) -> Path:
    """Copy the assets the editor reads into root."""
    for folder in DATA_FOLDERS:
        shutil.copytree(Path("assets") / folder, root / "assets" / folder)
    return root


def snapshot(root: Path) -> dict[str, bytes]:
    """Content of every file below root."""
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}
