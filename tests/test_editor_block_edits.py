# -*- coding: utf-8 -*-

"""
tests.test_editor_block_edits
___________________________________________________________________________________________________
Description:
    Moving, copying and setting blocks, the jumps following their target.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.ecs_core.ai.components import decode_ai_script_dict, parse_ai_script
from game_libs.ecs_core.ai.vocabulary import COMMANDS, CONDITIONS, phrase_of

# import editor
from editor import block_edits as edits
from editor.blocks import Block, Unwritable, read, write
from editor.scripts import needs, points, settings

HEAD = "page:\n    condition: True\n    commands:\n"


def script(*lines: str):
    return read(HEAD + "".join(f"        {line}\n" for line in lines))


def lines(found, page: int = 0) -> list[str]:
    """Actions of a situation, as written."""
    text = write(found).split("commands:\n")[page + 1].split("\n\npage:")[0]
    return [line[8:] for line in text.splitlines() if line]


def test_at() -> None:
    found = script("if True:", "    jump", "else:", "    idle", "wait 1.0")
    assert edits.at(found, (0, 0, "then", 0)).cmd == "jump"
    assert edits.at(found, (0, 0, "otherwise", 0)).cmd == "idle"
    assert edits.at(found, (0,)) is found.situations[0]
    for path in ((1,), (0, 2), (0, 0, "then", 1), (0, 1, "then", 0), (0, 0, "then", 0, "then", 0), (0, -1)):
        assert edits.at(found, path) is None


def test_move_into_a_branch() -> None:
    found = script("if True:", "    jump", "wait 1.0")
    assert edits.move(found, (0, 1), (0, 0, "otherwise", 0)) == (0, 0, "otherwise", 0)
    assert lines(found) == ["if True:", "    jump", "else:", "    wait 1.0"]


def test_move_into_a_branch_below() -> None:
    found = script("wait 1.0", "if True:", "    jump")
    assert edits.move(found, (0, 0), (0, 1, "then", 1)) == (0, 0, "then", 1)
    assert lines(found) == ["if True:", "    jump", "    wait 1.0"]


def test_move_down_in_the_same_list() -> None:
    found = script("idle", "jump", "wait 1.0")
    assert edits.move(found, (0, 0), (0, 2)) == (0, 1)
    assert lines(found) == ["jump", "idle", "wait 1.0"]


def test_cannot_go_into_itself() -> None:
    found = script("if True:", "    jump")
    assert edits.move(found, (0, 0), (0, 0, "then", 0)) is None
    assert lines(found) == ["if True:", "    jump"]


def test_jump_follows_its_block() -> None:
    found = script("wait 1.0", "idle", "jump_to 1")
    edits.move(found, (0, 1), (0, 0))
    assert lines(found)[-1] == "jump_to 0"
    edits.insert(found, (0, 0), [Block("jump")])
    assert lines(found)[-1] == "jump_to 1"


@pytest.mark.parametrize("removed, after", [(1, "jump_to 1"), (2, "jump_to 0")])
def test_removed_jump_target(removed, after) -> None:
    found = script("idle", "wait 1.0", "wait 2.0", "if True:", f"    jump_to {removed}")
    if removed == 2:                    # nothing after it: the target is the last one
        edits.move(found, (0, 3), (0, 0))
        after = "jump_to 0"
        edits.remove(found, (0, 3))
    else:
        edits.remove(found, (0, 1))
    assert after in write(found)


def test_target_moved_into_a_branch() -> None:
    found = script("if True:", "    idle", "wait 1.0", "jump", "jump_to 1")
    edits.move(found, (0, 1), (0, 0, "then", 0))
    assert lines(found)[-2:] == ["jump", "jump_to 1"]


def test_jump_goes_to_another_situation() -> None:
    text = write(script("idle", "wait 1.0", "jump_to 1"))
    found = read(text + "\n" + HEAD + "        idle\n        idle\n")
    edits.move(found, (0, 2), (1, 2))
    assert lines(found, 1) == ["idle", "idle", "jump_to 0"]


def test_jump_out_of_the_page_stays_a_restart() -> None:
    found = script("idle", "jump_to 3")
    edits.insert(found, (0, 1), [Block("idle"), Block("idle")])
    assert lines(found)[-1] == "jump_to 0"


def test_copy_with_inner_blocks() -> None:
    found = script("idle", "if True:", "    wait 1.0", "    jump_to 0")
    block = found.situations[0].blocks[1]
    other = edits.copy(block)
    assert edits.insert(found, (0, 2), [other]) == (0, 2)
    other.then[0].params["duration"] = 5.0
    assert lines(found) == ["idle", "if True:", "    wait 1.0", "    jump_to 0", "if True:", "    wait 5.0",
                            "    jump_to 0"]


def test_copy_of_a_situation_keeps_its_own_jumps() -> None:
    found = script("idle", "wait 1.0", "jump_to 1")
    edits.insert(found, (1,), [edits.copy(found.situations[0])])
    edits.insert(found, (1, 0), [Block("jump")])
    assert lines(found)[-1] == "jump_to 1" and lines(found, 1)[-1] == "jump_to 2"


def test_situations() -> None:
    found = script("idle")
    assert edits.add_situation(found, 0) == (0,)
    assert "condition: distance_to_player(<200)" in write(found)
    edits.move(found, (0,), (2,))
    assert [s.condition.type for s in found.situations] == ["True", "distance_to_player"]
    edits.remove(found, (0,))
    with pytest.raises(Unwritable):
        edits.remove(found, (0,))


@pytest.mark.parametrize("phrase", COMMANDS, ids=lambda p: p.text)
def test_new_blocks_can_be_written(phrase) -> None:
    found = script("idle")
    block = edits.new_block(phrase)
    edits.insert(found, (0, 1), [block])
    again = read(write(found)).situations[0].blocks[1]
    assert phrase_of(again.cmd, again.params, COMMANDS) in (phrase, None) or phrase.name == "move_to"


@pytest.mark.parametrize("phrase", CONDITIONS, ids=lambda p: p.text)
def test_new_conditions_can_be_written(phrase) -> None:
    found = script("idle")
    found.situations[0].condition = edits.new_condition(phrase)
    again = read(write(found)).situations[0].condition
    assert phrase_of(again.type, again.params, CONDITIONS) == phrase


# ----- Settings ----- #
def same_game(before: str, after: str) -> bool:
    """Run without values of its own, the script does the same thing."""
    return decode_ai_script_dict(parse_ai_script(before)) == decode_ai_script_dict(parse_ai_script(after))


def test_value_becomes_a_setting() -> None:
    found = script("wait 1.0", "wait 1.0")
    before = write(found)
    edits.make_setting(found, edits.at(found, (0, 0)), ("duration",), "Dur\u00e9e d'attente")
    assert "    duree_d_attente: float = 1.0  # Dur\u00e9e d'attente\n" in write(found)
    assert lines(found) == ["wait $duree_d_attente", "wait 1.0"]
    assert same_game(before, write(found))
    edits.make_setting(found, edits.at(found, (0, 1)), ("duration",), "Dur\u00e9e d'attente")
    assert lines(found)[1] == "wait $duree_d_attente_2"


def test_point_becomes_two_settings() -> None:
    found = script("move_to 10 -20")
    before = write(found)
    edits.make_setting(found, edits.at(found, (0, 0)), ("target", "y"), "Point A")
    assert points(write(found)) == [("point_a_x", "point_a_y", "Point A")]
    assert [(s.type, s.default) for s in settings(write(found))] == [("int", 10), ("int", -20)]
    assert same_game(before, write(found))


@pytest.mark.parametrize("line, name, kind, default", [
    ("dialog Lorem", "name", "dialog", "Lorem"), ("dialog", "name", "dialog", None),
    ("play_sound JUMP", "name", "sound", "JUMP"), ("set_variable a True", "value", "bool", "True"),
    ("set_variable a 5", "value", "int", "5"), ("set_variable a oui", "value", "str", "oui")])
def test_type_of_a_setting(line, name, kind, default) -> None:
    found = script(line)
    edits.make_setting(found, edits.at(found, (0, 0)), (name,), "???")
    arg, = found.args
    assert (arg.name, arg.type, arg.default) == ("reglage", kind, default)
    if default:
        assert same_game(HEAD + f"        {line}\n", write(found))


def test_condition_value_becomes_a_setting() -> None:
    found = script("if distance_to_player(<200):", "    idle")
    condition = edits.at(found, (0, 0)).condition
    edits.make_setting(found, condition, ("distance",), "Portee")
    assert lines(found)[0] == "if distance_to_player(<$portee):"


def test_fix_setting() -> None:
    text = ("args:\n    a: float = 2  # A\n    b: dialog  # B\n    c: int = 1\n\n" + HEAD
            + "        wait $a\n        if distance_to_player(<$a):\n            dialog $b\n")
    found = read(text)
    assert edits.uses(found, "a") == 2 and edits.uses(found, "c") == 0
    edits.fix_setting(found, "a")
    edits.fix_setting(found, "c")
    assert lines(found)[:2] == ["wait 2.0", "if distance_to_player(<2.0):"]
    with pytest.raises(Unwritable):
        edits.fix_setting(found, "b")
    assert [arg.name for arg in found.args] == ["b"]
    found = read("args:\n    a: int = 2\n\n" + HEAD + "        teleport 1 $a\n")
    assert edits.uses(found, "a") == 1
    edits.fix_setting(found, "a")
    assert lines(found) == ["teleport 1 2"]


def test_variables() -> None:
    found = script("set_variable b 1", "if variable(a==1):", "    set_variable b 2",
                   "if variable(move_failed==True):", "    idle")
    assert edits.variables(found) == ["b", "a"]


@pytest.mark.parametrize("line, kind, values", [("move_to 100.5 20", "float", (100.5, 20)),
                                                ("move_to 100.0 20", "int", (100, 20)),
                                                ("move_to 100 20", "int", (100, 20))])
def test_point_with_decimals_becomes_a_setting(line, kind, values) -> None:
    found = read(f"page:\n    condition: True\n    commands:\n        {line}\n")
    edits.make_setting(found, edits.at(found, (0, 0)), ("target", "y"), "Point A")
    text = write(found)
    assert [arg.type for arg in found.args] == [kind, kind]
    assert [setting.default for setting in settings(text)] == list(values)
    needs(text, {})
