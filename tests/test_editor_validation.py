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
import json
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
from .helpers_scene import (BARS, COMPANION, FLOOR_Y, actor, asks, cave, entity, evasion, passage, prison,
                            scene)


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
    assert problem == Problem(True, "Une tuile du decor n'existe pas dans « Cave ».", (168, 120))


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
    ("move_to player", "walk", "se deplace",
     "« Patrouilleur » se deplace, mais son type n'a pas « Peut marcher »."),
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
    assert problem.message == "Donnez une valeur a « Distance de vue » pour « Patrouilleur »."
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
    assert found == {-1: "Le joueur est hors de la carte.", 1: f"« {model.blueprint('pushable_block')['label']} » est hors de la carte."}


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
    assert problem.message == "Dans « Garde », une situation placee apres « toujours » ne servira jamais."


@pytest.mark.parametrize("line, text", [("dialog", "Dire … et attendre la fin"), ("play_sound", "Jouer le son …"),
                                        ("move_to", "Aller a …")])
def test_action_without_a_value(model, line, text) -> None:
    _run(model, "if line_of_sight():", f"    {line}")
    problem = _find(model, "attend une valeur")
    assert problem.blocking and problem.script == ("Garde", (0, 0, "then", 0))
    assert problem.message == f"Dans « Garde », « {text} » attend une valeur."


def test_unreadable_behaviour(model) -> None:
    _run(model, "if foo", "    idle")
    problem = _find(model, "illisible")
    assert "Le comportement « Garde » est illisible a la ligne 4 : " in problem.message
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
     "Le dialogue « A » contient un choix : dit par un comportement, il s'arretera la. Le joueur ne repond que "
     "pendant une cinematique."),
    ((*SAY, '<goto "B" />'), True, "Le dialogue « A » renvoie vers « B », introuvable."),
    ((*SAY, '<goto "A" />'), False, "Le dialogue « A » recommence sans fin."),
    (("<paragraph>", *"12345", "</paragraph>"), False, "Un texte du dialogue « A » depasse de la boite."),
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
    assert [p.message for p in check(model) if p.dialog] == ["Un texte du dialogue « B » depasse de la boite.",
                                                             "Le dialogue « A » recommence sans fin."]


def test_unreadable_dialog(model) -> None:
    model.create_text("dialog", "A", "bonjour\n")
    _run(model, "dialog A")
    problem = _find(model, "« A »")
    assert problem.blocking and "Le dialogue « A » est illisible a la ligne 1 : " in problem.message


def test_rows_of_the_box(model) -> None:
    _dialog(model, "A", *SAY)
    _run(model, "dialog A")
    assert not [p for p in check(model) if p.dialog]
    assert [p for p in check(model, rows=lambda text: 5) if "depasse" in p.message]


def test_dialogs_not_said_are_ignored(model) -> None:
    _dialog(model, "A")
    assert not [p for p in check(model) if p.dialog]


# ----- Scenes ----- #
@pytest.fixture
def staged(model):
    """staged(*tracks, **options): the prison starting with a scene made of these tracks; its problems."""
    def run(*tracks, start: str = "evasion", opened: str | None = None, people=(), data=None, others=None,
            **options) -> list[Problem]:
        data = data or scene(*tracks, length=options.pop("length", 4))
        scenes = {"evasion": data, **(others or {})}
        for (kind, name), content in prison(*people, start=start, scenes=scenes, **options).items():
            model.storage.write(kind, name, content if isinstance(content, dict) else {"text": content})
        model.open_level("Prison")
        return [p for p in check(model, scene=opened) if "calm" not in p.message]
    return run


def said(problems: list[Problem]) -> list[tuple]:
    return [(p.blocking, p.message, p.scene) for p in problems]


def test_scene_without_problem(staged, model) -> None:
    for path in ("se/gate.wav", "bgm/run.wav"):
        (model.storage.root / "assets/audio" / path).parent.mkdir(parents=True, exist_ok=True)
        (model.storage.root / "assets/audio" / path).write_bytes(b"")
    data = evasion()
    data["passages"][0]["tracks"][2]["keys"][1]["pos"] = [500, FLOOR_Y]
    assert staged(data=data) == []


def test_missing_things_block(staged) -> None:
    here = "La cinematique « evasion » "
    assert said(staged(start="absente")) == [(True, "La cinematique « absente » est introuvable.", None)]
    assert said(staged(actor("e9", {"t": 1, "pos": [500, FLOOR_Y]}))) == [
        (True, here + "utilise un personnage qui n'est plus dans le niveau.", ("evasion", 1))]
    assert said(staged({"kind": "camera", "keys": [{"t": 2, "follow": "e9"}]})) == [
        (True, here + "utilise un personnage qui n'est plus dans le niveau.", ("evasion", 2))]
    assert said(staged(actor("e1", {"t": 1, "sprite": "rien"}))) == [
        (True, here + "utilise l'apparence « rien », introuvable.", ("evasion", 1))]
    assert said(staged({"kind": "dialog", "keys": [{"t": 2, "dialog": "absent"}]})) == [
        (True, "Le dialogue « absent » est introuvable.", ("evasion", 2))]
    script = "page:\n    condition: True\n    commands:\n        cinematic perdue\n"
    found = staged(start="", people=(entity(*COMPANION, script="chef"),), scripts={"chef": script})
    assert [(p.message, p.blocking, p.entity) for p in found] == [
        ("La cinematique « perdue » est introuvable.", True, 0)]


