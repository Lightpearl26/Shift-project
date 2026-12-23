# -*- coding: utf-8 -*-

"""
tests.test_editor_devices
___________________________________________________________________________________________________
Description:
    Levers, plates, doors and keys in the editor: linked on the map, set, checked, and tried.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import shutil
from pathlib import Path

# import external modules
import pytest
from pyvkgame import keys

# import editor
from editor.validation import check

from .test_editor_entity_panels import _click, _fill, _pick, _select

pytestmark = pytest.mark.gpu
LEVER, PLATE, DOOR = 4, 5, 6                    # added after the entities of the level "Tests"
ASSETS = Path(__file__).parents[1] / "assets"


@pytest.fixture
def level(app):
    """The level "Tests" with a lever, a plate and a door."""
    root = app.model.storage.root
    for name in ("Levier", "Levier_minute", "Plaque", "Porte", "Porte_a_cle", "Cle"):
        shutil.copy(ASSETS / f"blueprints/{name}.json", root / "assets/blueprints")
        for end in (".json", ".png"):
            shutil.copy(ASSETS / f"sprites/{name.lower()}{end}", root / "assets/sprites")
    app.open_level("Tests")
    app.refresh_files()
    app.drive.frame()
    app.drive.click_on("tab:entities")
    for kind, x in (("Levier", 216), ("Plaque", 312), ("Porte", 408)):
        app.model.add_entity(kind, x, 264)
    _select(app, DOOR)
    return app


def _on_map(app, index: int) -> None:
    """Click an entity on the map."""
    view, (x, y, _, _) = app.viewport, app.model.hitbox(index)
    app.drive.click(view.rect.x + (x - view.x) * view.zoom, view.rect.y + (y - view.y) * view.zoom)
    app.drive.frame()


def _said(app, word: str) -> list:
    return [one for one in check(app.model) if word in one.message]


def _links(app) -> list[int]:
    return app.model.links_of(DOOR)


def test_link_a_door_by_clicking(level) -> None:
    _click(level, f"entity:{DOOR}:link")
    _on_map(level, LEVER)
    _on_map(level, PLATE)
    assert _links(level) == [LEVER, PLATE] and level.tools.entities.chosen == [DOOR]
    _on_map(level, LEVER)                       # again: no more
    assert _links(level) == [PLATE]
    level.drive.key(keys.ESCAPE)
    assert level.tools.entities.linking is None and level.tools.entities.chosen == [DOOR]
    _on_map(level, LEVER)
    assert level.tools.entities.chosen == [LEVER] and level.model.linked_to(PLATE) == [DOOR]


def test_a_click_elsewhere_ends_it(level) -> None:
    _click(level, f"entity:{DOOR}:link")
    _on_map(level, DOOR)
    assert level.tools.entities.linking is None and _links(level) == []


def test_one_link_is_one_action(level) -> None:
    level.model.toggle_link(DOOR, LEVER)
    assert level.model.id_of(LEVER)
    level.model.undo()
    assert _links(level) == [] and not level.model.id_of(LEVER)


def test_take_a_link_away_and_choose_how_many(level) -> None:
    for one in (LEVER, PLATE):
        level.model.toggle_link(DOOR, one)
    level.drive.frame(2)
    _click(level, f"entity:{DOOR}:arg:un_seul")
    assert level.model.behaviour(DOOR)[1]["un_seul"] is True
    _click(level, f"entity:{DOOR}:unlink:{LEVER}")
    level.drive.frame()
    assert _links(level) == [PLATE]
    assert f"entity:{DOOR}:unlink:{LEVER}" not in level.drive.rects


def test_removing_a_mechanism_takes_its_links(level) -> None:
    for one in (LEVER, PLATE):
        level.model.toggle_link(DOOR, one)
    kept = level.model.id_of(PLATE)
    level.model.remove_entities([LEVER])
    assert level.model.link_ids(DOOR - 1) == [kept]
    level.model.undo()
    assert _links(level) == [LEVER, PLATE]


def test_delay_and_colours(level) -> None:
    level.model.set_entity_type(LEVER, "Levier_minute")
    _select(level, LEVER)
    _fill(level, f"entity:{LEVER}:arg:delai", "3")
    assert level.model.behaviour(LEVER)[1]["delai"] == 3
    key = level.model.add_entity("Cle", 504, 264)
    _select(level, key)
    _pick(level, f"entity:{key}:arg:couleur", 1)
    assert level.model.behaviour(key)[1]["couleur"] == "bleu"
    door = level.model.add_entity("Porte_a_cle", 600, 264)
    _select(level, door)
    assert f"entity:{door}:link" not in level.drive.rects
    assert len(_said(level, "Il manque l'objet")) == 1
    _pick(level, f"entity:{door}:arg:couleur", 1)
    assert not _said(level, "Il manque l'objet")
    level.model.add_entity("Porte_a_cle", 696, 264)
    level.model.set_arguments(door + 1, {"couleur": "bleu"})
    assert [one.entity for one in _said(level, "Il manque l'objet")] == [door + 1]       # a key is used once


def test_what_is_wrong_is_said(level) -> None:
    assert [one.entity for one in _said(level, "n'est relie a aucun")] == [DOOR]
    assert [one.entity for one in _said(level, "n'est relie a rien")] == [LEVER, PLATE]
    level.model.toggle_link(DOOR, LEVER)
    assert not _said(level, "n'est relie a aucun") and len(_said(level, "n'est relie a rien")) == 1
    level.model.set_entity_type(LEVER, "Pics_absents")
    assert [one.entity for one in _said(level, "n'existe plus")] == [DOOR]
    level.drive.frame(2)


def test_what_is_built_here_works_in_the_try(level) -> None:
    level.model.toggle_link(DOOR, LEVER)
    level.play.start()
    level.drive.frame(3)
    game = level.play.session.level
    game.engine.switched.add(game.entities[LEVER].eid)
    level.drive.frame(60)
    assert game.engine.get_component(game.entities[DOOR].eid, "Hitbox").rect.h < 96


def test_the_trial_level_has_no_problem_of_mechanism(app) -> None:
    from editor.model import EditorModel
    from editor.storage import Storage
    model = EditorModel(Storage(ASSETS.parent))
    model.open_level("Mecaniques")
    assert not [one.message for one in check(model) if one.entity is not None]


def test_a_door_that_does_not_slide(level) -> None:
    level.model.set_behaviour(LEVER, "templates/porte")
    assert [one.entity for one in _said(level, "coulisse, mais")] == [LEVER]


def test_a_teleportation_is_a_sentence_and_is_checked(level) -> None:
    from editor.blocks import read, write
    from editor.sentences import block_text
    from editor.scripts import needs
    text = ("page:\n    condition: True\n    commands:\n        teleport player here 600 900\n"
            "        teleport player Ailleurs 600 900\n        teleport player Ailleurs start\n")
    script = read(text)
    assert [block_text(block, []) for block in script.situations[0].blocks] == [
        "Teleporter le joueur dans ce niveau, en 600, 900",
        "Teleporter le joueur dans Ailleurs, en 600, 900", "Envoyer le joueur au depart de Ailleurs"]
    assert write(script).strip() == text.strip()
    found = needs(text, {})
    assert found.levels == {"Ailleurs"} and found.destinations == ((600.0, 900.0),)
    level.model.create_text("ai_script", "envoi", text)
    level.model.set_behaviour(LEVER, "envoi")
    assert len(_said(level, "« Ailleurs », qui est introuvable")) == 1
