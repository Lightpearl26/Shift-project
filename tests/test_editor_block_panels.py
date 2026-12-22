# -*- coding: utf-8 -*-

"""
tests.test_editor_block_panels
___________________________________________________________________________________________________
Description:
    The blocks of a behaviour in the editor: dropping, moving, keys, undo, playing.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from time import perf_counter

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
from game_libs.ecs_core.ai.vocabulary import COMMANDS

# import editor
from editor.block_panels import ROW, STEP

pytestmark = pytest.mark.gpu
HEAD = "page:\n    condition: True\n    commands:\n"
JUMP = next(i for i, phrase in enumerate(COMMANDS) if phrase.name == "jump")
WAIT = next(i for i, phrase in enumerate(COMMANDS) if phrase.name == "wait")


def script(*lines: str) -> str:
    return HEAD + "".join(f"        {line}\n" for line in lines)


@pytest.fixture
def opened(app):
    """opened(line, ...): the behaviour "essai", run by the entity 2, with its blocks shown."""
    app.open_level("Tests")
    app.dialog = None
    app.open_tab("entities")
    app.drive.frame(2)

    def run(*lines: str, text: str = ""):
        app.model.create_text("ai_script", "essai", text or script(*lines))
        app.refresh_files()
        app.model.set_behaviour(2, "essai")
        app.tools.entities.chosen = [2]
        app.open_script("essai")
        app.drive.frame(2)
        return app
    return run


def lines(app) -> list[str]:
    """Actions of the first situation, as written."""
    text = app.model.text("ai_script", "essai").split("commands:\n")[1].split("\n\npage:")[0]
    return [line[8:] for line in text.splitlines() if line]


def drag(app, id: str, x: float, y: float) -> None:
    app.drive.press(*app.drive.rects[id].center)
    app.drive.move(x - 20, y)
    app.drive.move(x, y)
    app.drive.release()
    app.drive.frame()


def below(app, id: str, depth: int = 0) -> tuple[float, float]:
    """Point just under a line, at an indent."""
    place = app.drive.rects[id]
    return place.x + 40 + depth * STEP, place.y + ROW + 2


# ----- Mouse ----- #
def test_drag_an_action_from_the_palette(opened) -> None:
    app = opened("idle", "if True:", "    idle")
    drag(app, f"add:{JUMP}", *below(app, "block:0.0"))
    assert lines(app) == ["idle", "jump", "if True:", "    idle"] and app.blocks.path == (0, 1)
    drag(app, f"add:{JUMP}", *below(app, "else:0.2", 1))
    assert lines(app)[-2:] == ["else:", "    jump"] and app.blocks.path == (0, 2, "otherwise", 0)
    drag(app, f"add:{WAIT}", *below(app, "block:0.2.otherwise.0", 0))
    assert lines(app)[-1] == "wait 1.0" and app.blocks.path == (0, 3)
    for _ in range(3):
        app.undo()
    assert lines(app) == ["idle", "if True:", "    idle"]


def test_drop_outside_changes_nothing(opened) -> None:
    app = opened("idle")
    drag(app, f"add:{JUMP}", app.viewport.rect.right + 100, 500)
    drag(app, "block:0.0", 100, 600)
    assert lines(app) == ["idle"]


def test_drag_a_block(opened) -> None:
    app = opened("wait 1.0", "if True:", "    jump", "idle")
    drag(app, "block:0.0", *below(app, "block:0.1.then.0", 1))
    assert lines(app) == ["if True:", "    jump", "    wait 1.0", "idle"]
    assert app.blocks.path == (0, 0, "then", 1)
    drag(app, "block:0.0", *below(app, "block:0.1"))
    assert lines(app) == ["idle", "if True:", "    jump", "    wait 1.0"]
    app.undo()
    app.drive.frame()
    assert lines(app) == ["if True:", "    jump", "    wait 1.0", "idle"]
    drag(app, "block:0.0", *below(app, "block:0.0.then.0", 1))          # into itself
    assert lines(app) == ["if True:", "    jump", "    wait 1.0", "idle"]


def test_click_adds_after_the_selection(opened) -> None:
    app = opened("idle", "wait 1.0")
    app.drive.click_on("block:0.0")
    app.drive.click_on(f"add:{JUMP}")
    assert lines(app) == ["idle", "jump", "wait 1.0"]
    app.blocks.path = None
    app.drive.move(*app.drive.rects[f"add:{JUMP}"].center)
    app.drive.scroll(-30)                       # the choices are at the end of the list
    app.drive.frame()
    app.drive.click_on("add:if")
    assert lines(app)[-1] == "if distance_to_player(<200):"


def test_dragging_near_the_border_scrolls(opened) -> None:
    app = opened(*["idle"] * 60)
    x, y = app.drive.rects["block:0.2"].center
    app.drive.press(x, y)
    app.drive.move(x, 500)
    app.drive.move(x, app.viewport.rect.bottom - 20)
    app.drive.frame(200)
    app.drive.release()
    app.drive.frame()
    assert app.blocks.path[1] > 40


# ----- Keys ----- #
def test_keys(opened) -> None:
    app = opened("idle", "wait 1.0")
    before = len(app.model.entities())
    app.drive.click_on("block:0.1")
    app.drive.ctrl("d")
    assert lines(app) == ["idle", "wait 1.0", "wait 1.0"] and app.blocks.path == (0, 2)
    app.drive.key(keys.DELETE)
    assert lines(app) == ["idle", "wait 1.0"] and app.blocks.path is None
    app.drive.click_on("block:0.0")
    app.drive.ctrl("x")
    app.drive.frame()
    app.drive.click_on("block:0.0")
    app.drive.ctrl("v")
    app.drive.ctrl("c")
    app.drive.ctrl("v")
    assert lines(app) == ["wait 1.0", "idle", "idle"]
    app.drive.key("b")                                      # no tool of the scenery
    assert app.tab == "entities"
    app.drive.key(keys.ESCAPE)
    assert app.blocks.path is None and app.blocks.shown
    app.drive.key(keys.ESCAPE)
    assert not app.blocks.shown
    assert len(app.model.entities()) == before and app.tools.entities.chosen == [2]


def test_copy_from_one_behaviour_to_another(opened) -> None:
    app = opened(text="args:\n    pause: float = 2.0  # Pause\n\n" + script("wait $pause"))
    app.drive.click_on("block:0.0")
    app.drive.ctrl("c")
    app.open_script("dialog_trigger")
    app.drive.frame(2)
    app.drive.ctrl("v")
    text = app.model.text("ai_script", "dialog_trigger")
    assert "wait $pause" in text and "pause: float = 2.0  # Pause" in text


def test_selection_after_undo(opened) -> None:
    app = opened("idle", "wait 1.0")
    app.drive.click_on("block:0.0")
    app.drive.click_on(f"add:{JUMP}")
    assert app.blocks.path == (0, 1)
    app.drive.ctrl("z")
    assert app.blocks.path is None                          # not the "wait" that took its place
    app.drive.frame()
    app.drive.click_on("block:0.1")
    app.drive.ctrl("y")
    assert app.blocks.path == (0, 2)


# ----- Situations ----- #
def test_situations(opened) -> None:
    app = opened("idle")
    app.ui.state["actions:scroll"] = 10000.0
    app.drive.frame()
    app.drive.click_on("add:situation")
    app.drive.frame()
    assert app.model.text("ai_script", "essai").index("distance") < app.model.text("ai_script", "essai").index("True")
    app.drive.click_on("situation:0:down")
    app.drive.frame()
    assert app.model.text("ai_script", "essai").index("distance") > app.model.text("ai_script", "essai").index("True")
    app.drive.click_on("situation:1")
    app.drive.key(keys.DELETE)
    app.drive.frame()
    app.drive.click_on("situation:0")
    app.drive.key(keys.DELETE)
    assert app.message == "Il faut au moins une situation." and lines(app) == ["idle"]


# ----- What cannot be shown as blocks ----- #
def test_unreadable_script_is_text(opened) -> None:
    text = "page:\n    condition: True\n    commands:\n        idle\nbonjour\n"
    app = opened(text=text)
    assert app.blocks.problem.line == 5 and app.blocks.script is None
    assert not {id for id in app.drive.rects if id.startswith(("add:", "block:", "blocks:text"))}
    app.drive.key(keys.DELETE)
    app.drive.ctrl("v")
    app.save()
    assert app.model.text("ai_script", "essai") == text


def test_unknown_command_is_a_plain_block(opened) -> None:
    app = opened("danser 4 5", "idle")
    app.drive.click_on("block:0.0")
    app.drive.frame()
    drag(app, "block:0.0", *below(app, "block:0.1"))
    assert lines(app) == ["idle", "danser 4 5"]


def test_see_the_text(opened) -> None:
    app = opened("idle")
    app.drive.click_on("blocks:text")
    app.drive.frame()
    assert "block:0.0" not in app.drive.rects
    app.drive.click_on("blocks:text")
    app.drive.frame()
    assert "block:0.0" in app.drive.rects


# ----- Around ----- #
def test_back_to_the_map(opened) -> None:
    app = opened("idle")
    view = app.viewport.x, app.viewport.y, app.viewport.zoom
    app.drive.click_on("blocks:close")
    app.drive.frame()
    assert (app.viewport.x, app.viewport.y, app.viewport.zoom) == view
    assert app.tab == "entities" and app.tools.entities.chosen == [2] and "entity:2:edit" in app.drive.rects


def test_play_from_the_blocks(opened) -> None:
    app = opened("wait 5.0")
    app.drive.key(keys.F5)
    assert app.mode == "play"
    app.drive.frame(3)
    app.play.stop()
    app.drive.frame(2)
    assert app.mode == "edit" and app.blocks.shown and "block:0.0" in app.drive.rects


def test_level_opened_closes_the_blocks(opened) -> None:
    app = opened("idle")
    app.model.save()
    app.open_level("Caves")
    assert app.blocks.name is None


def test_deleted_behaviour(opened) -> None:
    app = opened("idle")
    assert app.blocks.users == {"Tests": 1}
    app.model.set_behaviour(2, None)
    app.check_in = 0
    app.drive.frame(2)
    app.drive.click_on("script:delete")
    app.drive.frame()
    app.drive.click_on("dialog:0")
    app.drive.frame()
    assert app.blocks.name is None and "essai" not in app.scripts


def test_large_script(opened) -> None:
    app = opened(*["wait 1.0", "if line_of_sight():", "    jump"] * 70)
    times = []
    for _ in range(40):
        start = perf_counter()
        app.drive.frame()
        times.append(perf_counter() - start)
    assert sorted(times)[20] < 0.016, f"budget: {sorted(times)[20] * 1000:.1f} ms"


# ----- Files changed by another program ----- #
def test_behaviour_changed_outside(opened) -> None:
    app = opened("wait 1.0")
    app.save()
    path = app.model.storage.path("ai_script", "essai")
    app.model.documents.pop(("ai_script", "essai"), None)
    app.open_script("essai")
    app.drive.frame()
    path.write_text(script("wait 1.0", "jump"), encoding="utf-8")
    app.blocks.add(WAIT)
    assert app.message_error and "en dehors de l'editeur" in app.message
    assert lines(app) == ["wait 1.0", "jump"] and [b.cmd for b in app.blocks.script.situations[0].blocks][-1] == "jump"
    app.blocks.add(WAIT)
    app.save()
    assert path.read_text(encoding="utf-8").count("jump") == 1 and lines(app)[-1] == "wait 1.0"


def test_behaviour_deleted_outside(opened) -> None:
    app = opened("wait 1.0")
    app.model.storage.path("ai_script", "essai").unlink()
    app.blocks.add(WAIT)
    assert app.blocks.name is None and "introuvable" in app.message