def test_scene_that_cannot_be_read(staged, model) -> None:
    assert staged() == []
    model.storage.write("cinematic", "evasion", {"level": "Prison", "passages": 3})
    problem, = [p for p in check(model) if "evasion" in p.message]
    assert problem.blocking and problem.scene == ("evasion", 0)


def test_an_unused_scene_only_warns(staged) -> None:
    track = {"kind": "dialog", "keys": [{"t": 2, "dialog": "absent"}]}
    assert staged(track, start="") == []
    assert said(staged(track, start="", opened="evasion")) == [
        (False, "Le dialogue « absent » est introuvable.", ("evasion", 2))]
    assert len(staged(track, opened="evasion")) == 1


def test_a_scene_launched_by_a_script_is_checked(staged) -> None:
    script = "page:\n    condition: True\n    commands:\n        cinematic evasion\n"
    people = tuple(entity(x, FLOOR_Y, id, script="chef") for x, id in ((900, "e1"), (1200, "e2")))
    found = staged({"kind": "dialog", "keys": [{"t": 2, "dialog": "absent"}]}, start="", people=people,
                   scripts={"chef": script})
    assert said(found) == [(True, "Le dialogue « absent » est introuvable.", ("evasion", 2))]


def test_a_scene_elsewhere_is_not_a_problem(staged) -> None:
    """Its places are looked at once its level is opened."""
    data = scene(actor("player", {"t": 0, "pos": [-500, -500]}), level="Tests")
    assert staged(data=data) == []
    script = "page:\n    condition: True\n    commands:\n        cinematic evasion\n"
    assert staged(data=data, start="", people=(entity(900, FLOOR_Y, "e1", "chef"),), scripts={"chef": script}) == []


def test_a_level_that_does_not_exist(staged) -> None:
    leads, happens = scene(passages=[passage("Debut", next={"level": "Z"})]), scene(level="Z")
    leads_said = "La cinematique « evasion » mene au niveau « Z », introuvable."
    happens_said = "La cinematique « evasion » se passe dans le niveau « Z », introuvable."
    assert said(staged(data=leads)) == [(True, leads_said, ("evasion", 4))]
    assert said(staged(data=happens)) == [(True, happens_said, ("evasion", 0))]
    assert said(staged(data=leads, start="", opened="evasion")) == [(False, leads_said, ("evasion", 4))]
    assert said(staged(data=happens, start="", opened="evasion")) == [(False, happens_said, ("evasion", 0))]


def test_what_follows_a_scene_elsewhere_is_looked_for(staged) -> None:
    def data(**after) -> dict:
        return scene(level="Tests", passages=[passage("Debut", next=after)])
    assert [p.message for p in staged(data=data(cinematic="suite"))] == [
        "La cinematique « evasion » mene a « suite », introuvable."]
    assert [p.message for p in staged(data=data(level="Z"))] == [
        "La cinematique « evasion » mene au niveau « Z », introuvable."]
    here = {"suite": scene({"kind": "dialog", "keys": [{"t": 1, "dialog": "absent"}]})}
    assert [p.scene for p in staged(data=data(cinematic="suite"), others=here)] == [("suite", 1)]


def test_a_character_through_a_wall(staged) -> None:
    walk = actor("e1", {"t": 0, "pos": [900, FLOOR_Y]}, {"t": 2, "pos": [150, FLOOR_Y]})
    through = "« Poursuivant » traverse un mur dans la cinematique « evasion »."
    problem, = staged(walk)
    assert (problem.blocking, problem.message, problem.scene[0]) == (False, through, "evasion")
    assert 1.1 < problem.scene[1] < 1.4 and 390 < problem.position[0] < 460
    bars = {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 1.1, "cells": BARS}]}
    assert staged(walk, bars) == []
    late = {**bars, "keys": [{"t": 1.5, "cells": BARS}]}
    assert [p.message for p in staged(walk, late)] == [through]
    hidden = actor("e1", {"t": 0, "pos": [900, FLOOR_Y], "visible": False}, {"t": 2, "pos": [150, FLOOR_Y]})
    assert staged(hidden) == []
    over = actor("e1", {"t": 0, "pos": [900, FLOOR_Y]}, {"t": 2, "pos": [150, FLOOR_Y], "ease": "step"})
    assert staged(over) == []
    jump = actor("e1", {"t": 0, "pos": [900, 100]}, {"t": 2, "pos": [1100, 100], "ease": "jump"})
    assert [p.message for p in staged(jump)] == [through]


