# -*- coding: utf-8 -*-

"""
tests.test_editor_secret_way
___________________________________________________________________________________________________
Description:
    A secret way opened by a lever, made and tried without leaving the editor.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import shutil
from pathlib import Path

# import external modules
import pytest

# import game_libs
from game_libs.cinematic.stage import move
from game_libs.ecs_core.ai.vocabulary import COMMANDS
from game_libs.header import ComponentTypes as C

# import editor
from editor.entity_settings import behaviours
from editor.validation import check

from .test_editor_block_settings import choose, phrase
from .test_editor_entity_panels import _click, _name, _pick, _select
from .test_editor_play import _new, _play, _run

pytestmark = pytest.mark.gpu
ASSETS = Path(__file__).parents[1] / "assets"
LEVER, WALL = 0, 1
GROUND = 10 * 48


def _add(app, text: str) -> None:
    """Add an action after the chosen one, by its sentence in the list."""
    app.blocks.add(next(i for i, one in enumerate(COMMANDS) if (one.title or one.text) == text))
    app.drive.frame()


def test_a_secret_way_made_in_the_editor(app) -> None:
    root = app.model.storage.root
    for name in ("Levier", "Porte"):
        shutil.copy(ASSETS / f"blueprints/{name}.json", root / "assets/blueprints")
        for end in (".json", ".png"):
            shutil.copy(ASSETS / f"sprites/{name.lower()}{end}", root / "assets/sprites")
    for name in ("levier_signal", "projectile"):
        (root / "assets/ai_scripts/templates").mkdir(exist_ok=True)
        shutil.copy(ASSETS / f"ai_scripts/templates/{name}.ai", root / "assets/ai_scripts/templates")
    _new(app)
    app.refresh_files()
    app.model.add_entity("Levier", 408, GROUND - 24)
    app.model.add_entity("Porte", 792, GROUND - 48)
    app.open_tab("entities")
    app.drive.frame()

    # the lever sends a signal
    names = [name for name, _ in behaviours(app)]
    _select(app, LEVER)
    _pick(app, f"entity:{LEVER}:script", names.index("templates/levier_signal"))

    # the wall answers it: a behaviour of its own, made of blocks
    _select(app, WALL)
    _pick(app, f"entity:{WALL}:script", names.index("templates/projectile"))
    _click(app, f"entity:{WALL}:edit")
    _name(app, "Passage")
    app.drive.frame(2)
    _pick(app, f"{choose(app, 0)}:if0", phrase("je recois le signal"))
    choose(app, 0, 0)
    _add(app, "Devenir invisible")
    _add(app, "Se laisser traverser, ou non")
    choose(app, 0, 0)
    app.blocks.remove()
    app.drive.frame()
    text = app.model.text("ai_script", "Passage")
    assert "signal(ouvre)" in text and "set_hidden True" in text and "set_property PHASABLE True" in text
    assert "vanish" not in text
    assert not [one.message for one in check(app.model) if "signal" in one.message]

    # tried with « Jouer »
    session = _play(app)
    level, wall = session.level, session.level.entities[WALL]
    speed = session.engine.get_component(level.player.eid, C.VELOCITY)

    def walk() -> float:
        move(level, level.player.eid, (680, GROUND - 24))
        for _ in range(90):
            speed.x = 240
            _run(session, 1)
        return level.player.pos.x

    _run(session, 30)
    assert walk() < 792 and wall.eid not in session.engine.hidden
    level.signals.sent.append(("ouvre", level.entities[LEVER].eid))
    _run(session, 3)
    assert wall.eid in session.engine.hidden and walk() > 792 + 48 and level.ai_errors == {}
