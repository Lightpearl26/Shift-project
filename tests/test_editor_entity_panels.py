# -*- coding: utf-8 -*-

"""
tests.test_editor_entity_panels
___________________________________________________________________________________________________
Description:
    Panels of an entity and of a type, with the mouse and the keyboard.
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
from editor.entity_settings import behaviours
from editor.model import PLAYER

# import game_libs
from game_libs import config
from game_libs.ui import theme
from game_libs.ui.widgets import MAX_ROWS

pytestmark = pytest.mark.gpu
CHASER, BLOCK, PATROL, TALKER = range(4)        # entities of the level "Tests"
NEW = 4                                         # added by _add()


@pytest.fixture
def level(app):
    """The level "Tests", with the tab of the entities."""
    app.open_level("Tests")
    app.drive.frame()
    app.drive.click_on("tab:entities")
    app.drive.frame()
    return app


def _select(app, *indices: int) -> None:
    app.tools.entities.chosen = list(indices)
    app.drive.frame(2)


def _add(app) -> None:
    """Add and select an entity which has nothing of its own."""
    app.model.add_entity("TestAI", 216, 280)
    _select(app, NEW)


def _fill(app, id: str, text: str) -> None:
    """Type in a field and validate."""
    app.drive.click_on(id)
    app.drive.type(text)
    app.drive.key(keys.ENTER)


def _click(app, id: str) -> None:
    app.drive.click_on(id)
    app.drive.frame()


def _pick(app, id: str, row: int) -> None:
    """Choose a line of a list."""
    _click(app, id)
    for _ in range(row):                # the list may be longer than what it shows
        shown, field = app.drive.rects.get(f"{id}:list:{row}"), app.drive.rects[id]
        if shown and (shown.y < field.y or shown.bottom <= field.bottom + MAX_ROWS * theme.ROW):
            break
        app.drive.move(*next(rect for name, rect in app.drive.rects.items() if name.startswith(f"{id}:list:")).center)
        app.drive.scroll(-1)
        app.drive.frame()
    app.drive.click_on(f"{id}:list:{row}")
    app.drive.frame(2)                  # the choice is made on the first one


def _name(app, name: str) -> None:
    """Fill the dialog that asks for a name, and validate."""
    app.drive.frame()
    app.drive.ctrl("a")
    app.drive.type(name)
    app.drive.click_on("dialog:0")
    app.drive.frame()


def _ids(app, word: str) -> set[str]:
    return {id for id in app.drive.rects if word in id}


# ----- Entity ----- #
def test_panel_follows_the_selection(level) -> None:
    assert "use_view" in level.drive.rects
    _select(level, BLOCK)
    assert "entity:1:width" in level.drive.rects and "use_view" not in level.drive.rects
    _select(level, CHASER, BLOCK, PATROL)
    assert not _ids(level, "width") and {"entity:duplicate", "entity:delete"} <= set(level.drive.rects)
    _click(level, "entity:delete")
    assert len(level.model.entities()) == 1 and "use_view" in level.drive.rects


def test_edit_size_weight_speed(level) -> None:
    _select(level, PATROL)
    before = level.model.hitbox(PATROL)
    _fill(level, "entity:2:width", "96")
    _fill(level, "entity:2:height", "96")
    assert level.model.hitbox(PATROL) == (before[0], before[1] - 24, 96, 96)
    _fill(level, "entity:2:speed", "120")
    _fill(level, "entity:2:weight", "30")
    assert level.model.value(PATROL, "Mass")["value"] == 30
    assert level.model.speed(PATROL) == pytest.approx(120, abs=0.1)
    size = level._engine.get_component(level.level.entities[PATROL].eid, "Hitbox").size
    assert tuple(size) == (96, 96)


def test_back_to_the_type(level) -> None:
    _add(level)
    assert not _ids(level, ":reset")
    level.model.set_size(NEW, 96, None)
    level.model.set_weight(NEW, 30)
    level.drive.frame()
    assert _ids(level, ":reset") == {"entity:4:width:reset", "entity:4:weight:reset"}
    level.model.set_speed(NEW, 120)
    level.drive.frame()
    for name in ("width", "weight", "speed"):
        _click(level, f"entity:4:{name}:reset")
    assert level.model.entity(NEW)["overrides"] == {"Hitbox": {"x": 216, "y": 280}}
    _select(level, PATROL)              # it stores a width, the same as its type
    assert "entity:2:width:reset" in level.drive.rects


def test_no_speed_without_walk(level) -> None:
    _select(level, BLOCK)
    assert "entity:1:weight" in level.drive.rects and "entity:1:speed" not in level.drive.rects


def test_fit_size_to_the_image(level) -> None:
    _select(level, BLOCK)
    assert "entity:1:fit" not in level.drive.rects
    x, y, *_ = level.model.hitbox(BLOCK)
    level.model.set_size(BLOCK, 96, 96)
    level.drive.frame()
    _click(level, "entity:1:fit")
    assert level.model.hitbox(BLOCK) == (x, y, 48, 48)


def test_image(level) -> None:
    _select(level, BLOCK)
    _pick(level, "entity:1:sprite", 1)
    assert level.model.sprite(BLOCK) is None
    _pick(level, "entity:1:sprite", 3)
    assert level.model.sprite(BLOCK) == "player"
    _pick(level, "entity:1:sprite", 0)
    assert "sprite" not in level.model.entity(BLOCK)


def test_player_panel(level) -> None:
    _select(level, PLAYER)
    assert "entity:-1:weight" in level.drive.rects
    assert not {"entity:-1:sprite", "entity:duplicate", "entity:delete", "entity:-1:type",
                "entity:-1:script"} & set(level.drive.rects)


def test_missing_type(level) -> None:
    level.model.level.data["entities"][BLOCK]["name"] = "ghost"
    _select(level, BLOCK)
    assert {"entity:1:type", "entity:delete"} <= set(level.drive.rects)
    assert "entity:1:width" not in level.drive.rects
    _pick(level, "entity:1:type", 0)
    assert level.model.entity(BLOCK)["name"] == level.types[1]


def test_advanced_is_read_only(level) -> None:
    _select(level, PATROL)
    before = level.model.level.data
    _click(level, "advanced")
    assert level.ui.state["advanced"] and level.model.level.data == before and not level.model.dirty


def test_click_on_a_problem_selects(level) -> None:
    level.model.move_entities({BLOCK: (-200, 100)})
    level.drive.click_on("tab:scenery")
    level.check_in = 0
    level.drive.frame()
    _click(level, "problems")
    row = next(i for i, p in enumerate(level.problems) if p.entity == BLOCK)
    _click(level, f"problem:{row}")
    assert level.tab == "entities" and level.tools.entities.chosen == [BLOCK]


def test_delete_key_in_a_field(level) -> None:
    _select(level, PATROL)
    level.drive.click_on("entity:2:width")
    level.drive.key(keys.DELETE)
    assert len(level.model.entities()) == 4


def test_field_left_by_choosing_another_entity(level) -> None:
    """What was typed goes to the entity it was typed for."""
    _select(level, PATROL)
    level.drive.click_on("entity:2:width")
    level.drive.type("96")
    level.drive.click(*level.drive.screen(*level.model.hitbox(BLOCK)[:2]))
    assert level.model.hitbox(PATROL)[2] == 96 and level.model.hitbox(BLOCK)[2] == 48
    assert level.tools.entities.chosen == [BLOCK]


# ----- Behaviour ----- #
SCRIPT = """# Tout essayer
args:
    a_x: int = 100  # Position X du but
    a_y: int = 200  # Position Y du but
    vite: bool = False  # Aller vite
    mot: str = bonjour  # Un mot
    zone: float  # Distance de vue