def test_a_character_left_in_a_wall(staged) -> None:
    into = "« Poursuivant » finit dans un mur dans la cinematique « evasion »."
    assert said(staged(actor("e1", {"t": 0, "pos": [900, FLOOR_Y]}, {"t": 2, "pos": [400, FLOOR_Y]}))) == [
        (False, into, ("evasion", 4))]
    closed = {"kind": "tiles", "name": "Porte", "keys": [{"t": 3, "cells": [[20, 23, 0]]}]}
    stays = actor("e1", {"t": 0, "pos": [980, FLOOR_Y]})
    assert staged(stays) == [] and [p.message for p in staged(stays, closed)] == [into]


def test_scene_ending_in_black_and_missing_sound(staged) -> None:
    found = staged({"kind": "screen", "keys": [{"t": 0, "black": 0}, {"t": 4, "black": 1}]},
                   {"kind": "sound", "keys": [{"t": 1, "se": "rien"}, {"t": 3, "bgm": ""}, {"t": 3, "bgs": "vent"}]})
    assert said(found) == [
        (False, "Le son « rien » de la cinematique « evasion » est introuvable.", ("evasion", 1)),
        (False, "L'ambiance sonore « vent » de la cinematique « evasion » est introuvable.", ("evasion", 3)),
        (False, "La cinematique « evasion » finit au noir : l'image reviendra des que le joueur aura la main.", ("evasion", 4))]


def test_scene_ending_without_the_hero(staged) -> None:
    gone = actor("player", {"t": 1, "visible": False})
    assert said(staged(gone)) == [
        (False, "Le joueur est absent a la fin de la cinematique « evasion » : il reapparaitra d'un coup.", ("evasion", 4))]
    gone["keys"].append({"t": 2, "visible": True})
    assert staged(gone) == []


# ----- Passages and answers ----- #
def dialog(name: str, *answers: tuple[str, str]) -> str:
    """The text of a dialog asking something: (answer, dialog it leads to, or empty)."""
    options = "".join(f'<option "{text}">\n' + (f'<goto "{goto}" />\n' if goto else "") + "</option>\n"
                      for text, goto in answers)
    return f'<dialog "{name}">\n<choice>\n<paragraph>\nAlors ?\n</paragraph>\n{options}</choice>\n</dialog>\n'


def full(problems: list[Problem]) -> list[tuple]:
    return [(p.blocking, p.message, p.scene, p.passage) for p in problems]


def goes(x: float) -> dict:
    return actor("e1", {"t": 0, "pos": [x, FLOOR_Y]})


def test_a_scene_with_a_choice_without_problem(staged) -> None:
    assert staged(data=scene(passages=[passage("Debut", asks(2, Oui="Aider", Non="Fuir")), passage("Aider"),
                                       passage("Fuir")])) == []


def test_a_choice_is_a_problem_only_outside_scenes(staged) -> None:
    people = (entity(*COMPANION, script="parle"),)
    found = staged(asks(2), people=people,
                   scripts={"parle": "page:\n    condition: True\n    commands:\n        dialog question\n"})
    assert [(p.script, p.entity, "contient un choix" in p.message) for p in found] == [(("parle", ()), 0, True)]


def test_each_answer_is_followed(staged) -> None:
    problem, = staged(asks(2), dialogs={"question": dialog("question", ("Oui", ""), ("Non", "perdu"))})
    assert full([problem]) == [(True, "Le dialogue « question » renvoie vers « perdu », introuvable.", ("evasion", 2),
                                "Debut")] and problem.dialog == ("question", "question")


def test_texts_of_the_answers_are_looked_at(staged) -> None:
    text = dialog("question", ("Oui", "")).replace('<option "Oui">\n', '<option "Oui">\n<paragraph>\n' + "a\n" * 5
                                                   + "</paragraph>\n")
    assert [p.message for p in staged(asks(2), dialogs={"question": text})] == [
        "Un texte du dialogue « question » depasse de la boite."]


def test_dialogs_going_round_with_a_choice_are_fine(staged) -> None:
    assert staged(asks(2), dialogs={"question": dialog("question", ("Oui", ""), ("Non", "question"))}) == []


def test_too_many_answers(staged) -> None:
    text = dialog("question", *((f"R{i}", "") for i in range(5)))
    assert full(staged(asks(2), dialogs={"question": text})) == [
        (False, "Le dialogue « question » propose 5 reponses : seules les 4 premieres s'affichent.", ("evasion", 2),
         "Debut")]


def test_a_scene_that_follows_is_missing(staged) -> None:
    data = scene(passages=[passage("Debut", next={"cinematic": "suite"})])
    assert full(staged(data=data)) == [
        (True, "La cinematique « evasion » mene a « suite », introuvable.", ("evasion", 4), "Debut")]
    assert [p.blocking for p in staged(data=data, start="", opened="evasion")] == [False]


