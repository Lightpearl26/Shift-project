# -*- coding: utf-8 -*-

"""
tests.test_editor_sentences
___________________________________________________________________________________________________
Description:
    Blocks as sentences and lines, and the edits made to values and conditions.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.ecs_core.ai.vocabulary import CONDITIONS

# import editor
from editor import block_edits as edits
from editor.blocks import Block, Unwritable, condition_text, read, write
from editor.sentences import block_text, condition_words, follow, plain, rows, slot_near

HEAD = "page:\n    condition: True\n    commands:\n"
ARGS = ("args:\n    pause: float = 1.0  # Pause\n    a_x: int  # Point A X\n    a_y: int  # Point A Y\n"
        "    qui: dialog  # Dialogue\n\n")


def script(*lines: str, args: str = ""):
    return read(args + HEAD + "".join(f"        {line}\n" for line in lines))


@pytest.mark.parametrize("line, text", [
    ("wait 1.0", "Attendre 1 s"), ("wait 0.25", "Attendre 0,25 s"), ("wait $pause", "Attendre « Pause »"),
    ("move_to player", "Aller vers le joueur"), ("move_to 552 -8", "Aller a 552, -8"),
    ("move_to $a_x $a_y", "Aller a « Point A »"), ("move_to", "Aller a …"),
    ("dialog", "Dire … et attendre la fin"), ("dialog $qui", "Dire « Dialogue » et attendre la fin"),
    ("dialog Main", "Dire Main et attendre la fin"), ("set_variable vu True", "Retenir vu = oui"),
    ("set_variable n 2", "Retenir n = 2"), ("change_state ON_GROUND remove", "Retirer l'etat ON_GROUND"),
    ("danser 4 5", "danser 4 5"), ("jump_to 0", "Reprendre a l'action 1")])
def test_sentence(line, text) -> None:
    found = script(line, args=ARGS)
    assert block_text(found.situations[0].blocks[0], found.args) == text


@pytest.mark.parametrize("condition, text", [
    ("True", "toujours"), ("distance_to_player(<200)", "le joueur est a moins de 200 px"),
    ("distance_to_player(<=200)", "la distance du joueur est au plus 200 px"),
    ("variable(move_failed==True)", "je n'ai pas pu arriver"), ("variable(vu, !=, 3)", "ma variable vu est different de 3"),
    ("not(line_of_sight())", "pas (je vois le joueur)"), ("collision_at(left)", "je touche un mur a gauche"),
    ("and(line_of_sight(), or(True, False))", "je vois le joueur et (toujours ou jamais)"),
    ("foo(1, b)", "foo(1, b)")])
def test_condition(condition, text) -> None:
    found = script(f"if {condition}:", "    idle")
    block = found.situations[0].blocks[0]
    assert condition_words(block.condition, found.args) == text
    assert block_text(block, found.args) == f"Si {text}"


def test_rows() -> None:
    text = HEAD.replace("page:", "# note\npage:") + (
        "        # deux\n        # lignes\n        wait 1.0\n        if True:\n            idle\n"
        "\npage:\n    condition: True\n    commands:\n")
    found = [(r.kind, r.path, r.depth, r.slots) for r in rows(read("# T\n\n" + text))]
    assert found == [
        ("note", (0,), 0, ()), ("situation", (0,), 0, ((0, 0),)),
        ("note", (0, 0), 0, ()), ("block", (0, 0), 0, ((0, 1),)),
        ("block", (0, 1), 0, ((0, 1, "then", 0),)),
        ("block", (0, 1, "then", 0), 1, ((0, 1, "then", 1),)),
        ("else", (0, 1), 0, ((0, 1, "otherwise", 0), (0, 2))),
        ("situation", (1,), 0, ((1, 0),)), ("empty", (1,), 0, ((1, 0),))]


def test_slot_follows_the_mouse() -> None:
    found = rows(script("if True:", "    if True:", "        idle"))
    last = found[-1]
    assert last.slots == ((0, 0, "otherwise", 0), (0, 1))
    assert slot_near(last, -5) == (0, 1) and slot_near(last, 3) == (0, 0, "otherwise", 0)
    inner = found[-2]
    assert inner.slots == ((0, 0, "then", 0, "otherwise", 0), (0, 0, "then", 1))
    assert slot_near(inner, 2) == (0, 0, "then", 0, "otherwise", 0) and slot_near(inner, 1) == (0, 0, "then", 1)


def test_plain_phrases() -> None:
    assert plain("Attendre {duration}") == "Attendre …"
    assert plain("non :") == "non :"


# ----- The block chosen, after an undo ----- #
@pytest.mark.parametrize("before, path, after, expected", [
    (["wait 1.0", "idle"], (0, 0), ["wait 2.0", "idle"], (0, 0)),           # a value
    (["wait 1.0", "wait 2.0"], (0, 0), ["wait 2.0", "wait 1.0"], (0, 1)),   # moved
    (["idle", "wait 1.0"], (0, 1), ["wait 1.0"], (0, 0)),                   # one before it is gone
    (["idle", "wait 1.0"], (0, 1), ["idle"], None),                         # gone
    (["idle", "wait 1.0"], (0, 0), ["jump", "idle", "wait 1.0"], (0, 1)),
    (["jump", "idle"], (0, 1), ["idle", "jump", "idle"], None),             # which one?
    (["if True:", "    idle"], (0, 0), ["if True:", "    jump"], (0, 0))])
def test_follow(before, path, after, expected) -> None:
    assert follow(script(*before), script(*after), path) == expected


# ----- Values ----- #
def test_setting_used_again_then_left() -> None:
    found = script("wait $pause", "wait 3.0", args=ARGS)
    first, second = found.situations[0].blocks
    assert edits.offered_settings(found, second, ("duration",)) == [("Pause", ("pause",))]
    edits.use_setting(second, ("duration",), ("pause",))
    edits.use_value(found, first, ("duration",))
    assert first.params == {"duration": 1.0} and "pause" in [arg.name for arg in found.args]
    edits.use_value(found, second, ("duration",))
    assert "pause" not in [arg.name for arg in found.args]


def test_point_setting_used_again() -> None:
    found = script("move_to 1 2", "move_to $a_x $a_y", args=ARGS)
    first, second = found.situations[0].blocks
    assert edits.offered_settings(found, first, ("target", "y")) == [("Point A", ("a_x", "a_y"))]
    with pytest.raises(Unwritable, match="Point A"):
        edits.use_value(found, second, ("target", "y"))
    assert second.params == {"target": "$a_x", "y": "$a_y"}


def test_number_settings_do_not_offer_points() -> None:
    found = script("wait 1.0", args=ARGS)
    assert edits.offered_settings(found, found.situations[0].blocks[0], ("duration",)) == [("Pause", ("pause",))]


def test_paste_brings_the_settings() -> None:
    source, found = script("wait $pause", "jump_to 0", args=ARGS), script("idle", "jump")
    items = [edits.copy(block) for block in source.situations[0].blocks]
    assert edits.paste(found, (0, 2), items, source.args) == (0, 2)
    text = write(found)
    assert "    pause: float = 1.0  # Pause\n" in text and "Point" not in text
    assert text.endswith("idle\n        jump\n        wait $pause\n        jump_to 0\n")


def test_jump_pasted_beside_goes_to_the_same_action() -> None:
    found = script("idle", "wait 1.0", "jump_to 1")
    copied = edits.copy(script("idle", "wait 1.0", "jump_to 1").situations[0].blocks[2])
    edits.paste(found, (0, 3), [copied], [])
    assert write(found).endswith("jump_to 1\n        jump_to 1\n")


# ----- Conditions ----- #
def _phrase(text: str):
    return next(p for p in CONDITIONS if p.text.startswith(text))


def test_phrase_changed() -> None:
    condition = script("if distance_to_player(<350):", "    idle").situations[0].blocks[0].condition
    edits.change_phrase(condition, _phrase("le joueur est a plus"))
    assert condition_text(condition) == "distance_to_player(>350)"
    edits.change_phrase(condition, _phrase("non"))
    assert condition_text(condition) == "not(distance_to_player(>350))"
    edits.change_phrase(condition, _phrase("toutes"))
    assert condition_text(condition) == "and(distance_to_player(>350), distance_to_player(<200))"
    edits.change_phrase(condition, _phrase("au moins une"))
    assert condition_text(condition).startswith("or(distance_to_player(>350), ")
    edits.change_phrase(condition, _phrase("je vois"))
    assert condition_text(condition) == "line_of_sight()"


def test_conditions_added_and_removed() -> None:
    condition = script("if line_of_sight():", "    idle").situations[0].blocks[0].condition
    edits.add_condition(condition)
    edits.add_condition(condition)
    assert condition_text(condition).count("distance_to_player") == 2 and condition.type == "and"
    edits.remove_condition(condition, condition.inner[2])
    edits.remove_condition(condition, condition.inner[1])
    assert condition_text(condition) == "line_of_sight()"


def test_new_situation_goes_before_a_last_always() -> None:
    found = script("idle")
    assert edits.place_for_situation(found, None) == 0 and edits.place_for_situation(found, (0, 0)) == 0
    edits.add_situation(found, 0)
    assert edits.place_for_situation(found, (0,)) == 1
