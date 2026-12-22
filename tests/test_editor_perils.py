# -*- coding: utf-8 -*-

"""
tests.test_editor_perils
___________________________________________________________________________________________________
Description:
    The spikes and the way out in the editor: placed, set, checked, and tried.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import shutil
from pathlib import Path

# import external modules
import pytest

# import editor
from editor.validation import check

from .test_editor_entity_panels import _pick, _select

pytestmark = pytest.mark.gpu
WAY_OUT = 4                                     # added after the entities of the level "Tests"
ASSETS = Path(__file__).parents[1] / "assets"


@pytest.fixture
def level(app):
    """The level "Tests" with a way out."""
    root = app.model.storage.root
    for name in ("Sortie", "Pics_sol"):
        shutil.copy(ASSETS / f"blueprints/{name}.json", root / "assets/blueprints")
        for end in (".json", ".png"):
            shutil.copy(ASSETS / f"sprites/{name.lower()}{end}", root / "assets/sprites")
    app.open_level("Tests")
    app.refresh_files()
    app.drive.frame()
    app.drive.click_on("tab:entities")
    app.model.add_entity("Sortie", 216, 264)
    _select(app, WAY_OUT)
    return app


def test_choose_where_it_leads(level) -> None:
    assert level.model.value(WAY_OUT, "Exit") == {"level": ""}
    _pick(level, f"entity:{WAY_OUT}:exit", 1 + level.levels.index("Tests"))
    assert level.model.value(WAY_OUT, "Exit") == {"level": "Tests"}
    assert not any("introuvable" in one.message for one in check(level.model))
    _pick(level, f"entity:{WAY_OUT}:exit", 0)
    assert "Exit" not in level.model.entity(WAY_OUT)["overrides"]


def test_a_missing_level_is_said(level) -> None:
    level.model.set_values(WAY_OUT, {"Exit": {"level": "Absent"}}, "essai")
    found = [one for one in check(level.model) if "Absent" in one.message]
    assert len(found) == 1 and found[0].entity == WAY_OUT and not found[0].blocking
    level.drive.frame(2)


def test_only_a_way_out_leads_somewhere(level) -> None:
    level.model.add_entity("Pics_sol", 312, 264)
    _select(level, WAY_OUT + 1)
    assert f"entity:{WAY_OUT + 1}:width" in level.drive.rects
    assert f"entity:{WAY_OUT + 1}:exit" not in level.drive.rects


def test_the_last_way_out_stops_the_try(level) -> None:
    level.play.start()
    level.drive.frame(4)
    assert level.mode == "play"
    level.play.session.finished = True
    level.drive.frame(2)
    assert level.mode == "edit"