def test_a_scene_that_follows_is_elsewhere(staged) -> None:
    data = scene(passages=[passage("Debut", next={"cinematic": "suite"})])
    assert staged(data=data, others={"suite": scene(level="Tests")}) == []


def test_scenes_of_two_levels_without_end(staged) -> None:
    def one(after: str, level: str = "Prison") -> dict:
        return scene(level=level, passages=[passage("Debut", next={"cinematic": after})], replay=True)
    assert [p.message for p in staged(data=one("suite"), others={"suite": one("evasion", "Tests")})] == [
        "Les cinematiques « evasion » et « suite » se relancent sans fin."]


def sends(level: str, to: str, *tracks: dict) -> dict:
    return scene(level=level, passages=[passage("Debut", *tracks, next={"level": to}), passage("Sortie")])


def test_levels_that_send_back_for_ever(staged, model) -> None:
    def found(back: dict, start: str = "retour", there: dict | None = None) -> list[tuple]:
        for (kind, name), content in cave(scenes={"retour": back}, start=start).items():
            model.storage.write(kind, name, content)
        return [(p.blocking, p.message, p.scene) for p in staged(data=there or sends("Prison", "Grotte"))
                if "Sortie" not in p.message]
    back = sends("Grotte", "Prison")
    assert found(back) == [(False, "Les niveaux « Prison » et « Grotte » se renvoient l'un a l'autre sans fin, sans rendre "
                                   "la main.", ("evasion", 0))]
    assert found(back, start="") == []
    assert found(sends("Grotte", "Prison", asks(2, Oui="Sortie"))) == []
    flash = scene(level="Grotte", passages=[passage("Debut", next={"cinematic": "retour"})])
    assert len(found(back, there=flash)) == 1       # through a scene somewhere else
    assert found(back, there=sends("Prison", "Prison")) == [
        (False, "Le niveau « Prison » recommence sans fin, sans rendre la main.", ("evasion", 0))]


def test_a_scene_that_follows_is_checked(staged) -> None:
    data = scene(passages=[passage("Debut", next={"cinematic": "suite"})])
    problem, = staged(data=data, others={"suite": scene({"kind": "dialog", "keys": [{"t": 1, "dialog": "absent"}]})})
    assert problem.blocking and problem.scene == ("suite", 1)


def test_a_passage_never_reached(staged) -> None:
    assert full(staged(data=scene(passages=[passage("Debut"), passage("Perdu", goes(400))]))) == [
        (False, "Aucune reponse ne mene au passage « Perdu » de la cinematique « evasion ».", ("evasion", 0), "Perdu")]


def test_an_answer_without_a_passage(staged) -> None:
    def data(**answers) -> dict:
        return scene(passages=[passage("Debut", asks(2, **answers)), passage("Aider")])
    text = "La reponse « Non » n'a pas de suite alors que d'autres en ont une : la scene continuera."
    assert full(staged(data=data(Oui="Aider"))) == [(False, text, ("evasion", 2), "Debut")]
    nested = {"question": dialog("question", ("Oui", ""), ("Non", "encore")), "encore": dialog("encore", ("Si", ""))}
    assert staged(data=data(Oui="Aider", Si="Aider"), dialogs=nested) == []
    assert [p.message for p in staged(data=data(Oui="Aider"), dialogs=nested)] == [text.replace("Non", "Si")]
    same = {"question": dialog("question", ("Oui", "fin"), ("Non", "fin")), "fin": '<dialog "fin">\n<paragraph>\nBon.\n'
            '</paragraph>\n</dialog>\n'}
    assert [p.message for p in staged(data=data(Oui="Aider"), dialogs=same)] == [text]


def test_an_answer_that_is_gone(staged) -> None:
    data = scene(passages=[passage("Debut", asks(2, Oui="Aider", Non="Aider", Peut="Aider")), passage("Aider")])
    assert full(staged(data=data)) == [
        (False, "La reponse « Peut » n'existe plus dans le dialogue « question ».", ("evasion", 2), "Debut")]


def test_passages_without_end(staged) -> None:
    def data(**answers) -> dict:
        return scene(passages=[passage("Debut", next={"passage": "A"}), passage("A", next={"passage": "B"}),
                               passage("B", asks(1, **answers), next={"passage": "A"}), passage("Fin", next=None)])
    assert ("Les passages « A » et « B » se suivent sans fin.", "A") in [(p.message, p.passage) for p in staged(data=data())]
    assert not [p for p in staged(data=data(Oui="Fin")) if "sans fin" in p.message]
    alone = scene(passages=[passage("Debut", next={"passage": "Debut"})])
    assert [p.message for p in staged(data=alone)] == ["Le passage « Debut » recommence sans fin."]


