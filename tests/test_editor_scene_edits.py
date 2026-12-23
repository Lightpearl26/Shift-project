# -*- coding: utf-8 -*-

"""
tests.test_editor_scene_edits
___________________________________________________________________________________________________
Description:
    Changes of the key points of a scene, on its data.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.cinematic.script import parse

# import editor
from editor import scene_edits as edits
from editor.scene_edits import (add_track, arrives, copy_keys, drop, find_track, last_value, length, move_keys,
                                new_scene, paste_keys, put, remove_keys, remove_track, set_length, slides, tidy, tracks)
from .helpers_scene import choice_scene, passage, scene as scene_of

HERE = {"t": 0, "pos": None}


@pytest.fixture
def scene() -> dict:
    data = new_scene("Prison")["passages"][0]
    assert add_track(data, "entity", "e1") == 0
    return data


def keys(data: dict, track: int = 0) -> list[dict]:
    return tracks(data)[track]["keys"]


def test_a_new_scene_can_be_played() -> None:
    assert parse("x", new_scene("Prison")).level == "Prison"


def test_tracks_are_not_doubled(scene) -> None:
    assert add_track(scene, "camera") == 1 and add_track(scene, "camera") == 1
    assert add_track(scene, "entity", "e2") == 2 and add_track(scene, "entity", "e1") == 0
    assert add_track(scene, "tiles", "Barreaux") == 3 and find_track(scene, "tiles", "Barreaux") == 3
    remove_track(scene, 0)
    assert find_track(scene, "entity", "e1") is None and find_track(scene, "camera") == 0


def test_putting_a_key_twice_changes_it(scene) -> None:
    put(scene, 0, 0, {"pos": [1, 2]})
    put(scene, 0, 0, {"facing": 1}, "smooth")
    put(scene, 0, 0.0004, {"pos": [3, 4]})
    assert keys(scene) == [{"t": 0, "pos": [3, 4], "facing": 1, "ease": "smooth"}]
    put(scene, 0, 0, {}, "linear")
    assert "ease" not in keys(scene)[0]


def test_first_position_starts_from_the_place(scene) -> None:
    put(scene, 0, 1, {"facing": -1})
    assert len(keys(scene)) == 1
    put(scene, 0, 2, {"pos": [5, 6]})
    assert keys(scene) == [HERE, {"t": 1, "facing": -1}, {"t": 2, "pos": [5, 6]}]
    remove_keys(scene, {(0, 0)})
    put(scene, 0, 3, {"pos": [7, 6]})
    assert [key["t"] for key in keys(scene)] == [1, 2, 3]


def test_the_camera_has_one_target(scene) -> None:
    camera = add_track(scene, "camera")
    put(scene, camera, 0, {"pos": [1, 1]})
    put(scene, camera, 0, {"follow": "e1"})
    assert keys(scene, camera) == [{"t": 0, "follow": "e1"}]
    put(scene, camera, 0, {"pos": [1, 1]})
    assert keys(scene, camera) == [{"t": 0, "pos": [1, 1]}]


def test_moving_stops_at_zero(scene) -> None:
    put(scene, 0, 1, {"pos": [1, 1]})
    put(scene, 0, 3, {"pos": [3, 3]})
    remove_keys(scene, {(0, 0)})
    assert move_keys(scene, {(0, 1), (0, 3)}, -5) == {(0, 0), (0, 2)}
    assert [key["t"] for key in keys(scene)] == [0, 2]


def test_a_key_moved_on_another_completes_it(scene) -> None:
    put(scene, 0, 0, {"pos": [0, 0]})
    put(scene, 0, 1, {"facing": 1, "anim": "dash"})
    put(scene, 0, 2, {"pos": [2, 2], "facing": -1})
    assert move_keys(scene, {(0, 1)}, 1) == {(0, 2)}
    assert keys(scene)[1:] == [{"t": 2, "pos": [2, 2], "facing": 1, "anim": "dash"}]


def test_moving_together_keeps_every_key(scene) -> None:
    for t in (0, 1, 2):
        put(scene, 0, t, {"pos": [t, t]})
    assert move_keys(scene, {(0, 0), (0, 1), (0, 2)}, 1) == {(0, 1), (0, 2), (0, 3)}
    assert [key["pos"] for key in keys(scene)] == [[0, 0], [1, 1], [2, 2]]


def test_copy_and_paste(scene) -> None:
    camera = add_track(scene, "camera")
    put(scene, 0, 1, {"facing": 1})
    put(scene, camera, 2, {"follow": "e1"})
    copied = copy_keys(scene, {(0, 1), (camera, 2)})
    assert paste_keys(scene, copied, 4) == {(0, 4), (camera, 5)}
    assert keys(scene)[-1] == {"t": 4, "facing": 1} and keys(scene, camera)[-1] == {"t": 5, "follow": "e1"}
    remove_track(scene, 0)
    assert paste_keys(scene, copied, 0) == {(1, 0), (0, 1)}


def test_length_reaches_the_last_key(scene) -> None:
    assert length(scene) == 5
    set_length(scene, 2)
    put(scene, 0, 3.5, {"facing": 1})
    assert length(scene) == 3.5
    set_length(scene, 1)
    assert length(scene) == 3.5
    set_length(scene, 10)
    assert length(scene) == 10


def test_keys_at_the_same_instant_are_one_or_apart() -> None:
    data = new_scene("Prison")
    data["passages"][0]["tracks"] = [
        {"kind": "sound", "keys": [{"t": 3, "bgm": "b"}, {"t": 1, "se": "a", "note": 1}, {"t": 3, "bgs": ""}]},
        {"kind": "dialog", "keys": [{"t": 2, "dialog": "a"}, {"t": 2, "dialog": "b"}]}]
    before = str(data)
    found = tidy(data)
    assert str(data) == before
    assert keys(found["passages"][0]) == [{"t": 1, "se": "a", "note": 1}, {"t": 3, "bgm": "b", "bgs": ""}]
    assert keys(found["passages"][0], 1) == [{"t": 2, "dialog": "a"}, {"t": 2.001, "dialog": "b"}]


def test_removing_a_value_keeps_the_others(scene) -> None:
    put(scene, 0, 0, {"facing": 1, "anim": "walk", "futur": 3}, "smooth")
    drop(scene, 0, 0, ["anim"])
    assert keys(scene) == [{"t": 0, "facing": 1, "futur": 3, "ease": "smooth"}]
    drop(scene, 0, 0, ["facing", "futur"])
    drop(scene, 0, 0, ["facing"])
    assert keys(scene) == []


def test_values_in_force_and_ways(scene) -> None:
    put(scene, 0, 0, {"pos": [0, 0], "anim": "idle"})
    put(scene, 0, 2, {"pos": [9, 0]}, "step")
    put(scene, 0, 3, {"pos": [9, 0]})
    put(scene, 0, 4, {"pos": [20, 0], "anim": None})
    assert [last_value(scene, 0, t, "pos") for t in (0, 1.9, 2)] == [[0, 0], [0, 0], [9, 0]]
    assert last_value(scene, 0, 3, "anim") == "idle" and last_value(scene, 0, 4, "anim") is None
    assert slides(tracks(scene)[0]) == [(3, 4)]
    assert [arrives(scene, 0, t) for t in (0, 2, 3, 4, 5)] == [False, True, True, True, False]


# ----- Passages ----- #
def first_answers(whole: dict) -> dict:
    return whole["passages"][0]["tracks"][0]["keys"][0].get("answers", {})


def test_rename_and_remove_follow_the_links() -> None:
    whole = choice_scene()
    whole["passages"][0]["next"] = {"passage": "Aider"}
    edits.rename_passage(whole, "Aider", "Secours")
    assert first_answers(whole) == {"Oui": "Secours"} and whole["passages"][0]["next"] == {"passage": "Secours"}
    edits.remove_passage(whole, "Secours")
    assert first_answers(whole) == {} and [p["name"] for p in whole["passages"]] == ["Debut"]
    assert "next" not in whole["passages"][0] and parse("x", whole)


def test_a_scene_of_the_same_name_keeps_its_link() -> None:
    whole = scene_of(passages=[passage("Debut", next={"cinematic": "Aider"}), passage("Aider")])
    edits.rename_passage(whole, "Aider", "Secours")
    edits.remove_passage(whole, "Secours")
    assert whole["passages"][0]["next"] == {"cinematic": "Aider"}


def test_names_of_new_passages() -> None:
    whole = new_scene("Prison")
    assert [edits.add_passage(whole, name) for name in (None, None, "Oui", "Oui")] == [
        "Passage 2", "Passage 3", "Oui", "Oui 2"]
    assert parse("x", whole).passages[-1].length == 5


def test_links_of_a_passage() -> None:
    whole = choice_scene()
    start = edits.passage_of(whole, "Debut")
    edits.link_answer(start, 0, 2, "Non", "Aider")
    assert first_answers(whole) == {"Oui": "Aider", "Non": "Aider"}
    edits.link_answer(start, 0, 2, "Oui", None)
    edits.link_answer(start, 0, 2, "Non", None)
    assert "answers" not in start["tracks"][0]["keys"][0]
    edits.set_next(start, ("cinematic", "suite"))
    assert start["next"] == {"cinematic": "suite"}
    edits.set_next(start, None)
    assert "next" not in start
