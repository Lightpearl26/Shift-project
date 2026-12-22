# -*- coding: utf-8 -*-

"""
tests.test_editor_blocks
___________________________________________________________________________________________________
Description:
    From the text of a script to blocks, and back without changing what it does.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from math import inf, nan
from pathlib import Path
from random import Random
import json

# import external modules
import pytest

# import game_libs
from game_libs.ecs_core.ai.components import parse_ai_script
from game_libs.ecs_core.ai.registry import AI_CMD_ARGS

# import editor
from editor.blocks import Block, Condition, Situation, Unreadable, Unwritable, literal, read, title, write

FILES = sorted(Path("assets/ai_scripts").rglob("*.ai"))
HEAD = "page:\n    condition: True\n    commands:\n"


def script(*lines: str) -> str:
    return HEAD + "".join(f"        {line}\n" for line in lines)


def meaning(text: str) -> str:
    return json.dumps(parse_ai_script(text), sort_keys=True)


def comments(text: str) -> list[str]:
    return [line.split("# ", 1)[1] for line in text.splitlines() if "# " in line]


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.stem)
def test_reading_and_writing_keeps_the_meaning(path) -> None:
    text = path.read_text(encoding="utf-8")
    again = write(read(text))
    assert meaning(again) == meaning(text)
    assert comments(again) == comments(text)
    assert write(read(again)) == again


# ----- Any script ----- #
def _condition(random: Random, depth: int = 0) -> str:
    kinds = ["True", "False", "line_of_sight()", f"distance_to_player({random.choice(['<', '>='])}$zone)",
             "distance_to_player(<=12.5)", f"variable(a=={random.choice(['-3', 'True', 'oui', '0.00001'])})",
             "variable(a, !=, x-y)", "component_value(Mass.value, 5, >)", "component_value(Mass.value, -5)",
             "has_flag(ON_GROUND)", "collision_at(left)", "foo(1, b)", "foo(<3)", "foo()"]
    if depth < 3 and random.random() < 0.4:
        name = random.choice(["and", "or", "not"])
        number = 1 if name == "not" else random.randint(1, 3)
        return f"{name}({', '.join(_condition(random, depth + 1) for _ in range(number))})"
    return random.choice(kinds)


def _lines(random: Random, column: int, depth: int = 0) -> list[str]:
    lines, pad = [], " " * column
    for _ in range(random.randint(0 if depth else 1, 4)):
        if random.random() < 0.2:
            lines.append(f"{pad}# note {random.randint(0, 99)}")
        if depth < 4 and random.random() < 0.35:
            lines += [f"{pad}if {_condition(random)}:", *_lines(random, column + 4, depth + 1)]
            if random.random() < 0.5:
                lines += [f"{pad}else:", *_lines(random, column + 4, depth + 1)]
        else:
            lines.append(pad + random.choice([
                "idle", "wait 1.5", "wait $zone", "move_to player", "move_to -5 12.25", "move_to 1 2 16.0",
                "jump_to 1", "jump_to 40", "set_variable a -2", "set_variable a true", "dialog Lorem",
                "dialog Lorem True", "dialog", "teleport 4 5 abc", "play_sound JUMP  # end"]))
    return lines


def test_random_scripts() -> None:
    random = Random(3)
    for _ in range(300):
        text = "# Title\n\nargs:\n    # above\n    zone: int = 200  # Zone\n    who: str\n"
        for _ in range(random.randint(1, 3)):
            text += "\n".join(["", "# page", "page:", f"    condition: {_condition(random)}", "    commands:",
                               *_lines(random, 8), ""])
        text += "# end\n"
        again = write(read(text))
        assert meaning(again) == meaning(text), text
        assert sorted(comments(again)) == sorted(comments(text))
        assert write(read(again)) == again


# ----- Details ----- #
def test_comments_stay_with_their_block() -> None:
    text = ("# Titre\n# suite\n\nargs:\n    # au-dessus\n    a: int = 1  # Le a\n\n# de la page\npage:  # fin de page\n"
            "    condition: True\n    # avant les commandes\n    commands:\n        # un\n        #deux\n"
            "        wait 1.0  # trois\n        if True:  # si\n            idle\n        else:  # sinon\n"
            "            jump\n        # perdu\n\n# la fin\n")
    found = read(text)
    page, = found.situations
    wait, block = page.blocks
    assert found.head == "Titre\nsuite" and title(text) == "Titre"
    assert (found.args[0].comment, found.args[0].doc) == ("au-dessus", "Le a")
    assert page.comment == "de la page\nfin de page\navant les commandes"
    assert wait.comment == "un\ndeux\ntrois" and block.comment == "si"
    assert block.otherwise[0].comment == "sinon"
    assert found.tail == "perdu\nla fin"
    again = write(found)
    assert write(read(again)) == again and read(again).situations[0].comment == page.comment


def test_note_of_the_first_situation_is_not_the_title() -> None:
    found = read(script("idle"))
    found.situations[0].comment = "note"
    again = read(write(found))
    assert again.head == "" and again.situations[0].comment == "note"


def test_jump_target() -> None:
    found = read(script("wait 1.0", "jump_to 2", "idle", "jump_to 9"))
    first, jump, idle, far = found.situations[0].blocks
    assert jump.target is idle and far.target is None
    found.situations[0].blocks.insert(0, Block("jump"))
    assert "jump_to 3" in write(found) and "jump_to 9" in write(found)


def test_unknown_command_is_kept() -> None:
    block, = read(script("teleport 4 5")).situations[0].blocks
    assert block.cmd == "teleport" and block.params == {"args": [4, 5]}
    assert write(read(script("teleport 4 5"))) == script("teleport 4 5")


def test_empty_branches() -> None:
    block, last = read(script("if True:", "else:", "    jump", "idle")).situations[0].blocks
    assert block.then == [] and [b.cmd for b in block.otherwise] == ["jump"] and last.cmd == "idle"


@pytest.mark.parametrize("text, line, reason", [
    ("page:\n\tcondition: True\n", 2, "tabulation"),
    (HEAD + "        idle\nbonjour\n", 5, "n'est pas comprise"),
    ("args:\n    a = 5\n" + HEAD, 2, "reglage"),
    ("args:\n    a: int = 1\n    a: int = 2\n" + HEAD, 3, "deux fois"),
    ("args:\n    a: int = 1\nargs:\n    b: int = 2\n" + HEAD, 3, "reglages"),
    ("args:\n    a: int = 1\n# x\n    b: int = 2\n" + HEAD, 4, "n'est pas comprise"),
    ("page:\n    commands:\n        idle\n", 2, "condition"),
    ("page:\n    condition: True\n", 2, "actions"),
    ("page:\n    condition: line_of_sight\n    commands:\n", 2, "condition"),
    ("page:\n    condition: and()\n    commands:\n", 2, "condition"),
    (script("if ((:", "    idle"), 4, "condition"),
    (HEAD + "      idle\n", 4, "retrait"),
    (HEAD + "          idle\n", 4, "retrait"),
    (script("idle", "    jump"), 5, "retrait"),
    (script("else:", "    jump"), 4, "« else »"),
    (script("wait 1.0 2.0"), 4, "trop de valeurs"),
    (script("if has_flag(A, B):", "    idle"), 4, "trop de valeurs"),
    ("# rien\n", 1, "aucune situation"),
])
def test_unreadable(text, line, reason) -> None:
    with pytest.raises(Unreadable) as error:
        read(text)
    assert (error.value.line, reason in error.value.reason) == (line, True), error.value.reason


@pytest.mark.parametrize("value", ["", "La fin", "a#b", "a,b", "(x)", "12", "true", "1_0", "1.5", nan, inf, None])
def test_value_the_language_cannot_write(value) -> None:
    with pytest.raises(Unwritable):
        literal(value)


@pytest.mark.parametrize("value, text", [(-5, "-5"), (0.00001, "0.00001"), (1.0, "1.0"), (200, "200"),
                                         (True, "True"), (False, "False"), ("$a", "$a"), ("\u00c9t\u00e9-1", "\u00c9t\u00e9-1")])
def test_values(value, text) -> None:
    assert literal(value) == text
    found = read(script(f"set_variable a {text}", f"if variable(a, ==, {text}):", "    idle"))
    first, second = found.situations[0].blocks
    for got in (first.params["value"], second.condition.params.get("value", value)):
        assert got == value and type(got) is type(value)


def test_write_checks_itself() -> None:
    found = read(script("idle"))
    found.situations[0].blocks.append(Block("wait", {"args": ["x"]}))
    found.situations.append(Situation(Condition("variable", {"name": "a b", "operator": "==", "value": 1}), []))
    with pytest.raises(Unwritable):
        write(found)


def test_missing_value_is_written() -> None:
    assert write(read(script("dialog"))) == script("dialog")
    assert "dialog" in AI_CMD_ARGS