def test_scenes_without_end(staged) -> None:
    def ring(replay: bool) -> list[str]:
        def one(after: str) -> dict:
            return scene(passages=[passage("Debut", next={"cinematic": after})], replay=replay)
        return [p.message for p in staged(data=one("suite"), others={"suite": one("evasion")})]
    assert ring(True) == ["Les cinematiques « evasion » et « suite » se relancent sans fin."] and ring(False) == []


def crossing() -> dict:
    """« Aider » opens the bars, « Fin » crosses them: right after « Aider », wrong after « Fuir »."""
    bars = {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 0, "cells": BARS}]}
    after = {"passage": "Fin"}
    return scene(passages=[passage("Debut", asks(2, Oui="Aider", Non="Fuir"), goes(700)), passage("Aider", bars, next=after),
                           passage("Fuir", next=after),
                           passage("Fin", actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [250, FLOOR_Y]}))])


def test_walls_are_looked_for_from_where_each_passage_starts(staged) -> None:
    problem, = staged(data=crossing())
    assert problem.passage == "Fin" and "traverse un mur" in problem.message
    assert problem.position[0] == pytest.approx(430, abs=50)
    opened = crossing()
    opened["passages"][2]["tracks"] = opened["passages"][1]["tracks"]
    assert staged(data=opened) == []


def test_the_end_is_that_of_the_last_passages(staged) -> None:
    dark = {"kind": "screen", "keys": [{"t": 1, "black": 1}]}
    clear = {"kind": "screen", "keys": [{"t": 1, "black": 0}]}
    after = {"passage": "Fin"}
    assert staged(data=scene(passages=[passage("Debut", dark, next=after), passage("Fin", clear)])) == []
    problem, = staged(data=scene(passages=[passage("Debut", dark, next=after), passage("Fin")]))
    assert "finit au noir" in problem.message and (problem.scene, problem.passage) == (("evasion", 4), "Fin")
    left = scene(passages=[passage("Debut", dark, asks(2, Oui="Fin", Non="Fin")), passage("Fin", clear)])
    assert staged(data=left) == []              # the end of « Debut » is never played


def test_a_second_choice_can_keep_the_end_from_being_reached(staged) -> None:
    """« Non » leads to another question, whose answers all lead elsewhere."""
    more = {"question": dialog("question", ("Oui", ""), ("Non", "encore")), "encore": dialog("encore", ("Si", ""))}
    dark = {"kind": "screen", "keys": [{"t": 3, "black": 1}]}
    left = scene(passages=[passage("Debut", dark, asks(2, Oui="Fin", Si="Fin")), passage("Fin", length=1)])
    assert staged(data=left, dialogs=more) == []
    ring = scene(passages=[passage("Debut", asks(2, Oui="Debut", Si="Debut"))])
    assert [p.message for p in staged(data=ring, dialogs=more)] == ["Le passage « Debut » recommence sans fin."]


def test_a_dialog_said_by_a_script_and_a_scene_is_told_once(staged) -> None:
    people = (entity(*COMPANION, "e1", script="parle"),)
    scripts = {"parle": "page:\n    condition: True\n    commands:\n        dialog question\n"}
    for goto, message in (("perdu", "introuvable"), ("question", "sans fin")):
        text = f'<dialog "question">\n<paragraph>\nBon.\n</paragraph>\n<goto "{goto}" />\n</dialog>\n'
        problem, = staged(asks(2), people=people, scripts=scripts, dialogs={"question": text})
        assert message in problem.message


def test_a_problem_that_blocks_is_kept_over_the_same_warning(staged) -> None:
    """The dialog stops the level by its script, not by the scene that nothing plays."""
    people = (entity(*COMPANION, "e1", script="parle"),)
    scripts = {"parle": "page:\n    condition: True\n    commands:\n        dialog question\n"}
    text = '<dialog "question">\n<goto "perdu" />\n</dialog>\n'
    problem, = staged(asks(2), start="", opened="evasion", people=people, scripts=scripts, dialogs={"question": text})
    assert problem.blocking


def test_what_comes_after_answers_that_all_leave_is_not_played(staged) -> None:
    walk = actor("e1", {"t": 0, "pos": [700, FLOOR_Y]}, {"t": 2, "pos": [700, FLOOR_Y]}, {"t": 3, "pos": [408, FLOOR_Y]})
    fine = scene(passages=[passage("Debut", walk, asks(2, Oui="Fin", Non="Fin")), passage("Fin", length=1)])
    assert staged(data=fine) == []
    lost = scene(passages=[passage("Debut", asks(2, Oui="Fin", Non="Fin"), next={"passage": "Perdu"}),
                           passage("Fin", length=1), passage("Perdu")])
    assert [(p.passage, "Aucune reponse ne mene" in p.message) for p in staged(data=lost)] == [("Perdu", True)]
    late = scene(passages=[passage("Debut", {"kind": "dialog", "keys": [
        {"t": 2, "dialog": "question", "answers": {"Oui": "Fin", "Non": "Fin"}},
        {"t": 3, "dialog": "question", "answers": {"Oui": "Perdu", "Non": "Perdu"}}]}),
        passage("Fin", length=1), passage("Perdu")])
    assert [p.passage for p in staged(data=late)] == ["Perdu"]


