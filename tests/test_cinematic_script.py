# -*- coding: utf-8 -*-

"""
tests.test_cinematic_script
___________________________________________________________________________________________________
Description:
    Scenes read from their file, and what they show at an instant.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.cinematic.script import (Cinematic, CinematicError, Shot, cuts, frame_at, last_music, links, parse,
                                        sounds_between, stops, wave, ways)

from . import helpers_scene as h

BASES = {"e1": (10.0, 20.0), "camera": (500.0, 400.0)}


def passage(*tracks: dict, length: float = 5):
    data = {"level": "Prison", "passages": [{"name": "Début", "length": length, "tracks": list(tracks)}]}
    return parse("evasion", data).passages[0]


def actor(*keys: dict) -> dict:
    return {"kind": "entity", "entity": "e1", "keys": list(keys)}


def at(track: dict, t: float):
    return frame_at(passage(track), t, BASES).actors["e1"]


# ----- Characters ----- #
def test_a_position_goes_from_key_to_key() -> None:
    line = actor({"t": 0, "pos": [0, 0]}, {"t": 2, "pos": [100, 0]})
    assert [at(line, t).pos for t in (0, 1, 2)] == [(0, 0), (50, 0), (100, 0)]
    smooth = actor({"t": 0, "pos": [0, 0]}, {"t": 2, "pos": [100, 0], "ease": "smooth"})
    assert at(smooth, 1).pos == (50, 0) and at(smooth, 0.5).pos[0] < 25


def test_step_and_after_the_last_key() -> None:
    step = actor({"t": 0, "pos": [0, 0]}, {"t": 2, "pos": [100, 0], "ease": "step"})
    assert at(step, 1.999).pos == (0, 0) and at(step, 2).pos == at(step, 4.5).pos == (100, 0)


def test_before_the_first_key_nothing_is_asked() -> None:
    late = at(actor({"t": 2, "pos": [100, 0], "visible": False, "sprite": "x", "facing": -1}), 1)
    assert (late.pos, late.visible, late.sprite, late.facing) == (None, None, None, None)


def test_a_key_here_is_the_place_at_the_start() -> None:
    line = actor({"t": 0, "pos": None}, {"t": 2, "pos": [30, 20]})
    assert at(line, 0).pos == (10, 20) and at(line, 1).pos == (20, 20)


def test_jump_makes_an_arc() -> None:
    jump = actor({"t": 0, "pos": [0, 300]}, {"t": 1, "pos": [400, 200], "ease": "jump"})
    ys = [at(jump, i / 100).pos[1] for i in range(101)]
    assert ys[0] == 300 and ys[-1] == 200
    assert min(ys) == pytest.approx(100, abs=1)         # 400 / 4 above the higher point
    assert at(jump, 0.5).pos[0] == 200


def test_animation_follows_the_movement() -> None:
    line = actor({"t": 1, "pos": [0, 300]}, {"t": 2, "pos": [100, 300]}, {"t": 3, "pos": [100, 300]},
                 {"t": 4, "pos": [200, 300], "ease": "jump"})
    assert [at(line, t).anim for t in (0, 1.5, 2.5, 3.1, 3.9, 4)] == \
        ["idle", "walk", "idle", "jump", "fall", "idle"]
    drop = actor({"t": 0, "pos": [0, 0]}, {"t": 1, "pos": [0, 90]})
    assert at(drop, 0.5).anim == "fall"
    told = actor({"t": 0, "pos": [0, 0], "anim": "crouch"}, {"t": 2, "pos": [100, 0]}, {"t": 1, "anim": None})
    assert at(told, 0.5).anim == "crouch" and at(told, 1.5).anim == "walk"


def test_facing_follows_the_movement_unless_told() -> None:
    line = actor({"t": 0, "pos": [100, 0]}, {"t": 1, "pos": [0, 0]}, {"t": 2, "facing": 1},
                 {"t": 3, "pos": [0, 0]}, {"t": 4, "pos": [-50, 0]})
    assert [at(line, t).facing for t in (0.5, 1.5, 2, 2.9, 3.5, 4.5)] == [-1, -1, 1, 1, -1, -1]


def test_the_latest_visible_and_sprite_stay() -> None:
    line = actor({"t": 0, "visible": False}, {"t": 1, "visible": True, "sprite": "player"})
    assert at(line, 0.5).visible is False and at(line, 3).visible is True and at(line, 3).sprite == "player"
    assert at(line, 3).pos is None


# ----- The rest ----- #
def test_tiles_add_up() -> None:
    scene = passage({"kind": "tiles", "name": "Barreaux", "keys": [
        {"t": 3, "cells": [[1, 2, -1], [1, 3, 4]]}, {"t": 4, "cells": [[1, 3, 5]]}]})
    assert frame_at(scene, 2.9, BASES).tiles == {}
    assert frame_at(scene, 3, BASES).tiles == {(1, 2): -1, (1, 3): 4}
    assert frame_at(scene, 5, BASES).tiles == {(1, 2): -1, (1, 3): 5}


def test_camera_moves_then_follows() -> None:
    scene = passage({"kind": "camera", "keys": [
        {"t": 1, "pos": None}, {"t": 2, "pos": [700, 400]}, {"t": 3, "follow": "e1"}]})
    shots = [frame_at(scene, t, BASES).camera for t in (0, 1.5, 2.5, 4)]
    assert shots == [None, Shot((600, 400), (600, 400), 0), Shot((700, 400), "e1", 0.5), Shot("e1", "e1", 0)]


def test_black_and_bars() -> None:
    scene = passage({"kind": "screen", "keys": [
        {"t": 0, "black": 1}, {"t": 0, "bars": 1}, {"t": 2, "black": 0}]})
    frame = frame_at(scene, 1, BASES)
    assert (frame.black, frame.bars) == (0.5, 1)
    nothing = frame_at(passage(), 1, BASES)
    assert (nothing.black, nothing.bars, nothing.camera, nothing.actors) == (0, 0, None, {})


def test_dialogs_stop_in_order() -> None:
    scene = passage({"kind": "dialog", "keys": [
        {"t": 3, "dialog": "c"}, {"t": 2, "dialog": "a"}, {"t": 2, "dialog": "b"}]})
    assert stops(scene) == [(2, "a"), (2, "b"), (3, "c")]


def test_sounds_are_heard_once() -> None:
    scene = passage({"kind": "sound", "keys": [
        {"t": 0, "bgm": "calm"}, {"t": 1, "se": "gate"}, {"t": 2, "bgm": "run", "bgs": ""}]})
    assert sounds_between(scene, -1, 0) == [("bgm", "calm")]
    assert sounds_between(scene, 0, 1) == [("se", "gate")] and sounds_between(scene, 1, 1.9) == []
    assert last_music(scene) == {"bgm": "run", "bgs": ""}


def test_cuts_are_the_moves_without_a_path() -> None:
    line = passage(actor({"t": 1, "pos": [0, 0]}, {"t": 2, "pos": [9, 0]}, {"t": 3, "pos": [500, 0], "ease": "step"}))
    assert [cuts(line, t - 0.5, t) for t in (0.5, 1, 2, 3, 4)] == [False, True, False, True, False]


def test_keys_are_sorted_and_the_length_reaches_them() -> None:
    line = passage(actor({"t": 7, "pos": [100, 0]}, {"t": 0, "pos": [0, 0]}), length=5)
    assert [key.t for key in line.tracks[0].keys] == [0, 7] and line.length == 7


def test_defaults() -> None:
    scene = parse("x", {"level": "Prison", "passages": [{"length": 1}]})
    assert (scene.name, scene.level, scene.replay, scene.passages[0].tracks) == ("x", "Prison", False, ())


GOOD = {"name": "a", "length": 1, "tracks": []}


def keyed(kind: str, key: object, **more) -> dict:
    return {"level": "P", "passages": [{**GOOD, "tracks": [{"kind": kind, "keys": [key], **more}]}]}


@pytest.mark.parametrize("damage", [
    [], {}, {"level": "P"}, {"level": "P", "passages": []}, {"level": 3, "passages": [GOOD]},
    {"level": "P", "passages": [{**GOOD, "length": 0}]}, {"level": "P", "passages": [{**GOOD, "length": "x"}]},
    {"level": "P", "passages": [{**GOOD, "length": float("nan")}]},
    {"level": "P", "passages": [{**GOOD, "tracks": {}}]},
    keyed("smoke", {"t": 0}), keyed("camera", 3), keyed("camera", {"t": -1, "pos": None}),
    keyed("camera", {"t": "1", "pos": None}), keyed("camera", {"t": 0, "pos": [1]}),
    keyed("camera", {"t": 0, "pos": [1, 2], "ease": "bounce"}), keyed("camera", {"t": 0, "follow": ""}),
    keyed("entity", {"t": 0}), keyed("entity", {"t": 0, "facing": 0}, entity="e1"),
    keyed("entity", {"t": 0, "anim": "dance"}, entity="e1"), keyed("entity", {"t": 0, "visible": 1}, entity="e1"),
    keyed("tiles", {"t": 0, "cells": [[1, 2]]}), keyed("tiles", {"t": 0, "cells": [[1, 2, "a"]]}),
    keyed("tiles", {"t": 0}), keyed("dialog", {"t": 0}), keyed("dialog", {"t": 0, "dialog": ""}),
    keyed("sound", {"t": 0, "se": 4}), keyed("screen", {"t": 0, "black": 2}), keyed("screen", {"t": 0, "bars": True}),
])
def test_damaged_file(damage) -> None:
    with pytest.raises(CinematicError, match="« evasion »"):
        parse("evasion", damage)


def test_loaded_by_the_registry(tmp_path, monkeypatch) -> None:
    assert AssetsRegistry.list_all_assets()["cinematic"] == AssetsRegistry.list_assets("cinematic")
    monkeypatch.chdir(tmp_path)
    assert AssetsRegistry.list_assets("cinematic") == []
    AssetsRegistry.set_memory("cinematic", "x", {"level": "A", "passages": [GOOD]})
    assert AssetsRegistry.load_cinematic("x").level == "A"
    AssetsRegistry.set_memory("cinematic", "x", {"level": "B", "passages": [GOOD]})
    assert AssetsRegistry.load_cinematic("x").level == "B"
    AssetsRegistry.clear_memory()
    with pytest.raises(OSError):
        AssetsRegistry.load_cinematic("x")


# ----- Passages ----- #
def branching() -> Cinematic:
    say = {"kind": "dialog", "keys": [{"t": 2, "dialog": "d", "answers": {"Oui": "Aider", "Non": "Fuir"}}]}
    return parse("s", h.scene(passages=[h.passage("Début", say), h.passage("Aider", next={"passage": "Fin"}),
                                      h.passage("Fuir", next={"passage": "Fin"}), h.passage("Fin"), h.passage("Perdu")]))


def test_ways() -> None:
    s = branching()
    assert ways(s, "Début") == [()]
    assert ways(s, "Aider") == [(("Début", 2),)]
    assert ways(s, "Fin") == [(("Début", 2), ("Aider", 4)), (("Début", 2), ("Fuir", 4))]
    assert ways(s, "Perdu") == []


def test_ways_of_a_loop_end() -> None:
    s = parse("s", h.scene(passages=[h.passage("A", next={"passage": "B"}), h.passage("B", next={"passage": "A"})]))
    assert ways(s, "B") == [(("A", 4),)] and ways(s, "A") == [()]


@pytest.mark.parametrize("passages", [
    [h.passage("A"), h.passage("A")],
    [h.passage("A", next={"passage": "Z"})],
    [h.passage("A", {"kind": "dialog", "keys": [{"t": 0, "dialog": "d", "answers": {"Oui": "Z"}}]})],
    [h.passage("A", next={"map": "x"})]])
def test_links_that_cannot_be_followed(passages) -> None:
    with pytest.raises(CinematicError, match="« s »"):
        parse("s", h.scene(passages=passages))


def test_a_passage_starts_from_what_the_last_one_left() -> None:
    first = parse("s", h.scene(
        h.actor("e1", {"t": 0, "pos": [10, 20]}, {"t": 1, "pos": [90, 20], "anim": "crouch", "visible": False}),
        {"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": [[1, 1, -1], [2, 1, -1]]}]},
        {"kind": "screen", "keys": [{"t": 1, "black": 1, "bars": 0.5}]},
        {"kind": "camera", "keys": [{"t": 0, "pos": [5, 6]}]})).passages[0]
    left = frame_at(first, 4, {})
    second = parse("s", h.scene(
        h.actor("e1", {"t": 1, "facing": -1}),
        {"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": [[2, 1, 7]]}]},
        {"kind": "screen", "keys": [{"t": 2, "black": 0}]})).passages[0]
    now = frame_at(second, 0, {}, left)
    assert now.actors["e1"].pos == (90, 20) and now.actors["e1"].anim == "crouch"
    assert now.actors["e1"].facing == 1 and now.actors["e1"].visible is False
    assert (now.black, now.bars, now.camera) == (1, 0.5, left.camera)
    end = frame_at(second, 4, {}, left)
    assert end.actors["e1"].facing == -1 and end.tiles == {(1, 1): -1, (2, 1): 7} and (end.black, end.bars) == (0, 0.5)


def test_who_has_no_track_in_a_passage_stays() -> None:
    left = frame_at(parse("s", h.scene(h.actor("e1", {"t": 0, "pos": [1, 2]}))).passages[0], 4, {})
    assert frame_at(parse("s", h.scene()).passages[0], 0, {}, left).actors["e1"].pos == (1, 2)


def test_a_pose_is_given_up_when_asked() -> None:
    left = frame_at(parse("s", h.scene(h.actor("e1", {"t": 0, "pos": [1, 2], "anim": "crouch"}))).passages[0], 4, {})
    free = parse("s", h.scene(h.actor("e1", {"t": 1, "anim": None}))).passages[0]
    assert [frame_at(free, t, {}, left).actors["e1"].anim for t in (0, 1)] == ["crouch", "idle"]


# ----- Zoom, shake, next level ----- #
def lens(*keys: dict) -> dict:
    return {"kind": "camera", "keys": list(keys)}


def test_zoom_and_shake_glide() -> None:
    part = passage(lens({"t": 1, "zoom": 1, "shake": 0}, {"t": 3, "zoom": 2, "shake": 1}))
    assert [frame_at(part, t, BASES).zoom for t in (0, 1, 2, 3, 4)] == [1, 1, 1.5, 2, 2]
    middle = frame_at(part, 2, BASES)
    assert middle.shake == 0.5 and middle.camera is None


def test_zoom_does_not_move_the_camera() -> None:
    part = passage(lens({"t": 0, "pos": [0, 0]}, {"t": 1, "zoom": 2}, {"t": 2, "pos": [100, 0]}))
    assert frame_at(part, 1, BASES).camera.start == (50, 0)


def test_a_passage_keeps_the_zoom_of_the_last_one() -> None:
    left = frame_at(passage(lens({"t": 0, "zoom": 2, "shake": 1})), 4, BASES)
    now = frame_at(passage(), 0, BASES, left)
    assert (now.zoom, now.shake) == (2, 1)


@pytest.mark.parametrize("key", [{"zoom": 0.9}, {"zoom": 3.1}, {"zoom": "2"}, {"shake": 1.5}])
def test_zoom_out_of_reach(key) -> None:
    with pytest.raises(CinematicError, match="« evasion »"):
        passage(lens({"t": 0, **key}))


def test_a_passage_may_lead_to_a_level() -> None:
    part = parse("s", h.scene(passages=[h.passage("A", next={"level": "Grotte"})])).passages[0]
    assert part.next == ("level", "Grotte") and links(part) == []


def test_the_shake_depends_on_the_instant_only() -> None:
    waves = [wave(t / 20) for t in range(200)]
    assert waves == [wave(t / 20) for t in range(200)] and len(set(waves)) > 15
    assert all(abs(x) <= 1 and abs(y) <= 1 for x, y in waves)


def test_a_sudden_zoom_is_a_cut() -> None:
    part = passage(lens({"t": 1, "zoom": 1}, {"t": 2, "zoom": 2}, {"t": 3, "zoom": 3, "ease": "step"}))
    assert [cuts(part, t - 0.05, t) for t in (1, 2, 3)] == [True, False, True]
