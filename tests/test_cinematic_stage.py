# -*- coding: utf-8 -*-

"""
tests.test_cinematic_stage
___________________________________________________________________________________________________
Description:
    A level put in the state of a scene at an instant, both ways, and given back to the game.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from copy import deepcopy

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs.assets_registry import AssetsRegistry
from game_libs.cinematic.script import CinematicError, parse, wave
from game_libs.cinematic.stage import STEP, Stage, maps_of, scenes_of
from game_libs.header import ComponentTypes as C
from game_libs.managers.audio import AudioManager
from game_libs.navigation import service

from .helpers_scene import (BARS, COMPANION, FLOOR_Y, HERO, STANDING, actor, entity, evasion, forget_prison,
                            open_prison, passage, run, scene)

pytestmark = pytest.mark.gpu


@pytest.fixture(autouse=True)
def setup(dm, monkeypatch, tmp_path):
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", str(tmp_path))
    yield
    forget_prison()
    AudioManager.shutdown()


def staged(session, data: dict | None = None) -> Stage:
    stage = Stage(session.level, parse("evasion", data or evasion()))
    stage.start(stage.cinematic.passages[0])
    return stage


def pos(session, id: str) -> tuple[float, float]:
    level = session.level
    return tuple(level.engine.get_component(level.find(id).eid, C.HITBOX).pos)


def get(session, id: str, component):
    return session.engine.get_component(session.level.find(id).eid, component)


IDLE = entity(*COMPANION, "e1", None)


def test_show_places_actors_and_camera() -> None:
    session = open_prison(IDLE)
    stage = staged(session)
    stage.show(1)
    assert pos(session, "e1") == (850, FLOOR_Y)
    assert tuple(get(session, "e1", C.NEXTPOSITION).value) == (850, FLOOR_Y)
    assert get(session, "e1", C.XDIRECTION).value == -1
    state = get(session, "e1", C.STATE)
    assert state.has_flag("WALKING") and state.has_flag("ON_GROUND")
    assert tuple(session.level.camera.pos) == (1230, 700) and session.level.camera_held
    stage.show(2.5)
    assert not state.has_flag("WALKING") and pos(session, "e1") == (500, FLOOR_Y)
    run(session, 0.5)
    assert pos(session, "e1") == (500, FLOOR_Y) and pos(session, "player") == (HERO[0], STANDING)


def test_going_back_gives_everything_back() -> None:
    session = open_prison(IDLE)
    before = deepcopy(session.level.tilemap.grid)
    data = evasion()
    data["passages"][0]["tracks"][2]["keys"].append({"t": 3, "visible": False, "sprite": "player", "facing": 1})
    stage, eid = staged(session, data), session.level.find("e1").eid
    sprite = session.level.find("e1").sprite
    stage.show(4)
    assert all(session.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS)
    assert eid in session.engine.absent and session.level.find("e1").sprite.name == "player"
    stage.show(0)
    assert session.level.tilemap.grid == before
    assert eid not in session.engine.absent and session.level.find("e1").sprite is sprite
    assert pos(session, "e1") == COMPANION and tuple(session.level.camera.pos) == (960, 700)


def test_only_actors_with_a_position_are_held() -> None:
    session = open_prison(entity(600, 200, "e1", None))
    stage = staged(session, scene(actor("e1", {"t": 0, "visible": True})))
    stage.show(0)
    assert not session.engine.held
    run(session, 0.5)
    assert pos(session, "e1")[1] > 200


def test_an_actor_waiting_for_its_first_key_stays() -> None:
    session = open_prison(entity(600, 200, "e1", None))
    stage = staged(session, scene(actor("e1", {"t": 2, "pos": [700, 200]})))
    stage.show(1)
    run(session, 0.5)
    assert pos(session, "e1") == (600, 200)


def test_release_gives_back_the_physics_and_the_script() -> None:
    script = ("page:\n    condition: True\n    commands:\n        set_variable begun True\n        wait 0.3\n"
              "        set_variable begun False\n        wait 60\n")
    session = open_prison(entity(*COMPANION, "e1"), scripts={"follow": script})
    memory = get(session, "e1", C.AI)._ai_state
    run(session, 1)
    assert memory["begun"] is False
    stage = staged(session, scene(actor("e1", {"t": 0, "pos": [600, 200]})))
    stage.show(1)
    stage.release()
    assert not session.engine.held and not session.level.camera_held
    run(session, 0.2)
    assert pos(session, "e1")[1] > 200 and memory["begun"] is True
    run(session, 1)
    stage = staged(session, scene(actor("e1", {"t": 0, "pos": [600, 200]})))
    stage.release(keep=session.level.find("e1").eid)
    run(session, 0.2)
    assert memory["begun"] is False


def test_an_actor_left_in_a_wall_is_moved_to_the_nearest_free_place() -> None:
    session = open_prison(IDLE)
    stage = staged(session, scene(actor("e1", {"t": 0, "pos": [600, 1180]})))
    stage.show(1)
    assert pos(session, "e1") == (600, 1180)
    stage.release()
    freed = pos(session, "e1")
    assert freed[0] == 600 and FLOOR_Y - STEP < freed[1] <= FLOOR_Y
    stage = staged(session, scene(actor("e1", {"t": 0, "pos": [90000, 500]})))
    stage.show(1)
    stage.release()
    assert pos(session, "e1") == freed                  # nothing free around: where it was


def test_the_companion_goes_through_opened_bars(monkeypatch) -> None:
    session = open_prison(start="", scenes={})
    run(session, 4)
    assert pos(session, "e1")[0] > 8 * 48 + 48
    stage = staged(session, scene({"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": BARS}]}))
    stage.show(1)
    stage.release()
    run(session, 6)
    assert pos(session, "e1")[0] < 300


def test_graphs_of_the_scenes_are_ready(monkeypatch) -> None:
    session = open_prison(start="evasion")
    built = []
    monkeypatch.setattr(service, "load_or_build", lambda *a, **k: built.append(a))
    from game_libs.ecs_core.physics import Body
    body = Body.from_engine(session.engine, session.level.find("e1").eid)
    closed = session.level.nav.graph_for(body)
    stage = staged(session)
    stage.show(4)
    opened = session.level.nav.graph_for(body)
    assert opened is not closed and not built
    stage.show(0)
    assert session.level.nav.graph_for(body) is closed and not built


@pytest.mark.parametrize("order", [("a", "b"), ("b", "a")])
def test_graphs_are_ready_whatever_the_order_of_the_scenes(monkeypatch, order) -> None:
    """Each scene opens a part of the bars, and what the other one did stays."""
    script = "page:\n    condition: line_of_sight()\n    commands:\n        cinematic a\n        cinematic b\n"
    halves = {"a": BARS[:12], "b": BARS[12:]}
    scenes = {name: scene({"kind": "tiles", "name": "x", "keys": [{"t": 1, "cells": cells}]})
              for name, cells in halves.items()}
    session = open_prison(IDLE, entity(1400, FLOOR_Y, "e2", "s"), scripts={"s": script}, scenes=scenes)
    built = []
    monkeypatch.setattr(service, "load_or_build", lambda *a, **k: built.append(a))
    from game_libs.ecs_core.physics import Body
    body = Body.from_engine(session.engine, session.level.find("e2").eid)
    for name in order:
        stage = staged(session, scenes[name])
        stage.show(2)
        stage.release()
        assert session.level.nav.graph_for(body) and not built


def test_scenes_of_a_level_are_found_in_its_scripts() -> None:
    inside = ("args:\n    what: str = b\npage:\n    condition: True\n    commands:\n        if line_of_sight():\n"
              "            cinematic a\n        else:\n            cinematic $what\n")
    session = open_prison(entity(600, FLOOR_Y, "e1", "s"), scripts={"s": inside}, start="evasion",
                          scenes={"a": evasion(), "b": evasion()})
    assert scenes_of(session.level) == ["evasion", "a", "b"]


@pytest.mark.parametrize("track", [actor("e9", {"t": 0, "pos": [1, 1]}),
                                   {"kind": "camera", "keys": [{"t": 0, "follow": "e9"}]}])
def test_unknown_actor(track) -> None:
    session = open_prison(IDLE)
    with pytest.raises(CinematicError, match="evasion"):
        staged(session, scene(track))
    assert not session.engine.held


def test_tiles_outside_or_unknown_are_left_out() -> None:
    session = open_prison(IDLE)
    before = deepcopy(session.level.tilemap.grid)
    staged(session, scene({"kind": "tiles", "name": "b", "keys": [
        {"t": 0, "cells": [[-1, 0, -1], [500, 3, -1], [2, 2, 9999], [2, 3, -7]]}]})).show(1)
    assert session.level.tilemap.grid == before


def test_a_level_with_a_damaged_scene_still_loads() -> None:
    session = open_prison(start="evasion", scenes={"evasion": {"level": "Prison"}})
    assert session.level.nav is not None
    AssetsRegistry.invalidate("cinematic", "evasion")


def test_the_camera_never_shows_the_outside() -> None:
    session = open_prison(IDLE)
    staged(session, scene({"kind": "camera", "keys": [{"t": 0, "follow": "player"}]})).show(1)
    assert tuple(session.level.camera.pos) == (960, 708)


def test_rewind_puts_everything_back() -> None:
    data = scene(actor("e1", {"t": 0, "pos": [300, 400], "anim": "jump", "facing": -1, "visible": False}),
                 {"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700]}]},
                 {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 0, "cells": BARS}]})
    level = open_prison().level
    engine, eid = level.engine, level.find("e1").eid

    def state():
        return (tuple(engine.get_component(eid, C.HITBOX).pos), engine.get_component(eid, C.STATE).flags,
                engine.get_component(eid, C.XDIRECTION).value, eid in engine.absent, eid in engine.held,
                tuple(level.camera.pos), level.camera_held, [row[:] for row in level.tilemap.grid])

    before = state()
    stage = Stage(level, parse("essai", data))
    for _ in range(2):
        stage.start(stage.cinematic.passages[0])
        stage.show(1)
        assert state() != before
        stage.rewind()
        assert state() == before


DOOR = {"kind": "tiles", "name": "Porte", "keys": [{"t": 1, "cells": [[2, 23, 0], [3, 23, 0], [20, 23, 0]]}]}


def test_the_hero_never_stays_absent() -> None:
    session = open_prison(IDLE)
    stage = staged(session, scene(actor("player", {"t": 0, "visible": False}), actor("e1", {"t": 0, "visible": False})))
    stage.show(1)
    hero, friend = session.level.player.eid, session.level.find("e1").eid
    assert session.engine.absent == {hero, friend}
    stage.release()
    assert session.engine.absent == {friend}


def test_who_has_no_track_is_not_walled_in() -> None:
    """A door closes on the hero and on another character."""
    session = open_prison(IDLE, entity(984, FLOOR_Y, "e2", None))
    stage = staged(session, scene(DOOR))
    stage.show(2)
    stage.release()
    tilemap = session.level.tilemap
    for id in ("player", "e2"):
        assert not tilemap.colliderect(get(session, id, C.HITBOX).rect)
    assert pos(session, "player") != HERO and pos(session, "e1") == COMPANION


# ----- Passages ----- #
def two(session, *second) -> Stage:
    data = scene(passages=[
        passage("A", actor("e1", {"t": 0, "pos": [600, FLOOR_Y]}), {"kind": "camera", "keys": [{"t": 0, "pos": [900, 700]}]},
                {"kind": "tiles", "name": "b", "keys": [{"t": 1, "cells": BARS}]}, next={"passage": "B"}),
        passage("B", *second)])
    stage = Stage(session.level, parse("s", data))
    stage.start(stage.cinematic.passages[0])
    stage.show(4)
    stage.start(stage.cinematic.passages[1])
    return stage


def test_the_next_passage_goes_on() -> None:
    session = open_prison(IDLE)
    before = [row[:] for row in session.level.tilemap.grid]
    stage = two(session)
    stage.show(0)
    e1 = session.level.find("e1").eid
    assert e1 in session.engine.held and pos(session, "e1") == (600, FLOOR_Y) and session.level.camera_held
    assert all(session.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS)
    stage.rewind()
    assert pos(session, "e1") == COMPANION and session.level.tilemap.grid == before and not session.engine.held


def test_everyone_is_given_back_at_the_end() -> None:
    session = open_prison(IDLE)
    stage = two(session, actor("player", {"t": 0, "pos": None}))
    stage.show(4)
    stage.release()
    assert not session.engine.held and not session.level.camera_held
    assert all(session.level.tilemap.grid[y][x] == -1 for x, y, _ in BARS)


def test_a_place_not_said_is_where_the_passage_starts() -> None:
    session = open_prison(IDLE)
    stage = two(session, actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [800, FLOOR_Y]}))
    stage.show(1)
    assert pos(session, "e1") == (700, FLOOR_Y)


def test_follow_gives_the_state_at_the_start_of_a_passage() -> None:
    session = open_prison(IDLE)
    stage = Stage(session.level, parse("s", scene(passages=[
        passage("A", actor("e1", {"t": 0, "pos": [600, FLOOR_Y]}, {"t": 4, "pos": [1000, FLOOR_Y]}), next={"passage": "B"}),
        passage("B")])))
    stage.follow((("A", 2),))
    stage.start(stage.cinematic.passage("B"))
    stage.show(0)
    assert pos(session, "e1") == (800, FLOOR_Y)


def test_maps_of_each_answer() -> None:
    """Two answers changing different tiles never happen together."""
    halves = (BARS[:12], BARS[12:])
    say = {"kind": "dialog", "keys": [{"t": 0, "dialog": "d", "answers": {"Oui": "A", "Non": "B"}}]}
    parts = [passage(name, {"kind": "tiles", "name": "x", "keys": [{"t": 0, "cells": cells}]})
             for name, cells in zip("AB", halves)]
    session = open_prison(IDLE, start="evasion", scenes={"evasion": scene(passages=[passage("Debut", say), *parts])})
    parts[0]["next"] = {"cinematic": "suite"}
    opened = [{(x, y) for x, y, _ in BARS if tilemap.grid[y][x] == -1} for tilemap in maps_of(session.level)]
    assert opened == [{(x, y) for x, y, _ in half} for half in halves]


# ----- Zoom and shake ----- #
def test_the_edges_are_nearer_when_zoomed() -> None:
    session = open_prison(IDLE)
    stage = Stage(session.level, parse("s", scene(
        {"kind": "camera", "keys": [{"t": 0, "pos": [0, 0], "zoom": 2, "shake": 0.5}]})))
    stage.start(stage.cinematic.passages[0])
    stage.show(1)
    camera = session.level.camera
    assert (tuple(camera.pos), camera.zoom, camera.shake, camera.wave) == ((480, 270), 2, 0.5, wave(1))
    stage.rewind()
    assert (camera.zoom, camera.shake) == (1, 0)