def test_a_wall_closing_on_who_an_earlier_passage_placed(staged) -> None:
    wall = {"kind": "tiles", "name": "Mur", "keys": [{"t": 1, "cells": [[14, y, 0] for y in range(1, 24)]}]}
    after = {"passage": "Fin"}
    data = scene(passages=[passage("Debut", goes(14 * 48 + 24), next=after), passage("Fin", wall)])
    problem, = staged(data=data)
    assert "finit dans un mur" in problem.message and problem.passage == "Fin"
    hidden = scene(passages=[passage("Debut", goes(14 * 48 + 24), next=after),
                             passage("Fin", wall, actor("e1", {"t": 0, "visible": False}))])
    assert staged(data=hidden) == []
    elsewhere = scene(passages=[passage("Debut", goes(18 * 48 + 24), next=after), passage("Fin", wall)])
    assert staged(data=elsewhere) == []


def test_an_answer_too_long(staged, model) -> None:
    assert staged(asks(2)) == []
    problem, = [p for p in check(model, answer_rows=lambda text: 4 if text == "Non" else 3) if "calm" not in p.message]
    assert not problem.blocking and problem.dialog == ("question", "question")
    assert problem.message == "La reponse « Non » du dialogue « question » est trop longue : sa fin ne s'affichera pas."


def test_a_scene_changed_on_the_disk_is_read_again(staged, model) -> None:
    good, wrong = scene(actor("e1", {"t": 0, "pos": [800, FLOOR_Y]})), scene(actor("e9", {"t": 0, "pos": None}))
    assert staged(data=good) == []
    model.storage.write("cinematic", "evasion", wrong)
    problem, = [p for p in check(model) if p.scene]
    assert "n'est plus dans le niveau" in problem.message
    model.storage.write("cinematic", "evasion", good)
    assert not [p for p in check(model) if p.scene]
    model.set_cinematic("evasion", wrong, "Changer")                                # not saved
    assert [p for p in check(model) if p.scene]


def test_checking_stays_quick(staged, model) -> None:
    """20 scenes of 4 passages of 10 tracks of 10 keys, all of them launched by the level."""
    keys = [{"t": t, "pos": [600 + 40 * (t % 10), FLOOR_Y], **({"ease": "smooth"} if t else {})} for t in range(10)]
    tracks = [actor(f"e{i}", *keys) for i in range(10)]
    data = scene(passages=[passage("Debut", asks(9, Oui="A", Non="B"), *tracks, length=10),
                           *(passage(name, *tracks, length=10, next={"passage": "C"}) for name in "AB"),
                           passage("C", *tracks, length=10)])
    names = [f"scene{i}" for i in range(20)]
    script = "page:\n    condition: True\n    commands:\n" + "".join(f"        cinematic {name}\n" for name in names)
    staged(people=[entity(900 + 60 * i, FLOOR_Y, f"e{i}", script="chef") for i in range(10)], scripts={"chef": script})
    for name in names:
        model.storage.write("cinematic", name, data)
    assert not [p for p in check(model) if p.scene]
    times = []
    for _ in range(5):
        start = perf_counter()
        check(model)
        times.append(perf_counter() - start)
    assert median(times) < 0.100, f"{median(times) * 1000:.0f} ms"


# ----- The Action key ----- #
def test_action_inside_an_if(model) -> None:
    _run(model, "idle", "if and(line_of_sight(), not(action_pressed(96))):", "    jump")
    problem = _find(model, "se declenche pas")
    assert not problem.blocking and problem.entity == 2 and problem.script == ("Garde", (0, 1))
    assert problem.message == ("Dans « Garde », « le joueur appuie sur Action » ne se declenche pas dans un « Si » : "
                               "mettez-la dans une situation (« Quand… »).")


def test_action_inside_an_if_of_an_answer(model) -> None:
    """The situation is played because of the key: asking again is useless, and true."""
    lines = "if action_pressed(96):\n            jump\n"
    model.create_text("ai_script", "Garde", HEAD.replace("True", "action_pressed(96)") + f"        {lines}")
    model.set_behaviour(2, "Garde")
    assert not [p for p in check(model) if "Action" in p.message]


def test_action_after_always(model) -> None:
    _run(model, "idle", more="\n" + HEAD.replace("True", "action_pressed(96)") + "        jump\n")
    assert _find(model, "toujours").script == ("Garde", (1,))


def test_the_level_opened_exists_before_it_is_saved(staged, model) -> None:
    staged(data=scene(passages=[passage("Debut", next={"level": "Prison"})]))
    model.storage.path("level", "Prison").unlink()
    assert not [p.message for p in check(model) if "« Prison », introuvable" in p.message]