page:
    condition: True
    commands:
        move_to $a_x $a_y
        wait $zone
"""


def test_fields_by_type(level) -> None:
    level.model.storage.path("ai_script", "but").write_text(SCRIPT, encoding="utf-8")
    level.refresh_files()
    level.model.set_behaviour(PATROL, "but")
    _select(level, PATROL)
    _fill(level, "entity:2:arg:a_x", "150")
    _click(level, "entity:2:arg:vite")
    _fill(level, "entity:2:arg:mot", "salut")
    assert "zone" not in level.model.behaviour(PATROL)[1]
    _fill(level, "entity:2:arg:zone", "0")
    assert level.model.behaviour(PATROL) == (
        "but", {"a_x": 150, "a_y": 200, "vite": True, "mot": "salut", "zone": 0})


def test_choose_a_behaviour(level) -> None:
    _select(level, PATROL)
    _pick(level, "entity:2:script", 0)
    assert level.model.behaviour(PATROL)[0] is None and not _ids(level, ":arg:")
    _pick(level, "entity:2:script", [name for name, _ in behaviours(level)].index("patrol"))
    assert level.model.behaviour(PATROL)[0] == "patrol"
    level.model.set_arguments(PATROL, {"wait_time": 5.0})
    level.drive.frame()
    _click(level, "entity:2:script:reset")
    assert "AI" not in level.model.entity(PATROL)["overrides"]


def test_value_of_the_wrong_kind(level) -> None:
    level.model.set_arguments(PATROL, {"wait_time": "abc", "target1_x": None})
    _select(level, PATROL)
    _fill(level, "entity:2:arg:wait_time", "2")
    assert level.model.behaviour(PATROL)[1]["wait_time"] == 2 and not level.message


def test_pick_a_point_on_the_map(level) -> None:
    _select(level, PATROL)
    _click(level, "entity:2:point:target1_x")
    level.drive.click(*level.drive.screen(700, 300))
    args = level.model.behaviour(PATROL)[1]
    assert (args["target1_x"], args["target1_y"]) == (696, 312)
    assert level.tools.entities.chosen == [PATROL]
    _click(level, "entity:2:point:target1_x")
    level.drive.key(keys.ESCAPE)
    assert level.tools.entities.pointing is None and level.tools.entities.chosen == [PATROL]


def test_type_without_behaviour(level) -> None:
    before = level.model.storage.path("blueprint", "pushable_block").read_bytes()
    _select(level, BLOCK)
    _click(level, "entity:1:new_type")
    _name(level, "Bloc vivant")
    assert level.dialog is None and level.model.entity(BLOCK)["name"] == "Bloc vivant"
    assert "entity:1:script" in level.drive.rects and level.tools.entities.chosen == [BLOCK]
    assert level.model.storage.path("blueprint", "pushable_block").read_bytes() == before


# ----- Types ----- #
def test_click_on_a_type_shows_it(level) -> None:
    _select(level, BLOCK)
    _click(level, "type:TestAI")
    assert "type:TestAI:width" in level.drive.rects and level.tools.entities.chosen == []
    level.drive.click(*level.drive.screen(*level.model.hitbox(BLOCK)[:2]))
    level.drive.frame()
    assert "entity:1:width" in level.drive.rects and level.chosen_type is None


def test_type_change_reaches_its_entities(level) -> None:
    level.model.set_size(TALKER, 64, 64)
    _add(level)
    _, feet, *_ = level.model.hitbox(NEW)
    _click(level, "type:TestAI")
    _fill(level, "type:TestAI:width", "96")
    _fill(level, "type:TestAI:height", "96")
    sizes = [tuple(level._engine.get_component(level.level.entities[i].eid, "Hitbox").size)
             for i in (NEW, TALKER)]
    assert sizes == [(96, 96), (64, 64)]
    assert level.model.hitbox(NEW)[1] == feet - 24          # still standing at the same place
    level.model.undo()
    assert level.model.hitbox(NEW)[1:] == (feet, 96, 48)


def test_uses_are_shown(level) -> None:
    _click(level, "type:TestAI")
    assert level.uses == {"Tests": 2}
    level.model.add_entity("TestAI", 100, 100)
    level.check_in = 0
    level.drive.frame()
    assert level.uses == {"Tests": 3}


def test_rename_shown_name(level) -> None:
    _click(level, "type:TestAI")
    _fill(level, "type:TestAI:label", "Garde")
    assert level.type_label("TestAI") == "Garde" and level.model.dirty
    _fill(level, "type:TestAI:label", " ")
    assert level.type_label("TestAI") == "TestAI"


def test_capabilities(level) -> None:
    _click(level, "type:TestAI")
    _click(level, "type:TestAI:can:walk")
    level.check_in = 0
    level.drive.frame()
    assert any(p.blocking and "se deplace" in p.message for p in level.problems)


def test_new_type(level) -> None:
    _click(level, "type:TestAI")
    _click(level, "type:TestAI:copy")
    _name(level, "idle")
    assert level.dialog is not None and level.dialog.error
    level.drive.click_on("name")
    _name(level, "Garde")
    assert level.dialog is None and level.chosen_type == "Garde" and "Garde" in level.types


def test_delete_unused_type(level) -> None:
    _click(level, "type:TestAI")
    _click(level, "type:TestAI:delete")
    assert level.dialog is None                     # used: the button is grey
    _click(level, "type:idle")
    _click(level, "type:idle:delete")
    _click(level, "dialog:0")
    assert "idle" not in level.types and level.chosen_type is None
    assert not level.model.storage.exists("blueprint", "idle")


def test_player_type(level) -> None:
    _click(level, "type:player")
    assert "type:player:weight" in level.drive.rects
    assert not {"type:player:delete", "type:player:can:behaviour", "type:player:sprite",
                "type:player:script"} & set(level.drive.rects)


def test_type_undone_or_gone(level) -> None:
    """Another level is opened, or a type vanishes, while a type is shown."""
    _click(level, "type:idle")
    level.model.storage.path("blueprint", "idle").unlink()
    level.open_level("Tuto-1")
    level.drive.frame(2)
    assert not level.message and "use_view" in level.drive.rects


def test_play_uses_the_type_not_saved(level) -> None:
    _add(level)
    level.model.set_type_values("TestAI", {"Hitbox": {"width": 40}}, "")
    level.open_tab("scenery")
    assert level.play.start(), [p.message for p in level.problems if p.blocking]
    while level.play.session is None or level.play.session.level is None:
        level.drive.frame()
    session = level.play.session
    eid = session.level.entities[NEW].eid
    assert session.engine.get_component(eid, "Hitbox").size[0] == 40


def test_map_stays_visible_under_the_points(level) -> None:
    """The names of the points are drawn over the map, only where they fit."""
    level.viewport.zoom = 1
    level.viewport.center_on(480, 400)
    level.drive.move(5, 5)
    before = level.drive.image().astype(int)
    _select(level, PATROL)
    after = level.drive.image().astype(int)
    view = level.viewport.rect
    changed = abs(after - before)[view.y:view.bottom, view.x:view.right].max(axis=2) > 8
    assert before[view.y:view.bottom, view.x:view.right].max() > 100
    assert 0 < changed.mean() < 0.1
    x, y = (round(n) for n in level.drive.screen(552, 408))
    assert changed[y - view.y, x - view.x]


# ----- Found by the review ----- #
def test_problem_of_an_entity_gone(level) -> None:
    level.model.move_entities({TALKER: (-200, 100)})
    level.check_in = 0
    level.drive.frame()
    problem = next(p for p in level.problems if p.entity == TALKER)
    level.model.remove_entities([BLOCK])
    level.show_problem(problem)
    level.drive.frame(4)
    assert level.tools.entities.chosen == [] and not level.failed and not level.message


def test_failing_panel_does_not_close_the_editor(level, monkeypatch) -> None:
    def broken(*args) -> None:
        raise RuntimeError("casse")

    monkeypatch.setattr("editor.app.entity_panel", broken)
    _select(level, BLOCK)
    level.drive.frame(5)
    assert not level.failed and level.message and level.tools.entities.chosen == []


def test_new_type_has_a_name_of_its_own(level) -> None:
    level.ask_new_type("pushable_block")
    assert level.dialog.name == f"{level.type_label('pushable_block')} 2"


def test_type_edited_by_hand_is_drawn_after_reopening(level) -> None:
    _add(level)
    level.save()
    path = level.model.storage.path("blueprint", "TestAI")
    path.write_text(path.read_text(encoding="utf-8").replace('"width": 48', '"width": 200'), encoding="utf-8")
    level.open_level("Tests")
    level.drive.frame()
    assert level._engine.get_component(level.level.entities[NEW].eid, "Hitbox").size[0] == 200


def test_type_deleted_then_created_again(level) -> None:
    level.model.create_type("TestAI", "B")
    level.model.add_entity("B", 216, 280)
    level.model.remove_entities([NEW])
    level.model.delete_type("B")
    level.model.create_type("idle", "B")
    level.model.add_entity("B", 216, 280)
    assert level._engine.get_component(level.level.entities[NEW].eid, "Hitbox").size[1] == 96


def test_save_and_play_from_a_field(level) -> None:
    """What is being typed is kept, then saved or played."""
    _select(level, PATROL)
    level.drive.click_on("entity:2:width")
    level.drive.type("96")
    level.drive.ctrl("s")
    level.drive.frame()
    assert level.model.hitbox(PATROL)[2] == 96 and not level.model.dirty
    level.drive.click_on("entity:2:width")
    level.drive.type("48")
    level.drive.key(keys.F5)
    level.drive.frame()
    assert level.model.hitbox(PATROL)[2] == 48 and level.mode == "play"


def test_name_of_a_point_does_not_hide_the_next_one(level) -> None:
    level.viewport.zoom = 1
    level.viewport.center_on(480, 400)
    _select(level, PATROL)
    level.drive.move(5, 5)
    image, (x, y) = level.drive.image().astype(int), (round(n) for n in level.drive.screen(552, 408))
    assert image[y, x][0] > 90              # its handle, not the dark label of the other point


def test_boxes_change_the_flags(level) -> None:
    def flags() -> int:
        return level.model.value(NEW, "Properties")["flags"]

    _add(level)
    assert flags() == 0
    for box, expected in (("ghost", 1), ("float", 3), ("ghost", 2)):
        _click(level, f"entity:4:{box}")
        assert flags() == expected
    level.drive.ctrl("z")
    assert flags() == 3
    level.drive.ctrl("z")
    level.drive.ctrl("z")
    assert flags() == 0 and "Properties" not in level.model.entity(NEW)["overrides"]
    level.select_type("TestAI")
    level.drive.frame(2)
    _click(level, "type:TestAI:float")
    assert flags() == 2


def test_an_entity_without_image_keeps_a_frame(level) -> None:
    _add(level)
    level.model.set_sprite(NEW, None)
    level.tools.entities.chosen = []
    level.drive.frame(2)
    box = level.model.hitbox(NEW)
    x, y = map(round, level.drive.screen(box[0], box[1]))
    before = level.drive.image()
    level.model.remove_entities([NEW])
    level.drive.frame()
    assert (before[y, x] != level.drive.image()[y, x]).any()
    level.drive.ctrl("z")
    level.drive.frame()
    level.drive.click(x, y)
    assert level.tools.entities.chosen == [NEW]


def test_the_looks_of_the_images_of_the_script_are_offered(level) -> None:
    root = level.model.storage.root
    path = config.SPRITES_FOLDER
    for file in (Path(__file__).parents[1] / path).glob("cle.*"):
        shutil.copy(file, root / path / file.name)
    level.model.create_text("ai_script", "essai", "args:\n    aspect: look  # Aspect\n\npage:\n    condition: True\n"
                            "    commands:\n        show_image cle\n        show_look $aspect\n")
    level.refresh_files()
    level.model.set_behaviour(PATROL, "essai")
    _select(level, PATROL)
    _pick(level, "entity:2:arg:aspect", 0)
    assert level.model.behaviour(PATROL)[1]["aspect"] in ("rouge", "bleu", "vert", "jaune")
