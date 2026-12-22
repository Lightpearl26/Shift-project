# -*- coding: utf-8 -*-

"""
tests.test_editor_scene
___________________________________________________________________________________________________
Description:
    The tab of the scenes: list, scene opened, and the map as it is at an instant.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pytest
from pyvkgame import keys

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.cinematic.script import parse
from game_libs.cinematic.stage import Stage
from game_libs.ecs_core.engine import Engine
from game_libs.header import ComponentTypes as C

# import editor
from editor import scene_edits as edits

from .helpers_scene import COMPANION, FLOOR_Y, actor, asks, entity, evasion, passage, prison, scene
from .test_editor_entity_panels import _click, _name

pytestmark = pytest.mark.gpu


@pytest.fixture
def stage(app):
    """stage(*entities, **options): the level of the prison opened, and its scene "evasion"."""
    def run(*entities, opened: str | None = "evasion", more: dict | None = None, **options):
        for (kind, name), content in {**(more or {}), **prison(*entities, **options)}.items():
            app.model.storage.write(kind, name, content if isinstance(content, dict) else {"text": content})
        app.open_level("Prison")
        app.dialog = None
        if opened:
            app.open_scene(opened)
        app.drive.frame(2)
        return app
    return run


def places(level) -> dict[str, tuple]:
    """Where the characters with an id are, and what they do."""
    found = {}
    for one in (level.player, *level.entities):
        if one.id:
            state = level.engine.get_component(one.eid, C.STATE)
            found[one.id] = (tuple(level.engine.get_component(one.eid, C.HITBOX).pos),
                             level.engine.get_component(one.eid, C.XDIRECTION).value, state.flags,
                             one.eid in level.engine.absent)
    return found


# ----- List ----- #
def test_create_a_scene_from_the_tab(stage) -> None:
    app = stage(opened=None)
    rows = {tab: app.drive.rects[f"tab:{tab}"].y for tab in ("scenery", "backgrounds", "entities", "dialogs", "scenes")}
    assert len(set(rows.values())) == 2 and rows["dialogs"] == rows["scenes"] > rows["scenery"]
    _click(app, "tab:scenes")
    assert app.scene.rows == [("evasion", "Prison")] and app.scene.name is None
    _click(app, "new_scene")
    _name(app, "la fin")
    assert "espace" in app.dialog.error
    app.drive.click_on("name")
    _name(app, "souvenir")
    assert app.scene.name == "souvenir" and app.cinematics == ["evasion", "souvenir"]
    assert app.model.storage.read("cinematic", "souvenir")["level"] == "Prison"
    app.drive.click_on("scenes:0")
    app.drive.frame()
    assert app.scene.name == "evasion"


def test_delete_a_scene(stage) -> None:
    app = stage(start="evasion")
    app.drive.frame(30)
    assert app.scene.uses == ["le niveau « Prison »"]
    _click(app, "scene:delete")
    assert app.dialog is None
    app.model.set_start_cinematic(None)
    app.save()
    app.check_in = 0.0
    app.drive.frame(2)
    _click(app, "scene:delete")
    app.drive.click_on("dialog:0")
    app.drive.frame()
    assert app.scene.name is None and app.scene.rows == []


def test_settings_of_the_scene(stage) -> None:
    app = stage()
    _click(app, "scene:replay")
    assert app.model.cinematic("evasion")["replay"] is True
    app.undo()
    assert app.model.cinematic("evasion").get("replay", False) is False


# ----- Instant ----- #
def test_the_cursor_shows_the_instant(stage) -> None:
    app = stage()
    app.overlays.game_frame = False
    before = app.drive.image()
    app.scene.move_cursor(2)
    after = app.drive.image()
    x, y, w, h = app.viewport.rect
    assert np.any(before[y:y + h, x:x + w] != after[y:y + h, x:x + w])
    index = app.model.rank_of("e1")
    assert app.model.hitbox(index)[:2] == COMPANION
    edited = app.level.find("e1")
    assert tuple(app.level.engine.get_component(edited.eid, C.HITBOX).pos) == COMPANION
    assert app.scene.level is not app.level
    app.scene.move_cursor(99)
    assert app.scene.cursor == 4
    app.scene.move_cursor(-1)
    assert app.scene.cursor == 0


def test_the_map_of_the_scene_is_the_one_of_the_game(stage) -> None:
    app = stage()
    level = AssetsRegistry.load_level("Prison", Engine(), nav=False)
    game = Stage(level, parse("evasion", evasion()))
    game.start(game.cinematic.passages[0])
    for t in (0, 0.35, 0.5, 1, 1.5, 2, 2.95, 3, 3.5, 4, 1.25):
        game.show(t)
        app.scene.move_cursor(t)
        app.drive.frame()
        assert places(app.scene.level) == places(level)
        assert app.scene.level.tilemap.grid == level.tilemap.grid
        assert app.scene.level.camera.pos == level.camera.pos


def test_the_level_changed_changes_the_scene(stage) -> None:
    app = stage()
    app.model.move_player(300, 300)
    app.model.paint({(20, 5): 0})
    app.drive.frame()
    assert places(app.scene.level)["player"][0] == (300, 300)
    assert app.scene.level.tilemap.grid[5][20] == 0
    app.undo()
    app.drive.frame()
    assert app.scene.level.tilemap.grid[5][20] == -1


# ----- Tab ----- #
def test_scenes_of_other_levels_open_their_level(stage) -> None:
    app = stage()
    app.open_level("Tests")
    app.dialog = None
    app.drive.frame()
    assert app.scene.name is None
    app.model.move_player(300, 300)
    app.open_scene("evasion")
    assert app.dialog is not None and app.model.level.name == "Tests"
    app.drive.frame()
    app.drive.click_on("dialog:1")          # do not save
    app.drive.frame()
    assert (app.model.level.name, app.scene.name, app.tab) == ("Prison", "evasion", "scenes")


def test_leaving_the_tab_shows_the_level_again(stage) -> None:
    app = stage()
    app.scene.move_cursor(3)
    app.drive.frame()
    assert app.shown_level is app.scene.level
    app.open_tab("entities")
    app.drive.frame()
    assert app.shown_level is app.level
    app.open_tab("scenes")
    app.drive.frame()
    assert app.shown_level is app.scene.level and app.scene.cursor == 3


def test_the_banner_says_what_is_edited(stage) -> None:
    app = stage()
    assert "scene:banner" in app.drive.rects
    app.open_tab("scenery")
    app.drive.frame()
    assert "scene:banner" not in app.drive.rects


def test_clicks_never_change_the_level(stage) -> None:
    app = stage()
    before = app.model.level.state, app.model.map.state
    app.drive.click(*app.viewport.rect.center)
    app.drive.key("b")
    app.drive.click(*app.viewport.rect.center)
    assert (app.model.level.state, app.model.map.state) == before and app.tab == "scenes"


# ----- Damaged files ----- #
def test_an_unreadable_scene_is_shown_as_a_problem(stage) -> None:
    app = stage(opened=None)
    path = app.model.storage.path("cinematic", "evasion")
    path.write_text('{"level": "Prison", "passages": 3}', encoding="utf-8")
    app.refresh_files()
    app.open_scene("evasion")
    app.drive.frame(2)
    assert "abîmée" in app.scene.problem and app.scene.level is None
    app.save()
    assert path.read_text(encoding="utf-8") == '{"level": "Prison", "passages": 3}'


def test_a_track_whose_character_is_gone_does_not_stop_the_others(stage) -> None:
    app = stage(scenes={"evasion": scene(actor("e1", {"t": 0, "pos": [500, 500]}),
                                         actor("e9", {"t": 0, "pos": [0, 0]}))})
    assert places(app.scene.level)["e1"][0] == (500, 500)
    assert list(app.scene.broken) == [1] and "plus dans le niveau" in app.scene.broken[1]


def test_a_scene_removed_elsewhere_closes(stage) -> None:
    app = stage()
    app.model.storage.path("cinematic", "evasion").unlink()
    app.refresh_files()
    app.drive.frame(2)
    assert app.scene.name is None and app.message_error


def test_the_scene_of_a_level_which_is_gone(stage) -> None:
    app = stage(scenes={"perdue": scene(level="Nulle part")})
    app.open_scene("perdue")
    app.drive.frame(2)
    assert app.model.level.name == "Prison" and "Nulle part" in app.scene.problem


def test_entity_which_cannot_be_drawn(stage) -> None:
    app = stage(entity(600, 600, "e2", kind="Rien"), entity(*COMPANION, "e1"))
    assert "e1" in places(app.scene.level) and "e2" not in places(app.scene.level)


# ----- Behaviours ----- #
def test_scene_created_from_a_behaviour(stage) -> None:
    app = stage(opened=None)
    given = []
    app.ask_new_scene(given.append)
    _name(app, "autre")
    assert given == ["autre"] and app.scene.name is None and "autre" in app.cinematics


# ----- Problems ----- #
def test_removing_an_entity_of_a_scene_asks_first(stage) -> None:
    app = stage(entity(*COMPANION, "e1"), entity(1500, COMPANION[1]))
    app.select_entity(1)
    app.drive.key(keys.DELETE)
    assert app.dialog is None and len(app.model.entities()) == 1
    for remove in (lambda: app.drive.key(keys.DELETE), lambda: app.drive.ctrl("x"),
                   lambda: _click(app, "entity:delete")):
        app.select_entity(0)
        app.drive.frame(2)
        remove()
        assert "« evasion »" in app.dialog.text and len(app.model.entities()) == 1
        app.drive.click_on("dialog:1")
        app.drive.frame()
        assert app.dialog is None and len(app.model.entities()) == 1
    app.drive.ctrl("x")
    app.drive.click_on("dialog:0")
    assert app.model.entities() == []
    app.undo()
    assert app.model.scenes_of_entity(0) == ["evasion"]


def test_a_problem_opens_the_scene_at_its_instant(stage) -> None:
    app = stage(opened=None, start="evasion", scenes={"evasion": scene(actor("e9", {"t": 1.5, "pos": [500, 500]}))})
    app.drive.frame(40)
    app.show_problem(next(p for p in app.problems if p.scene))
    app.drive.frame()
    assert (app.tab, app.scene.name, app.scene.cursor) == ("scenes", "evasion", 1.5)
    assert app.scene.level is not None and 0 in app.scene.broken
    _click(app, "tab:scenery")
    app.drive.key(keys.F5)
    assert app.mode == "edit" and app.message_error


def test_trying_shows_what_changing_would(stage) -> None:
    """Only what is tried is read again: the result has to be the one of the whole scene."""
    walk = actor("e1", {"t": 0, "pos": [600, 500]}, {"t": 3, "pos": [700, 500]})
    app = stage(scenes={"evasion": scene(passages=[
        passage("Début", walk, asks(1, Oui="Aider", Non="Aider")),
        passage("Aider", actor("player", {"t": 1, "pos": [300, 500]}), walk, asks(2, Oui="Début"))])})
    app.drive.frame()
    app.scene.show_passage("Aider")
    app.drive.frame()
    for action in (lambda data: edits.put(data, 1, 6, {"pos": [900, 500]}), lambda data: edits.set_length(data, 2),
                   lambda data: edits.put(data, 0, 0, {"facing": -1}), lambda data: data["tracks"].pop(0),
                   lambda data: data["tracks"].insert(0, actor("e1", {"t": 0, "visible": False})),
                   lambda data: data["tracks"].clear()):
        app.scene.try_out(action)
        app.scene.sync()
        assert app.scene._parsed() == parse("evasion", app.scene.whole)
    app.scene.stop()
    app.scene.sync()
    assert app.scene.whole == app.model.cinematic("evasion") and not app.model.dirty


def test_a_problem_opens_its_passage(stage) -> None:
    app = stage(opened=None, start="evasion", scenes={"evasion": scene(passages=[
        passage("Début", asks(1, Oui="Aider", Non="Aider")), passage("Aider", actor("e9", {"t": 1.5, "pos": [500, 500]}))])})
    app.drive.frame(40)
    app.show_problem(next(p for p in app.problems if p.scene))
    assert (app.scene.shown, app.scene.cursor) == ("Aider", 1.5)


# ----- The level changes under the scene ----- #
def test_enlarging_the_map_under_an_opened_scene(stage) -> None:
    app = stage()
    app.open_tab("scenery")
    app.model.resize(5, 0, 0, 0)
    app.drive.frame()
    app.open_tab("scenes")
    app.drive.frame()
    app.scene.move_cursor(2)
    app.scene.sync()
    assert places(app.scene.level)["e1"][0] == (500 + 240, COMPANION[1])
    assert app.scene.edit_scene("x", lambda data: data.update(replay=True)) and not app.message_error


def test_undo_of_the_character_chosen(stage) -> None:
    app = stage()
    app.model.add_entity("TestAI", 1500, COMPANION[1])
    app.drive.frame()
    app.scene.tool.person = 1
    app.drive.frame()
    app.drive.ctrl("z")
    app.drive.frame()
    assert app.scene.name == "evasion" and app.scene.tool.person is None and not app.message_error


def test_save_as_with_a_scene_not_saved_asks_first(stage) -> None:
    for answer, kept in ((0, True), (1, False)):
        app = stage()
        app.scene.edit_scene("x", lambda data: data.update(replay=True))
        app.ask_save_as()
        assert "evasion" in app.dialog.text
        app.drive.frame()
        app.drive.click_on("dialog:2")
        assert app.dialog is None and app.model.dirty
        app.ask_save_as()
        app.drive.frame()
        app.drive.click_on(f"dialog:{answer}")
        _name(app, f"Copie {answer}")
        assert app.model.level.name == f"Copie {answer}"
        assert app.model.storage.read("cinematic", "evasion").get("replay", False) is kept


# ----- Passages ----- #
def branching() -> dict:
    """« Début » asks « question » at 2 s: « Oui » leads to « Aider »."""
    return scene(passages=[
        passage("Début", asks(2, Oui="Aider"), actor("e1", {"t": 0, "pos": [500, FLOOR_Y]}, {"t": 2, "pos": [700, FLOOR_Y]}),
                {"kind": "sound", "keys": [{"t": 1, "se": "gate"}]}),
        passage("Aider", actor("e1", {"t": 0, "pos": None}, {"t": 1, "pos": [900, FLOOR_Y]}))])


@pytest.fixture
def branches(stage):
    """branches(): the scene branching(), opened. others: names of other scenes of the level."""
    def run(others: list[str] = (), **options):
        return stage(scenes={"evasion": branching(), **{name: scene() for name in others}}, **options)
    return run


@pytest.fixture
def two_ways(stage):
    """« Fin » comes after « Aider », where e1 goes to 900, or « Fuir », where it goes to 300."""
    def run(first: str = "Aider", second: str = "Fuir"):
        def goes(name: str, x: float) -> dict:
            return passage(name, actor("e1", {"t": 0, "pos": [x, FLOOR_Y]}), next={"passage": "Fin"})
        return stage(scenes={"evasion": scene(passages=[
            passage("Début", asks(2, Oui=first, Non=second)), goes("Aider", 900), goes("Fuir", 300),
            passage("Fin", actor("e1", {"t": 0, "pos": None}))])})
    return run


def test_changes_go_to_the_passage_shown(branches) -> None:
    app = branches()
    app.scene.show_passage("Aider")
    app.scene.add_track("sound")
    whole = app.model.cinematic("evasion")
    assert [len(p["tracks"]) for p in whole["passages"]] == [3, 2] and app.scene.shown == "Aider"


def test_a_passage_is_shown_from_where_it_starts(branches) -> None:
    app = branches()
    app.scene.move_cursor(1)
    app.scene.track = 1
    app.scene.show_passage("Aider")
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 700
    assert (app.scene.cursor, app.scene.track, app.scene.length) == (0, None, 4)
    app.scene.move_cursor(1)
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 900


def test_the_way_shown_can_be_chosen(two_ways) -> None:
    app = two_ways()
    app.scene.show_passage("Fin")
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 900
    app.scene.choose_way(1)
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 300 and not app.model.dirty
    app.scene.add_track("sound")
    app.scene.sync()
    assert app.scene.way == 1
    app.scene.edit_scene("x", lambda whole: edits.remove_passage(whole, "Fuir"))
    app.scene.sync()
    assert app.scene.way == 0 and places(app.scene.level)["e1"][0][0] == 900


def test_a_broken_track_on_the_way_is_left_out(stage) -> None:
    whole = branching()
    whole["passages"][0]["tracks"].append(actor("e9", {"t": 0, "pos": [0, 0]}))
    app = stage(scenes={"evasion": whole})
    app.scene.show_passage("Aider")
    app.scene.sync()
    assert places(app.scene.level)["e1"][0][0] == 700 and app.scene.broken == {}


def test_a_passage_nothing_leads_to_starts_as_the_level(stage) -> None:
    app = stage(scenes={"evasion": scene(passages=[
        passage("Début", actor("e1", {"t": 0, "pos": [500, FLOOR_Y]})), passage("Perdu")])})
    app.scene.show_passage("Perdu")
    app.scene.sync()
    assert app.scene.ways == [] and places(app.scene.level)["e1"][0] == COMPANION


def test_undo_shows_the_passage_it_changes(branches) -> None:
    app = branches()
    app.scene.show_passage("Aider")
    app.scene.add_track("sound")
    app.scene.show_passage("Début")
    app.undo()
    assert app.scene.shown == "Aider" and len(app.scene.data["tracks"]) == 1


def test_undo_of_the_passage_shown(branches) -> None:
    app = branches()
    app.scene.edit_scene("Ajouter un passage", lambda whole: edits.add_passage(whole, "Neuf"))
    app.scene.show_passage("Neuf")
    app.undo()
    assert app.scene.shown == "Début" and not app.message_error


def test_dragging_in_another_passage(branches) -> None:
    app = branches()
    app.scene.show_passage("Aider")
    app.scene.try_out(lambda data: edits.set_length(data, 9))
    app.scene.sync()
    assert app.scene.length == 9 and app.scene.shown == "Aider" and not app.model.dirty
    app.scene.stop()
    assert app.scene.length == 4