def test_a_level_leading_to_levels_without_end(staged, model) -> None:
    """The hand is never given back in this one either."""
    for (kind, name), content in cave(scenes={"retour": sends("Grotte", "Grotte")}, start="retour").items():
        model.storage.write(kind, name, content)
    assert [p.message for p in staged(data=sends("Prison", "Grotte")) if "Sortie" not in p.message] == [
        "Le niveau « Grotte » recommence sans fin, sans rendre la main."]


@pytest.mark.parametrize("track", [actor("c9", {"t": 1, "pos": None}),
                                   {"kind": "camera", "keys": [{"t": 1, "follow": "c9"}]}])
def test_a_character_missing_in_another_level(staged, model, track) -> None:
    def found(id: str) -> list[tuple]:
        for (kind, name), content in cave(entity(*COMPANION, id, None)).items():
            model.storage.write(kind, name, content)
        return said(staged(data=scene(track, level="Grotte")))
    assert found("c9") == []
    assert found("c1") == [(False, "La cinematique « evasion » utilise un personnage qui n'est plus dans le niveau "
                                   "« Grotte » : elle ne se jouera pas.", ("evasion", 1))]


def test_a_distance_that_action_never_reaches(model) -> None:
    text = "args:\n    loin: int = 96  # Distance\n\n" + HEAD.replace("True", "action_pressed($loin)") + "        jump\n"
    model.create_text("ai_script", "Levier", text)
    model.set_behaviour(2, "Levier")
    assert not [p for p in check(model) if "Action" in p.message]
    model.set_arguments(2, {"loin": 0})
    problem = _find(model, "Action")
    assert not problem.blocking and problem.entity == 2
    assert problem.message.endswith("ne repondra jamais a la touche Action : sa distance doit etre plus grande que 0.")


# ----- States ----- #
def test_a_state_without_effect_is_told(model, root) -> None:
    (root / "assets/ai_scripts/does.ai").write_text(
        "page:\n    condition: has_flag(SLOWED)\n    commands:\n        change_state HURTED add\n", encoding="utf-8")
    model.set_behaviour(0, "does")
    assert not _find(model, "L'etat « HURTED » n'a aucun effet.").blocking
    assert _find(model, "L'etat « SLOWED » n'a aucun effet.").script == ("does", (0,))


def test_a_state_asked_of_a_lever_is_told(model, root) -> None:
    (root / "assets/ai_scripts/does.ai").write_text(
        "page:\n    condition: True\n    commands:\n        change_state FREEZED add\n", encoding="utf-8")
    (root / "assets/blueprints/Levier.json").write_text(Path("assets/blueprints/Levier.json").read_text(encoding="utf-8"),
                                                        encoding="utf-8")
    rank = model.add_entity("Levier", 216, 264)
    model.set_behaviour(rank, "does")
    problem = _find(model, "n'a pas d'etats")
    assert problem.message == "« Levier » n'a pas d'etats : « Ajouter l'etat FREEZED » n'y fait rien."
    assert problem.entity == rank and not problem.blocking
    model.set_behaviour(rank, None)
    model.set_behaviour(0, "does")
    assert not any("d'etats" in one.message for one in check(model))


# ----- Images and signals ----- #
def _says(model, root, *scripts: str) -> list[int]:
    """Entities with these scripts, of a type with states and legs; their ranks."""
    ranks = []
    for i, text in enumerate(scripts):
        (root / f"assets/ai_scripts/s{i}.ai").write_text(text, encoding="utf-8")
        ranks.append(model.add_entity("TestAI", 216 + 48 * i, 264))
        model.set_behaviour(ranks[-1], f"s{i}")
    return ranks


def _page(condition: str, *lines: str) -> str:
    return f"page:\n    condition: {condition}\n    commands:\n" + "".join(f"        {line}\n" for line in lines) + "\n"


def test_signals_that_nobody_hears_or_sends(model, root) -> None:
    first, second = _says(model, root, _page("signal(b)", "send_signal a"), _page("signal(c)", "send_signal b"))
    assert _find(model, "Personne n'attend le signal « a ».").entity == first
    assert _find(model, "Personne n'envoie le signal « c ».").entity == second
    assert not any("« b »" in one.message for one in check(model))


def test_the_sender_alone_is_nobody(model, root) -> None:
    _says(model, root, _page("signal(a)", "send_signal a"))
    assert not _find(model, "Personne n'attend le signal « a ».").blocking
    _find(model, "Personne n'envoie le signal « a ».")


def test_a_signal_of_a_setting(model, root) -> None:
    says = "args:\n    nom: signal = x  # Signal\n\n"
    first, second = _says(model, root, says + _page("signal($nom)", "idle"), says + _page("True", "send_signal $nom"))
    assert not any("signal" in one.message for one in check(model))
    model.set_arguments(second, {"nom": "y"})
    assert {one.message for one in check(model) if "signal" in one.message} == {
        "Personne n'attend le signal « y ».", "Personne n'envoie le signal « x »."}


