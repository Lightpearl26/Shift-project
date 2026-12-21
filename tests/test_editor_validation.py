# -*- coding: utf-8 -*-

"""
tests.test_editor_validation
___________________________________________________________________________________________________
Description:
    Problems found in the level being edited.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from pathlib import Path
from statistics import median
from time import perf_counter

# import external modules
import pytest

# import editor
from editor.model import EditorModel
from editor.storage import Storage
from editor.validation import Problem, check

from .helpers_editor import copy_project


@pytest.fixture
def root(tmp_path) -> Path:
    return copy_project(tmp_path)


@pytest.fixture
def model(root) -> EditorModel:
    """The level "Tests" with its own map, which has no problem."""
    model = EditorModel(Storage(root))
    model.open_level("Tests")
    return model


def _find(model, word: str) -> Problem:
    """The only problem whose message contains word."""
    found = [p for p in check(model) if word in p.message]
    assert len(found) == 1, [p.message for p in check(model)]
    return found[0]


# ----- Shipped levels ----- #
@pytest.mark.parametrize("name", Storage().names("level"))
def test_shipped_levels_not_blocking(name) -> None:
    model = EditorModel()
    model.open_level(name)
    assert [p.message for p in check(model) if p.blocking] == []


# ----- Maps ----- #
def test_unknown_tile(model) -> None:
    model.map.data["tiles"][2][3] = 999
    problem = _find(model, "tuile")
    assert problem == Problem(True, "Une tuile du décor n'existe pas dans « Cave ».", (168, 120))


def test_size_mismatch(model) -> None:
    model.map.data["tiles"].pop()
    assert _find(model, "taille").blocking


def test_tileset_missing(model) -> None:
    model.map.data["tileset"] = "nowhere"
    assert _find(model, "nowhere").blocking


def test_tileset_image_missing(model, root) -> None:
    file = model.storage.read("tileset", "Cave")["files"][0]
    (root / "assets/tilesets/graphics" / file).unlink()
    assert _find(model, file).blocking


@pytest.mark.parametrize("damage", ["{}", '{"tiles": 3}', "{"])
def test_tileset_damaged(model, root, damage) -> None:
    (root / "assets/tilesets/data/Cave.json").write_text(damage, encoding="utf-8")
    assert _find(model, "Cave").blocking


def test_background_image_missing(model) -> None:
    model.add_background({"type": "img", "path": "assets/parallax/x.png"})
    assert _find(model, "x.png") == Problem(True, "L'image de fond « x.png » est introuvable.")


def test_background_map_missing(model) -> None:
    model.map.data["parallax"].append({"type": "tilemap", "name": "nowhere"})
    assert _find(model, "nowhere").blocking


def test_background_unknown(model) -> None:
    model.map.data["parallax"].append({"type": "smoke"})
    assert _find(model, "fond").blocking


def test_background_loop(model) -> None:
    model.map.data["parallax"].append({"type": "tilemap", "name": "tests"})
    assert _find(model, "boucle").blocking


def test_background_map_is_checked_too(model) -> None:
    model.add_background({"type": "tilemap", "name": "Falls_test"})
    model.documents[("tilemap", "Falls_test")].data["tiles"][0][0] = 999
    problem = _find(model, "Falls_test")
    assert problem.blocking and problem.position is None        # not a place of the level


# ----- Entities ----- #
def test_entity_type_missing(model) -> None:
    model.level.data["entities"][0]["name"] = "ghost"
    problem = _find(model, "ghost")
    assert problem.blocking and problem.position == (487, 393)


def test_entity_image_missing(model, root) -> None:
    block = model.level.data["entities"][1]
    (root / "assets/sprites/cave_bricks.png").unlink()
    assert _find(model, "cave_bricks").blocking
    block["sprite"] = "nowhere"
    assert _find(model, "nowhere").blocking


def test_script_missing(model, root) -> None:
    (root / "assets/ai_scripts/patrol.ai").unlink()
    problem = _find(model, "patrol")
    assert problem.blocking and problem.position == (361, 392)


@pytest.mark.parametrize("text", ["page:\n    condition: ???\n    commands:\n        idle\n",
                                  "page:\n    commands:\n        idle\n"])
def test_script_unreadable(model, root, text) -> None:
    (root / "assets/ai_scripts/patrol.ai").write_text(text, encoding="utf-8")
    assert _find(model, "patrol").blocking


# ----- Warnings ----- #
def _solid_cell(model) -> tuple[int, int]:
    tiles = model.storage.read("tileset", "Cave")["tiles"]
    return next((x, y) for y, row in enumerate(model.map.data["tiles"])
                for x, tile in enumerate(row) if tile >= 0 and tiles[tile]["hitbox"])


def test_player_in_a_wall(model) -> None:
    assert not [p for p in check(model) if "joueur" in p.message]
    x, y = _solid_cell(model)
    model.move_player(x * 48 + 24, y * 48 + 24)
    assert _find(model, "joueur") == Problem(False, "Le joueur est dans un mur.",
                                             (x * 48 + 24, y * 48 + 24), -1)


def test_touching_a_wall_is_not_being_inside(model) -> None:
    """Same rule as the game: edges that touch do not overlap."""
    for y in range(3, 6):
        for x in range(20, 23):
            model.map.data["tiles"][y][x] = -1
    model.move_player(20 * 48 + 24, 4 * 48 + 24)
    assert not [p for p in check(model) if "joueur" in p.message]


def test_outside_the_map(model) -> None:
    model.move_player(-100, 50)
    assert "hors de la carte" in _find(model, "joueur").message
    model.level.data["entities"][0]["overrides"]["Hitbox"]["y"] = 99999
    problem = _find(model, "Poursuivant")
    assert not problem.blocking and "hors de la carte" in problem.message


def test_sounds_missing(model, root) -> None:
    model.set_map_field("bgm", "theme")
    model.set_map_field("bgs", "rain")
    assert not _find(model, "theme").blocking and not _find(model, "rain").blocking
    (root / "assets/audio/bgm").mkdir(parents=True)
    (root / "assets/audio/bgm/theme.ogg").write_bytes(b"")
    assert not [p for p in check(model) if "theme" in p.message]


def test_shared_map(model) -> None:
    model.open_level("Caves")
    problem = _find(model, "« temp »")
    assert not problem.blocking


def test_blocking_first(model) -> None:
    model.move_player(-100, 50)
    model.level.data["entities"][0]["name"] = "ghost"
    kinds = [p.blocking for p in check(model)]
    assert kinds == sorted(kinds, reverse=True) and set(kinds) == {True, False}


def test_check_300x100_under_20ms(model) -> None:
    model.new_level("Grand", 300, 100, "Cave")
    model.level.data["entities"] = [{"name": "TestAI", "overrides": {"Hitbox": {"x": 900, "y": 900}}}
                                    for _ in range(50)]
    model.paint({(x, y): 1 for y in range(60, 100) for x in range(300)})
    check(model)
    times = []
    for _ in range(5):
        start = perf_counter()
        check(model)
        times.append(perf_counter() - start)
    assert median(times) < 0.020


# ----- What a behaviour asks for ----- #
PAGE = "page:\n    condition: True\n    commands:\n"


def _behaviour(model, text: str, **ai) -> int:
    """Give a new entity of the type "TestAI" this script; returns its rank."""
    model.storage.path("ai_script", "essai").write_text(text, encoding="utf-8")
    index = model.add_entity("TestAI", 361, 392)
    model.set_values(index, {"AI": {"script": "essai", **ai}}, "")
    return index


@pytest.mark.parametrize("command, capability, word, message", [
    ("move_to player", "walk", "se déplace",
     "« Patrouilleur » se déplace, mais son type n'a pas « Peut marcher »."),
    ("jump", "jump", "saute", "« Patrouilleur » saute, mais son type n'a pas « Peut sauter ».")])
def test_capability_missing(model, command, capability, word, message) -> None:
    for i in (2, 3):                    # the other entities of this type move too
        model.remove_entities([2])
    index = _behaviour(model, PAGE + f"        {command}\n")
    assert not [p for p in check(model) if word in p.message]
    model.set_capability("TestAI", capability, False)
    assert _find(model, word) == Problem(True, message, (361, 392), index)


@pytest.mark.parametrize("commands, blocking, message", [
    ("dialog Absent", True, "Le dialogue « Absent » est introuvable."),
    ("frapper 1", True, "Le comportement « essai » utilise une action inconnue : frapper."),
    ("play_sound ABSENT", False, "Le son « ABSENT » est introuvable.")])
def test_what_the_script_uses(model, commands, blocking, message) -> None:
    index = _behaviour(model, PAGE + f"        {commands}\n")
    problem = _find(model, message)
    assert problem.blocking is blocking and problem.entity == index


def test_setting_without_value(model) -> None:
    index = _behaviour(model, "args:\n    zone: float  # Distance de vue\n" + PAGE + "        wait $zone\n")
    problem = _find(model, "Donnez une valeur")
    assert problem.message == "Donnez une valeur à « Distance de vue » pour « Patrouilleur »."
    assert problem.blocking and problem.entity == index
    model.set_values(index, {"AI": {"args": {"zone": 2}}}, "")
    assert not [p for p in check(model) if "valeur" in p.message]


def test_destination(model) -> None:
    text = "args:\n    a_x: int = 0\n    a_y: int = 0\n" + PAGE + "        move_to $a_x $a_y\n"
    index = _behaviour(model, text, args={"a_x": -50, "a_y": 10})
    assert _find(model, "destination") == Problem(
        False, "Une destination de « Patrouilleur » est hors de la carte.", (-50, 10), index)
    grid = model.map.data["tiles"]
    y, x = next((y, x) for y, row in enumerate(grid) for x, tile in enumerate(row) if tile == 0)
    model.set_values(index, {"AI": {"args": {"a_x": x * 48 + 5, "a_y": y * 48 + 5}}}, "")
    assert "dans un mur" in _find(model, "destination").message
    model.set_values(index, {"AI": {"args": {"a_x": x * 48, "a_y": y * 48}}}, "")       # its corner
    assert "dans un mur" in _find(model, "destination").message


def test_no_behaviour_ignores_the_script_of_the_type(model) -> None:
    index = _behaviour(model, "page:\n", name="Idle")
    assert not [p for p in check(model) if p.entity == index]


def test_behaviour_that_cannot_run(model) -> None:
    index = _behaviour(model, "", name="Foo")
    assert _find(model, "choisissez-en").blocking and _find(model, "choisissez-en").entity == index


def test_size_with_decimals(model) -> None:
    model.set_values(1, {"Hitbox": {"width": 48.5, "height": 47.5}}, "")
    check(model)


def test_image_of_the_type_missing(model) -> None:
    model.edit_type("pushable_block", {"sprite": "absent"}, "")
    model.reset_sprite(1)
    assert _find(model, "« absent »").blocking


def test_problems_know_their_entity(model) -> None:
    model.move_player(-100, 50)
    model.move_entities({1: (-200, 50)})
    found = {p.entity: p.message for p in check(model) if "hors de la carte" in p.message}
    assert found == {-1: "Le joueur est hors de la carte.", 1: "« Bloc à pousser » est hors de la carte."}


# ----- Behaviours and dialogs ----- #
HEAD = "page:\n    condition: True\n    commands:\n"


def _run(model, *lines: str, more: str = "", name: str = "Garde", who: tuple[int, ...] = (2,)) -> None:
    """Entities doing these actions."""
    model.create_text("ai_script", name, HEAD + "".join(f"        {line}\n" for line in lines) + more)
    for index in who:
        model.set_behaviour(index, name)


def _dialog(model, name: str, *lines: str) -> None:
    model.create_text("dialog", name, "".join(f"{line}\n" for line in (f'<dialog "{name}">', *lines, "</dialog>")))


SAY = ("<paragraph>", "Bonjour.", "</paragraph>")


def test_situation_never_reached(model) -> None:
    _run(model, "idle", more="\n" + HEAD.replace("True", "line_of_sight()") + "        jump\n", who=(2, 3))
    problem = _find(model, "toujours")
    assert not problem.blocking and problem.script == ("Garde", (1,)) and problem.entity == 2
    assert problem.message == "Dans « Garde », une situation placée après « toujours » ne servira jamais."


@pytest.mark.parametrize("line, text", [("dialog", "Dire … et attendre la fin"), ("play_sound", "Jouer le son …"),
                                        ("move_to", "Aller à …")])
def test_action_without_a_value(model, line, text) -> None:
    _run(model, "if line_of_sight():", f"    {line}")
    problem = _find(model, "attend une valeur")
    assert problem.blocking and problem.script == ("Garde", (0, 0, "then", 0))
    assert problem.message == f"Dans « Garde », « {text} » attend une valeur."


def test_unreadable_behaviour(model) -> None:
    _run(model, "if foo", "    idle")
    problem = _find(model, "illisible")
    assert "Le comportement « Garde » est illisible à la ligne 4 : " in problem.message
    assert problem.blocking and problem.script == ("Garde", ())


def test_behaviour_only_the_game_reads(model) -> None:
    _run(model, "wait 1 2 3")
    assert not [p for p in check(model) if "Garde" in p.message]


def test_behaviour_opened_but_not_used(model) -> None:
    _run(model, "dialog", who=())
    assert not [p for p in check(model) if "Garde" in p.message]
    problem, = [p for p in check(model, opened="Garde") if "Garde" in p.message]
    assert not problem.blocking and problem.entity is None and problem.script == ("Garde", (0, 0))
    assert not [p for p in check(model, opened="absent") if "absent" in p.message]


@pytest.mark.parametrize("lines, blocking, message", [
    ((*SAY, "<choice>", '<option "Oui">', '<goto "rien" />', "</option>", "</choice>"), False,
     "Le dialogue « A » contient un choix : il s'arrêtera là, en attendant les cinématiques."),
    ((*SAY, '<goto "B" />'), True, "Le dialogue « A » renvoie vers « B », introuvable."),
    ((*SAY, '<goto "A" />'), False, "Le dialogue « A » recommence sans fin."),
    (("<paragraph>", *"12345", "</paragraph>"), False, "Un texte du dialogue « A » dépasse de la boîte."),
    ((), False, "Le dialogue « A » est vide."), (("<paragraph>", "</paragraph>"), False, "Le dialogue « A » est vide."),
])
def test_dialogs(model, lines, blocking, message) -> None:
    _dialog(model, "A", *lines)
    _run(model, "dialog A", who=(2, 3))
    found = [p for p in check(model) if "« A »" in p.message]
    assert [(p.message, p.blocking, p.dialog, p.entity) for p in found] == [(message, blocking, ("A", "A"), 2)]


def test_dialogs_that_follow(model) -> None:
    _dialog(model, "A", *SAY, '<goto "B" />')
    _dialog(model, "B", "<paragraph>", *"12345", "</paragraph>", '<goto "A" />')
    _run(model, "dialog A")
    assert [p.message for p in check(model) if p.dialog] == ["Un texte du dialogue « B » dépasse de la boîte.",
                                                             "Le dialogue « A » recommence sans fin."]


def test_unreadable_dialog(model) -> None:
    model.create_text("dialog", "A", "bonjour\n")
    _run(model, "dialog A")
    problem = _find(model, "« A »")
    assert problem.blocking and "Le dialogue « A » est illisible à la ligne 1 : " in problem.message


def test_rows_of_the_box(model) -> None:
    _dialog(model, "A", *SAY)
    _run(model, "dialog A")
    assert not [p for p in check(model) if p.dialog]
    assert [p for p in check(model, rows=lambda text: 5) if "dépasse" in p.message]


def test_dialogs_not_said_are_ignored(model) -> None:
    _dialog(model, "A")
    assert not [p for p in check(model) if p.dialog]
