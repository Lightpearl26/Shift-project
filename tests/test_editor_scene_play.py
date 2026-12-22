# -*- coding: utf-8 -*-

"""
tests.test_editor_scene_play
___________________________________________________________________________________________________
Description:
    A scene played in its tab, seen through the camera of the game, and started with F5.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import numpy as np
import pytest
import pyvkgame as pv
from pyvkgame import keys

# import game_libs
from game_libs import config
from game_libs.assets_registry import AssetsRegistry
from game_libs.cinematic.script import parse, wave
from game_libs.cinematic.stage import Stage
from game_libs.ecs_core.engine import Engine
from game_libs.managers.audio import AudioManager
from game_libs.managers.display import DisplayManager
from game_libs.rendering.level_renderer import LevelRenderer
from game_libs.cinematic.overlay import draw_overlay

# import editor
from editor import scene_edits as edits

from .helpers_scene import (COMPANION, FLOOR_Y, Hands, actor, answer, asks, cave, entity, evasion, forget_prison, open_prison,
                            passage, run, scene, to_choice)
from .test_editor_entity_panels import _click, _name, _pick
from .test_editor_scene import branches, places, stage, two_ways    # noqa: F401 (fixtures)

pytestmark = pytest.mark.gpu


@pytest.fixture
def heard(monkeypatch) -> list:
    """Sounds asked to the audio manager, in order."""
    found = []
    for name in ("play_se", "play_bgm", "play_bgs"):
        monkeypatch.setattr(AudioManager, name, lambda sound, *args, name=name, **kwargs: found.append((name, sound)))
    monkeypatch.setattr(AudioManager, "stop_bgm", lambda *args, **kwargs: found.append(("stop_bgm",)))
    return found


def wait(app, seconds: float) -> None:
    """Let the scene go on, by steps of 1/20 s."""
    for _ in range(round(seconds * 20)):
        app.scene.update(0.05)


# ----- On the spot ----- #
def test_play_on_the_spot(stage, heard, monkeypatch) -> None:  # noqa: F811
    app = stage()
    before = app.model.level.state
    _click(app, "scene:play")
    assert app.scene.playing and app.scene.game_view
    texts, label = [], app.ui.label
    monkeypatch.setattr(app.ui, "label", lambda rect, text, **k: (texts.append(text), label(rect, text, **k)))
    app.drive.frame()
    assert "Les comportements ne jouent pas : F5 montre la vraie partie." in texts
    wait(app, 1)
    assert app.scene.cursor == pytest.approx(1, abs=0.2) and heard == []
    wait(app, 3)
    assert app.scene.cursor == 2 and app.scene.talk.active
    app.drive.key(keys.SPACE)
    app.drive.key(keys.SPACE)
    assert app.scene.talk.active and app.scene.talk._lines == ["Sors-moi de la !"]
    x, y = app.viewport.rect.center
    app.drive.click(x, y)
    app.drive.click(x, y)
    assert not app.scene.talk.active and app.scene.playing
    wait(app, 1.2)
    assert heard == [("play_se", "gate"), ("play_bgm", "run")]
    assert app.scene.level.tilemap.grid[10][8] == -1 and app.level.tilemap.grid[10][8] == 0
    wait(app, 2)
    assert not app.scene.playing and app.scene.cursor == 4 and heard[-1] == ("stop_bgm",)
    assert app.model.level.state == before and not app.model.dirty
    _click(app, "scene:play")
    assert app.scene.playing and app.scene.cursor < 1


def test_play_from_the_cursor(stage, heard) -> None:   # noqa: F811
    app = stage()
    app.scene.move_cursor(3)
    app.scene.play()
    assert heard == [("play_se", "gate"), ("play_bgm", "run")]
    app.scene.pause()
    heard.clear()
    app.scene.move_cursor(3.1)
    app.scene.play()
    wait(app, 0.5)
    assert heard == [] and app.scene.talk is None


def test_stop_goes_back_to_the_start(stage, heard) -> None:    # noqa: F811
    app = stage()
    for stop in (lambda: app.drive.key(keys.ESCAPE), lambda: _click(app, "scene:stop")):
        app.scene.play()
        wait(app, 2.2)
        assert app.scene.talk.active
        stop()
        assert not app.scene.playing and app.scene.cursor == 0 and not app.scene.talk.active
        assert ("stop_bgm",) in heard
    app.scene.play()
    app.open_tab("scenery")
    assert not app.scene.playing


def test_a_change_while_playing_stops(stage) -> None:   # noqa: F811
    app = stage()
    app.model.move_player(300, FLOOR_Y)
    app.scene.play()
    app.drive.frame()
    app.drive.ctrl("z")
    assert not app.scene.playing and not app.model.dirty


def test_dialog_that_does_not_exist(stage) -> None:     # noqa: F811
    app = stage(scenes={"evasion": scene({"kind": "dialog", "keys": [{"t": 0.5, "dialog": "absent"}]}, length=1)})
    app.scene.play()
    wait(app, 2)
    assert not app.scene.playing and app.scene.cursor == 1 and app.scene.name == "evasion"


def test_changed_dialog_is_said_as_it_is(stage) -> None:       # noqa: F811
    app = stage()
    app.model.set_text("dialog", "evasion", '<dialog "evasion">\n<paragraph "Mia">\nVite !\n</paragraph>\n</dialog>\n',
                       "x")
    app.scene.move_cursor(2)
    app.scene.play()
    wait(app, 0.1)
    assert (app.scene.talk._speaker, app.scene.talk._lines) == ("Mia", ["Vite !"])


# ----- Through the camera ----- #
@pytest.mark.parametrize("lens", [{}, {"zoom": 1.5}, {"zoom": 2, "shake": 1, "pos": [960, 950]}])
def test_seen_through_the_camera(stage, renderer, lens) -> None:     # noqa: F811
    data = scene({"kind": "camera", "keys": [{"t": 0, "pos": [960, 660], **lens}, {"t": 2, "pos": [1100, 978]}]},
                 actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [900, FLOOR_Y]}),
                 {"kind": "screen", "keys": [{"t": 0, "black": 0.5, "bars": 0}, {"t": 1, "black": 0, "bars": 1}]})
    app = stage(scenes={"evasion": data})
    _click(app, "scene:camera")
    assert app.scene.game_view and not app.scene.playing
    for t in (0, 0.55, 1.5):
        app.scene.move_cursor(t)
        app.drive.frame()
        level = AssetsRegistry.load_level("Prison", Engine(), nav=False)
        game = Stage(level, parse("evasion", data))
        game.start(game.cinematic.passages[0])
        frame = game.show(t)
        seen = pixels(app, lambda gfx: gfx.draw_image(app.viewport._game, 0, 0))
        LevelRenderer._last_camera = None

        def draw(gfx) -> None:
            LevelRenderer.render(gfx, level, 1.0)
            with gfx.ui():
                draw_overlay(gfx, config.CAMERA_SIZE, frame.black, frame.bars, 0)
        assert np.abs(seen.astype(int) - pixels(app, draw)).max() <= 1
        assert len(np.unique(seen)) > 3


def pixels(app, draw) -> np.ndarray:
    """What draw(gfx) shows in a window as large as the game."""
    DisplayManager.set_canvas(config.WINDOW_SIZE)
    assert DisplayManager.begin_frame()
    draw(DisplayManager.gfx)
    DisplayManager.gfx.end()
    image = DisplayManager.renderer.end_frame(capture=True)[..., :3].copy()
    DisplayManager.set_canvas(app.canvas_size())
    return image


def test_the_view_of_the_camera_cannot_be_dragged(stage) -> None:     # noqa: F811
    app = stage()
    _click(app, "scene:camera")
    x, y = app.viewport.rect.center
    before = app.viewport.x, app.viewport.y, app.viewport.zoom
    app.drive.press(x, y)
    app.drive.move(x + 50, y + 50)
    app.drive.scroll(1)
    app.drive.release()
    assert (app.viewport.x, app.viewport.y, app.viewport.zoom) == before and not app.model.dirty
    assert app.scene.tool.cells is None


# ----- F5 ----- #
def played(app, at=None):
    """The scene playing after a few ticks of the game."""
    assert app.play.start(at)
    app.drive.frame(2)
    app.play.session.update(0.06)
    scene = app.play.session.cinematic
    app.play.stop()
    return scene and scene.name


def test_f5_plays_the_scene_as_in_the_game(stage) -> None:     # noqa: F811
    app = stage(start="evasion")
    assert played(app) == "evasion"
    assert played(app, at=(600, FLOOR_Y)) is None
    app.drive.frame()
    _click(app, "play_scenes")
    assert app.play.scenes is False and played(app) is None
    app.drive.frame()
    _click(app, "play_scenes")
    assert played(app) == "evasion" and app.scene.name == "evasion"
    assert app.model.level.data["cinematic"] == "evasion"


def test_f5_plays_changes_not_saved(stage) -> None:    # noqa: F811
    app = stage(start="evasion")
    app.scene.edit_scene("x", lambda data: data.update(replay=True))
    app.play.start()
    app.drive.frame(2)
    app.play.session.update(0.06)
    assert app.play.session.cinematic.replay
    app.play.stop()
    app.drive.frame()
    assert app.scene.whole["replay"] and places(app.scene.level)["e1"]


# ----- Answers ----- #
def playing_to_choice(app):
    """The scene played until the player has to answer."""
    app.scene.play()
    for _ in range(200):
        app.scene.update(0.05)
        if app.scene.talk is not None and app.scene.talk.choosing:
            break
    wait(app, 0.5)
    app.drive.frame()
    assert app.scene.talk.choosing
    return app


def answer_on_map(app, text: str) -> tuple[float, float]:
    """Point of the window showing an answer."""
    talk, place = app.scene.talk, app.viewport.game_place()
    box = talk.answer_places(config.CAMERA_SIZE)[talk.options.index(text)]
    scale = place.w / config.CAMERA_SIZE[0]
    return place.x + box.center[0] * scale, place.y + box.center[1] * scale


def test_answer_with_the_mouse_shows_its_passage(branches) -> None:    # noqa: F811
    app = playing_to_choice(branches())
    app.drive.click(*answer_on_map(app, "Oui"))
    wait(app, 0.2)
    assert app.scene.playing and app.scene.shown == "Aider" and 0 < app.scene.cursor < 0.5


def test_answer_with_the_keyboard(branches) -> None:   # noqa: F811
    app = playing_to_choice(branches())
    app.drive.key(keys.DOWN)
    app.drive.key(keys.SPACE)
    wait(app, 0.2)
    assert app.scene.talk.answers == ["Non"]
    assert app.scene.shown == "Debut" and app.scene.playing and app.scene.cursor > 2


def test_a_click_beside_the_answers_does_not_answer(branches) -> None:         # noqa: F811
    app = playing_to_choice(branches())
    place = app.viewport.game_place()
    app.drive.click(place.x + 5, place.y + 5)
    assert app.scene.talk.answers == [] and app.scene.playing


def test_the_end_of_a_passage_goes_on(two_ways) -> None:       # noqa: F811
    app = two_ways()
    app.scene.show_passage("Aider")
    app.scene.play()
    wait(app, 4.3)
    assert app.scene.shown == "Fin" and app.scene.playing


@pytest.mark.parametrize("first, second", [("Aider", "Fuir"), ("Fuir", "Aider")])
def test_the_passage_reached_starts_from_the_way_played(two_ways, first, second) -> None:      # noqa: F811
    app = two_ways(first, second)
    app.scene.show_passage("Fuir")
    app.scene.play()
    wait(app, 4.3)
    assert app.scene.shown == "Fin" and places(app.scene.level)["e1"][0][0] == 300


def test_rewind_goes_back_to_where_play_started(two_ways) -> None:     # noqa: F811
    app = playing_to_choice(two_ways())
    app.drive.click(*answer_on_map(app, "Oui"))
    app.scene.rewind()
    assert app.scene.shown == "Debut" and app.scene.cursor == 0
    app.scene.show_passage("Fin")
    app.scene.rewind()
    assert app.scene.shown == "Fin"


def test_passages_in_a_loop_go_on(stage) -> None:      # noqa: F811
    app = stage(scenes={"evasion": scene(passages=[passage("Debut", length=1, next={"passage": "Tour"}),
                                                   passage("Tour", length=1, next={"passage": "Debut"})])})
    app.scene.play()
    seen = []
    for _ in range(70):
        app.scene.update(0.05)
        seen.append(app.scene.shown)
    assert app.scene.playing and [name for name, last in zip(seen, [None, *seen]) if name != last] == [
        "Debut", "Tour", "Debut", "Tour"]


def test_sounds_at_the_start_of_the_next_passage(stage, heard) -> None:        # noqa: F811
    app = stage(scenes={"evasion": scene(passages=[
        passage("Debut", length=1, next={"passage": "Suite"}),
        passage("Suite", {"kind": "sound", "keys": [{"t": 0, "se": "gate"}]})])})
    app.scene.play()
    wait(app, 1.5)
    assert heard == [("play_se", "gate")]


def test_a_scene_that_follows_is_announced(branches) -> None:  # noqa: F811
    app = branches(others=["suite"])
    app.scene.show_passage("Aider")
    app.scene.edit("x", lambda data: edits.set_next(data, ("cinematic", "suite")))
    app.scene.play()
    wait(app, 4.5)
    assert not app.scene.playing and app.message == "La cinematique « suite » prend la suite."


def test_the_editor_and_the_game_show_the_same(stage, monkeypatch) -> None:    # noqa: F811
    """Same places, tiles, black and camera one second into the passage of the answer."""
    from .helpers_scene import choice_scene
    data = choice_scene()
    data["passages"][0]["tracks"].append({"kind": "camera", "keys": [{"t": 0, "pos": [1500, 700]}]})
    app = playing_to_choice(stage(scenes={"evasion": data}))
    app.drive.click(*answer_on_map(app, "Oui"))
    app.scene.pause()
    app.scene.move_cursor(1)
    app.scene.sync()
    level = app.scene.level
    edited = places(level), [row[:] for row in level.tilemap.grid], app.scene.frame.black, tuple(level.camera.pos)
    hands = Hands(monkeypatch)
    try:
        session = open_prison(start="evasion", scenes={"evasion": data})
        to_choice(session, hands)
        answer(session, hands, "Oui")
        while session.cinematic.passage.name != "Aider" or session.cinematic.t < 1 - 1e-6:
            assert session.cinematic.active
            run(session, 0.05)
        level = session.level
        played = places(level)
        assert session.cinematic.t == pytest.approx(1, abs=0.06)
        assert played["e1"][0] == pytest.approx(edited[0]["e1"][0], abs=12)
        assert played["e1"][1:] == edited[0]["e1"][1:]
        assert level.tilemap.grid == edited[1] and session.cinematic.black == pytest.approx(edited[2], abs=0.03)
        assert tuple(level.camera.pos) == edited[3]
    finally:
        forget_prison()


# ----- Start of the level ----- #
def test_start_scene_of_the_level(stage) -> None:      # noqa: F811
    app = stage(opened=None, scenes={"autre": scene(level="Tests"), "evasion": evasion()})
    app.open_tab("scenery")
    app.drive.frame()
    _pick(app, "start_scene", 1)
    assert app.model.level.data["cinematic"] == "evasion"
    _click(app, "start_scene:open")
    assert (app.tab, app.scene.name) == ("scenes", "evasion")
    app.open_tab("scenery")
    app.drive.frame()
    _pick(app, "start_scene", 0)
    assert app.model.level.data["cinematic"] == ""
    _pick(app, "start_scene", 3)                # after "autre (Tests)"
    _name(app, "nouvelle")
    assert app.model.level.data["cinematic"] == "nouvelle" and app.tab == "scenery"


def test_shift_f5_from_the_scene(stage) -> None:       # noqa: F811
    app = stage(start="evasion")
    app.drive.move(*app.viewport.rect.center)
    app.drive.key(keys.F5, pv.MOD_SHIFT)
    assert app.mode == "play"
    app.play.stop()


def test_a_change_after_a_pause_shows(stage) -> None:   # noqa: F811
    app = stage()
    for step in (0.01694, 0.01661, 0.01637, 0.01664):
        app.scene.rewind()
        app.scene.play()
        for _ in range(61):
            app.scene.update(step)
        app.scene.pause()
        app.scene.edit("x", lambda data: edits.put(data, 2, app.scene.cursor, {"facing": 1}))
        app.scene.sync()
        assert places(app.scene.level)["e1"][1] == 1
        app.undo()


def test_opening_a_behaviour_stops_the_scene(stage, heard) -> None:    # noqa: F811
    app = stage()
    app.scene.play()
    wait(app, 0.5)
    app.open_script("follow")
    assert not app.scene.playing and ("stop_bgm",) in heard


def test_scenes_off_ignores_their_problems(stage) -> None:      # noqa: F811
    broken = scene(actor("e9", {"t": 0, "pos": [500, 500]}))
    script = "page:\n    condition: True\n    commands:\n        cinematic perdue\n"
    app = stage(entity(1200, FLOOR_Y, "e1", "s"), start="evasion", scenes={"evasion": broken}, scripts={"s": script})
    assert not app.play.start()
    app.play.scenes = False
    assert app.play.start() and len([p for p in app.problems if p.blocking]) == 2
    app.drive.frame(2)
    app.play.session.update(0.2)
    assert app.play.session.cinematic is None
    app.play.stop()


def test_start_point_through_the_camera(stage) -> None:        # noqa: F811
    app = stage()
    app.scene.through_camera = True
    app.scene.move_cursor(1)
    app.drive.frame(2)
    camera, place = app.scene.level.camera.rect, app.viewport.game_place()
    app.drive.move(place.x + place.w / 4, place.y + place.h / 2)
    x, y = app._start_point()
    assert x == pytest.approx(camera.x + camera.w / 4, abs=3) and y == pytest.approx(camera.y + camera.h / 2, abs=3)
    for beside in ((place.x - 2, place.center[1]), (place.center[0], place.bottom + 2)):
        assert app.viewport.game_point(beside, app.scene.level) is None


def test_pointing_in_a_zoomed_view(stage) -> None:             # noqa: F811
    app = stage(scenes={"evasion": scene({"kind": "camera", "keys": [{"t": 0, "pos": [1000, 650], "zoom": 2}]})})
    _click(app, "scene:camera")
    place = app.viewport.game_place()
    x, y = app.viewport.game_point((place.x, place.y + place.h / 2), app.scene.level)
    assert (x, y) == pytest.approx((1000 - 480, 650), abs=2)


# ----- Other levels ----- #
def playing(app, until, limit: float = 8) -> None:
    """Let the game go on in the editor until something is true."""
    if app.mode != "play":
        assert app.play.start()
        app.drive.frame(2)
    for _ in range(round(limit / 0.05)):
        if until(app.play.session):
            return
        app.play.session.update(0.05 + 1e-9)
    raise AssertionError("it never happens")


BREAKS = "page:\n    condition: True\n    commands:\n        {}\n        move_to e404\n"


@pytest.mark.parametrize("leaves", [False, True])
def test_problems_of_the_level_left(stage, monkeypatch, leaves) -> None:    # noqa: F811
    """The errors of the level opened are shown on its entities, those of another level on none."""
    flash = scene(level="Grotte", passages=[passage("A", length=5)])
    away = scene(passages=[passage("A", length=0.1, next={"level": "Grotte"})])
    tells = "page:\n    condition: True\n    commands:\n        cinematic souvenir\n        wait 60\n"
    app = stage(entity(1000, FLOOR_Y, "e1", None), entity(*COMPANION, "e2", None if leaves else "tells"),
                scripts={"tells": tells}, start="evasion" if leaves else "", opened=None,
                scenes={"evasion": away}, more=cave(entity(*COMPANION, "c1", None), scenes={"souvenir": flash}))
    playing(app, lambda session: session.level.name == "Grotte")
    session = app.play.session
    session.level.ai_errors[session.level.entities[0].eid] = "broken"
    if not leaves:
        session.main.ai_errors[session.main.entities[1].eid] = "broken"
    app.play.stop()
    assert [p.entity for p in app.play_problems] == ([] if leaves else [1])


def test_escape_in_the_middle_of_a_travel(stage) -> None:      # noqa: F811
    app = stage(start="evasion", more=cave(),
                scenes={"evasion": scene(passages=[passage("A", length=0.1, next={"level": "Grotte"})])})
    before = app.model.level.data["cinematic"], app.model.dirty
    playing(app, lambda session: session.travel is not None and session.travel.black > 0.3)
    app.drive.key(keys.ESCAPE)
    app.drive.frame(2)
    assert app.mode == "edit" and app.model.level.name == "Prison" and app.level.name == "Prison"
    assert (app.model.level.data["cinematic"], app.model.dirty) == before
    playing(app, lambda session: session.level.name == "Grotte")        # and the game starts again as well
    app.play.stop()


def test_play_here_stops_at_the_end(stage) -> None:            # noqa: F811
    app = stage(more=cave(), scenes={"evasion": scene(passages=[passage("A", length=1, next={"level": "Grotte"})])})
    app.scene.play()
    wait(app, 1.5)
    assert not app.scene.playing and app.model.level.name == "Prison" and app.scene.name == "evasion"
    assert app.message == "Ensuite, le jeu passe au niveau « Grotte ». La suite se voit avec Jouer (F5)."


@pytest.mark.parametrize("damage", ["scene", "level"])
def test_a_flashback_that_could_not_be_played_is_said(stage, damage) -> None:      # noqa: F811
    """What only the game finds out: an entity of a type that is gone, an appearance that cannot be read."""
    guest = {**entity(*COMPANION, "c1", None), **({"name": "Disparu"} if damage == "level" else {})}
    keys_of = {"t": 0, "sprite": "?"} if damage == "scene" else {"t": 0, "pos": None}
    app = stage(start="souvenir", opened=None,
                more=cave(guest, scenes={"souvenir": scene(actor("c1", keys_of), level="Grotte")}))
    playing(app, lambda session: bool(session.failed) and session.travel is None and session.level.name == "Prison")
    app.play.stop()
    problem, = app.play_problems
    assert not problem.blocking and problem.scene == ("souvenir", 0)
    assert problem.message == ("La cinematique « souvenir » n'a pas pu se jouer pendant la partie : ouvrez son niveau "
                               "pour voir ce qui manque.")


def test_a_next_level_that_could_not_be_loaded_is_said(stage) -> None:     # noqa: F811
    broken = {**entity(*COMPANION, "c1", None), "name": "Disparu"}
    app = stage(start="evasion", opened=None, more=cave(broken),
                scenes={"evasion": scene(passages=[passage("A", length=0.1, next={"level": "Grotte"})])})
    playing(app, lambda session: bool(session.failed))
    app.play.stop()
    assert [p.message for p in app.play_problems] == [
        "Le niveau « Grotte » n'a pas pu se charger pendant la partie : ouvrez-le pour voir ce qui manque."]