def test_a_signal_under_always(model, root) -> None:
    says = _page("True", "send_signal a")
    _says(model, root, says, _page("True", "idle") + _page("signal(a)", "idle"))
    message = _find(model, "de recevoir").message
    assert message.startswith("Une situation « toujours » empeche « ")
    assert message.endswith(" » de recevoir le signal « a » : placez-la plus bas.")


def test_always_that_vanishes_lets_the_signals_in(model, root) -> None:
    _says(model, root, _page("True", "send_signal a"), _page("True", "vanish") + _page("signal(a)", "reappear"))
    assert not any("toujours" in one.message for one in check(model))


def test_a_signal_in_an_if(model, root) -> None:
    _says(model, root, _page("True", "send_signal a"), _page("True", "if signal(a):", "    idle"))
    problem = _find(model, "Un signal ne se recoit que dans une situation.")
    assert problem.script == ("s1", (0, 0)) and not problem.blocking


def test_an_image_that_is_gone(model, root) -> None:
    _says(model, root, _page("True", "show_image perdue"))
    assert not _find(model, "L'image « perdue » est introuvable.").blocking


def test_who_cannot_turn_nor_walk(model, root) -> None:
    (root / "assets/blueprints/Levier.json").write_text(Path("assets/blueprints/Levier.json").read_text(encoding="utf-8"),
                                                        encoding="utf-8")
    _says(model, root, _page("True", "face_player", "set_pace 50"))
    assert not any("tourner" in one.message or "vitesse" in one.message for one in check(model))
    model.set_behaviour(model.add_entity("Levier", 400, 264), "s0")
    _find(model, "« Levier » ne peut pas se tourner.")
    _find(model, "« Levier » ne marche ni ne vole : sa vitesse ne change pas.")


def test_no_new_warning_on_the_shipped_levels() -> None:
    words = ("signal", "tourner", "ni ne vole", "n'a pas d'etats", "aucun effet")
    for name in ("Limites", "Mecaniques", "Lumiere", "Essais", "Introduction"):
        model = EditorModel(Storage())
        model.open_level(name)
        assert [one.message for one in check(model) if any(word in one.message for word in words)] == []


# ----- What is made ----- #
@pytest.mark.parametrize("line, message", [
    ("create_here Perdu", "Le type « Perdu » est introuvable."),
    ("create_here player", "« Joueur » ne peut pas etre cree."),
    ("launch Vole left 300", "« Oiseau » vole : il ne peut pas etre lance."),
    ("launch Levier left 300", "« Levier » n'a pas de vitesse : il ne peut pas etre lance.")])
def test_what_cannot_be_made_or_launched(model, root, line, message) -> None:
    folder = root / "assets/blueprints"
    (folder / "Levier.json").write_text(Path("assets/blueprints/Levier.json").read_text(encoding="utf-8"), encoding="utf-8")
    (folder / "Vole.json").write_text('{"label": "Oiseau", "components": ["Hitbox", "Velocity", "Fly"], "overrides": {}}',
                                      encoding="utf-8")
    _says(model, root, _page("True", line))
    problem = _find(model, message.split(" »")[1])
    assert not problem.blocking
    if "Joueur" not in message:
        assert problem.message == message


def test_a_place_to_make_something_in_a_wall_is_told(model, root) -> None:
    _says(model, root, _page("True", "create TestAI 2 2"))
    assert _find(model, "Une destination de").position == (2, 2)


def test_signals_of_what_is_made_count(model, root) -> None:
    (root / "assets/ai_scripts/enfant.ai").write_text(_page("signal(a)", "send_signal b"), encoding="utf-8")
    (root / "assets/blueprints/Enfant.json").write_text(
        '{"components": ["Hitbox", "AI"], "overrides": {"AI": {"name": "AIPageLogic", "script": "enfant", "args": {}}}}',
        encoding="utf-8")
    _says(model, root, _page("signal(b)", "send_signal a", "create_here Enfant"))
    assert not any("signal" in one.message for one in check(model))


def test_a_look_that_no_image_has_is_told(model, root) -> None:
    for name, looks in (("rouge", ["vif"]), ("bleu", ["ciel", "nuit"])):
        (root / f"assets/sprites/{name}.json").write_text(json.dumps(
            {"name": name, "image": f"{name}.png", "frame_width": 8, "frame_height": 8, "looks": looks}), encoding="utf-8")
        (root / f"assets/sprites/{name}.png").write_bytes(b"")
    _says(model, root, _page("True", "show_image rouge", "show_image bleu", "show_look nuit", "show_look vif", "show_look 0"))
    assert not any("apparence «" in one.message for one in check(model))
    _says(model, root, _page("True", "show_image rouge", "show_look nuit"))
    told = [one for one in check(model) if one.message == "L'apparence « nuit » n'est dans aucune image de cette entite."]
    assert told and not any(one.blocking for one in told)
