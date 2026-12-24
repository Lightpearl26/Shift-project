# -*- coding: utf-8 -*-

"""
tests.test_editor_block_settings
___________________________________________________________________________________________________
Description:
    Values, conditions and settings of the blocks, changed in the panel on the right.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
from game_libs.ecs_core.ai.vocabulary import CONDITIONS

# import editor
from editor.blocks import read, write
from editor.sentences import situation_text

from .test_editor_block_panels import lines, opened, script             # noqa: F401 (opened: fixture)
from .test_editor_entity_panels import _click, _fill, _name, _pick

pytestmark = pytest.mark.gpu
OFFERED = [phrase for phrase in CONDITIONS if phrase.offered]


def phrase(text: str) -> int:
    """Line of a condition in the list."""
    return next(i for i, p in enumerate(OFFERED) if p.text.startswith(text))


def choose(app, *path) -> str:
    """Choose a block; returns the beginning of the ids of its fields."""
    app.blocks.path = path
    app.drive.frame(2)
    return "block:" + ".".join(map(str, path))


# ----- Fields ----- #
@pytest.mark.parametrize("line, field, text, after", [
    ("wait 1.0", "duration", "2,5", "wait 2.5"), ("move_left 48", "distance", "96", "move_left 96"),
    ("move_to 1 2", "target:y", "-7", "move_to 1 -7"), ("move_to", "target:target", "50", "move_to 50 0"),
    ("set_variable a 3", "value:number", "4", "set_variable a 4"),
    ("set_variable a oui", "value:word", "non", "set_variable a non")])
def test_typed_values(opened, line, field, text, after) -> None:           # noqa: F811
    app = opened(line)
    key = choose(app, 0, 0)
    _fill(app, f"{key}:{field}", text)
    assert lines(app) == [after] and app.blocks.path == (0, 0)
    app.drive.frame()
    app.drive.ctrl("z")
    assert lines(app) == [line] and app.blocks.path == (0, 0)


@pytest.mark.parametrize("line, field, row, after", [
    ("dialog", "name", 1, "dialog Main"), ("set_variable a True", "value", 1, "set_variable a False"),
    ("set_variable a True", "value", 2, "set_variable a 0"),
    ("change_state ON_GROUND add", "value", 1, "change_state ON_GROUND remove"),
    ("change_state ON_GROUND add", "flag", 1, "change_state WALL_STICKING add")])
def test_chosen_values(opened, line, field, row, after) -> None:           # noqa: F811
    app = opened(line)
    _pick(app, f"{choose(app, 0, 0)}:{field}", row)
    assert lines(app) == [after]


def test_the_block_offers_the_scenes(opened) -> None:      # noqa: F811
    app = opened("cinematic")
    app.cinematics = ["evasion", "retour"]
    _pick(app, f"{choose(app, 0, 0)}:name", 1)
    assert lines(app) == ["cinematic retour"]


def test_sound(opened) -> None:                             # noqa: F811
    app = opened("play_sound")
    app.sounds["se"] = ["JUMP", "autre"]
    _pick(app, f"{choose(app, 0, 0)}:name", 1)
    assert lines(app) == ["play_sound autre"]


def test_action_of_a_jump(opened) -> None:                  # noqa: F811
    app = opened("idle", "wait 1.0", "jump_to 0")
    _pick(app, f"{choose(app, 0, 2)}:commandline", 1)
    assert lines(app)[-1] == "jump_to 1"
    app.blocks.path = (0, 0)
    app.blocks.remove()
    assert lines(app)[-1] == "jump_to 0"


def test_new_variable(opened) -> None:                      # noqa: F811
    app = opened("set_variable a 1", "set_variable b 1")
    key = choose(app, 0, 1)
    _pick(app, f"{key}:name", 0)
    assert lines(app)[1] == "set_variable a 1"
    _pick(app, f"{key}:name", 1)
    _name(app, "deux mots")
    assert "espace" in app.dialog.error
    app.drive.click_on("name")
    _name(app, "vu")
    assert lines(app)[1] == "set_variable vu 1" and app.dialog is None


def test_refused_value(opened) -> None:                     # noqa: F811
    app = opened("set_variable a oui")
    _fill(app, f"{choose(app, 0, 0)}:value:word", "La fin")
    assert app.message_error and "La fin" in app.message and lines(app) == ["set_variable a oui"]


def test_pick_a_point(opened) -> None:                      # noqa: F811
    app = opened("move_to")
    key = choose(app, 0, 0)
    _click(app, f"{key}:target:pick")
    assert not app.blocks.shown
    app.drive.frame()
    app.drive.click(*app.drive.screen(700, 300))
    app.drive.frame()
    assert app.blocks.shown and lines(app) == ["move_to 696 312"] and app.tools.entities.chosen == [2]
    _click(app, f"{key}:target:pick")
    app.drive.key(keys.ESCAPE)
    assert app.blocks.shown and app.blocks.path == (0, 0) and lines(app) == ["move_to 696 312"]


def test_note(opened) -> None:                              # noqa: F811
    app = opened("idle")
    _click(app, f"{choose(app, 0, 0)}:note")
    app.drive.type("un")
    app.drive.key(keys.ENTER)
    app.drive.type("# deux")
    app.drive.click_on("situation:0")
    app.drive.frame()
    assert lines(app) == ["# un", "# # deux", "idle"] and app.blocks.path == (0,)
    assert app.blocks.script.situations[0].blocks[0].comment == "un\n# deux"


def test_save_and_play_while_typing(opened) -> None:        # noqa: F811
    app = opened("wait 1.0")
    key = choose(app, 0, 0)
    app.drive.click_on(f"{key}:duration")
    app.drive.type("7")
    app.drive.ctrl("s")
    app.drive.frame()
    assert "wait 7" in app.model.storage.path("ai_script", "essai").read_text(encoding="utf-8")
    app.drive.click_on(f"{key}:duration")
    app.drive.type("8")
    app.drive.key(keys.F5)
    app.drive.frame()
    assert app.mode == "play" and lines(app)[0].startswith("wait 8")
    app.play.stop()


# ----- Conditions ----- #
def test_condition(opened) -> None:                         # noqa: F811
    app = opened("if distance_to_player(<350):", "    idle")
    key = choose(app, 0, 0)
    _pick(app, f"{key}:if0", phrase("le joueur est a plus"))
    assert lines(app)[0] == "if distance_to_player(>350):"
    _fill(app, f"{key}:if0:distance", "100")
    _pick(app, f"{key}:if0", phrase("non"))
    assert lines(app)[0] == "if not(distance_to_player(>100)):"
    _fill(app, f"{key}:if1:distance", "60")
    assert lines(app)[0] == "if not(distance_to_player(>60)):"


def test_conditions_together(opened) -> None:               # noqa: F811
    app = opened("if line_of_sight():", "    idle")
    key = choose(app, 0, 0)
    _click(app, f"{key}:if0:add")
    assert lines(app)[0] == "if and(line_of_sight(), distance_to_player(<200)):"
    _pick(app, f"{key}:if0", phrase("au moins"))
    assert lines(app)[0].startswith("if or(")
    _click(app, f"{key}:if1:remove")
    assert lines(app)[0] == "if distance_to_player(<200):"


def test_nested_conditions_are_editable(opened) -> None:    # noqa: F811
    app = opened("if and(True, or(False, not(variable(a==1)))):", "    idle")
    key = choose(app, 0, 0)
    _pick(app, f"{key}:if5:value", 0)
    assert lines(app)[0] == "if and(True, or(False, not(variable(a==True)))):"


def test_condition_of_a_situation(opened) -> None:          # noqa: F811
    app = opened("idle")
    _pick(app, f"{choose(app, 0)}:if0", phrase("je touche"))
    assert "condition: collision_at(left)" in app.model.text("ai_script", "essai")


# ----- Settings ----- #
def test_value_becomes_a_setting(opened) -> None:           # noqa: F811
    app = opened("wait 1.5", "wait 3.0")
    key = choose(app, 0, 0)
    _click(app, f"{key}:duration:setting")
    _name(app, "Pause")
    assert lines(app) == ["wait $pause", "wait 3.0"]
    assert app.model.behaviour(2) == ("essai", {"pause": 1.5})
    key = choose(app, 0, 1)
    _click(app, f"{key}:duration:setting")
    _click(app, "choices:1")
    _click(app, "dialog:0")
    assert lines(app) == ["wait $pause", "wait $pause"] and app.dialog is None
    app.drive.frame()
    _click(app, f"{key}:duration:setting")
    assert lines(app) == ["wait $pause", "wait 1.5"]
    app.drive.click_on("blocks:close")
    app.drive.frame(2)
    assert "entity:2:arg:pause" in app.drive.rects


def test_settings_of_the_script(opened) -> None:            # noqa: F811
    app = opened(text="args:\n    a_x: int = 1  # Point X\n    a_y: int = 2  # Point Y\n    pause: float = 2.0  # Pause\n"
                      "    rien: str\n\n" + script("wait $pause", "move_to $a_x $a_y"))
    _fill(app, "arg:pause:value0", "4")
    assert "pause: float = 4.0  # Pause" in app.model.text("ai_script", "essai")
    _fill(app, "arg:a_x:value1", "30")
    _fill(app, "arg:a_x:label", "Maison")
    text = app.model.text("ai_script", "essai")
    assert "a_x: int = 1  # Maison X\n    a_y: int = 30  # Maison Y" in text
    app.drive.frame()
    _click(app, "arg:rien:remove")
    app.drive.frame()
    _click(app, "arg:pause:remove")
    assert lines(app)[0] == "wait 4.0" and "rien" not in app.model.text("ai_script", "essai")
    assert "script:delete" in app.drive.rects


# ----- Found by the review ----- #
def test_deleting_the_block_whose_point_is_being_chosen(opened) -> None:    # noqa: F811
    app = opened("move_to 1 2", "move_to 700 800")
    _click(app, f"{choose(app, 0, 0)}:target:pick")
    _click(app, "block:delete")
    assert app.blocks.picking is None and app.blocks.shown and lines(app) == ["move_to 700 800"]
    app.drive.click(*app.viewport.rect.center)
    app.drive.frame()
    assert lines(app) == ["move_to 700 800"]


def test_new_setting_ignores_values_left_by_an_old_one(opened) -> None:     # noqa: F811
    app = opened("wait 1.0")
    key = choose(app, 0, 0)
    _click(app, f"{key}:duration:setting")
    _name(app, "Pause")
    app.model.set_arguments(2, {"pause": 3.0})
    app.drive.frame()
    _click(app, f"{key}:duration:setting")
    assert lines(app) == ["wait 1.0"]
    _click(app, f"{key}:duration:setting")
    _name(app, "Pause")
    assert lines(app) == ["wait $pause_2"] and app.model.behaviour(2)[1]["pause_2"] == 1.0


def test_the_sentence_of_action(opened) -> None:            # noqa: F811
    app = opened("idle")
    key = choose(app, 0)
    _pick(app, f"{key}:if0", phrase("le joueur appuie sur Action"))
    text = app.model.text("ai_script", "essai")
    assert "condition: action_pressed(96)" in text and write(read(text)) == text
    assert situation_text(read(text), 0) == (
        "Quand le joueur appuie sur Action pres de moi, a moins de 96 px")


# ----- Images and signals ----- #
def test_an_image_is_chosen_in_the_list(opened) -> None:    # noqa: F811
    app = opened("show_image")
    app.sprites = ["cle", "porte"]
    key = choose(app, 0, 0)
    _pick(app, f"{key}:image", 1)
    assert lines(app) == ["show_image porte"]
    _click(app, f"{key}:image:setting")
    _name(app, "Son image")
    assert lines(app) == ["show_image $son_image"] and "son_image: image = porte" in app.model.text("ai_script", "essai")
    app.blocks.close()
    app.drive.frame(2)
    _pick(app, "entity:2:arg:son_image", 0)
    assert app.model.behaviour(2)[1]["son_image"] == "cle"


def test_known_signals_are_offered_and_a_new_one_typed(opened) -> None:     # noqa: F811
    app = opened(text="page:\n    condition: signal(b)\n    commands:\n        send_signal a\n        send_signal c\n")
    key = choose(app, 0, 0)
    _pick(app, f"{key}:name", 1)
    assert lines(app) == ["send_signal b", "send_signal c"]
    app.drive.frame()
    _pick(app, f"{key}:name", 2)                    # b, c, then a new one
    _name(app, "deux mots")
    assert "espace" in app.dialog.error             # a signal with a space is refused
    app.drive.click_on("name")
    _name(app, "")
    assert app.dialog is not None and app.dialog.error
    app.drive.click_on("name")
    _name(app, "ouvre")
    assert lines(app)[0] == "send_signal ouvre" and app.dialog is None
    _click(app, f"{key}:name:setting")
    _name(app, "Signal")
    app.blocks.close()
    app.drive.frame(2)
    _pick(app, "entity:2:arg:signal", 1)
    assert app.model.behaviour(2)[1]["signal"] == "c"


def test_a_signal_is_not_offered_in_an_if(opened) -> None:  # noqa: F811
    app = opened("if True:\n            idle")
    key = choose(app, 0, 0)
    _pick(app, f"{key}:if0", phrase("ma variable") - 1)
    assert "signal" not in app.model.text("ai_script", "essai")
    _click(app, f"{key}:if0")
    shown = len([one for one in OFFERED if one.name != "signal"])
    assert f"{key}:if0:list:{shown}" not in app.drive.rects


def test_a_number_drawn_is_offered_as_a_variable(opened) -> None:           # noqa: F811
    app = opened("set_random de 1 6", "set_variable b 1")
    _pick(app, f"{choose(app, 0, 1)}:name", 0)
    assert lines(app)[1] == "set_variable de 1"


# ----- Types ----- #
def test_a_type_is_chosen_in_the_list(opened) -> None:      # noqa: F811
    app = opened("launch")
    offered = [name for name in app.types if name not in ("player", "Acolyte")]
    key = choose(app, 0, 0)
    _pick(app, f"{key}:kind", offered.index("pushable_block"))
    _pick(app, f"{key}:direction", 1)
    assert lines(app) == ["launch pushable_block player"]
    for part, name in (("kind", "Son type"), ("direction", "Vers")):
        _click(app, f"{key}:{part}:setting")
        _name(app, name)
        app.drive.frame()
    text = app.model.text("ai_script", "essai")
    assert "son_type: type = pushable_block" in text and "vers: direction = player" in text
    app.blocks.close()
    app.drive.frame(2)
    _pick(app, "entity:2:arg:son_type", offered.index("TestAI"))
    _pick(app, "entity:2:arg:vers", 4)
    assert app.model.behaviour(2)[1] == {"son_type": "TestAI", "vers": "up"}
