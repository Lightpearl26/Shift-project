# -*- coding: utf-8 -*-

"""
tests.test_editor_scene_journey
___________________________________________________________________________________________________
Description:
    The scene of the prison made from an empty level, only with the mouse and the keyboard, then
    played.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import wave
from pathlib import Path
from time import perf_counter

# import external modules
import pytest
from pyvkgame import keys

# import game_libs
from game_libs import config
from game_libs.header import ComponentTypes as C
from game_libs.managers.audio import AudioManager

# import editor
from editor import scene_edits as edits
from editor.entity_settings import behaviours

from .helpers_scene import FLOOR_Y, actor, entity, run, scene
from .test_editor_scene import stage            # noqa: F401 (fixture)
from .test_editor_timeline import spot

pytestmark = pytest.mark.gpu

FLOOR, ROOF, WALL, BAR = 20, 10, 4, 12          # rows, then columns
GROUND = FLOOR * 48
INSIDE = 8 * 48 + 24                            # where the hero is locked up


def click(app, id: str) -> None:
    app.drive.click_on(id)
    app.drive.frame(2)


def drag(app, start, end) -> None:
    """Drag between two points of the window."""
    app.drive.press(*start)
    app.drive.move((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    app.drive.move(*end)
    app.drive.release()
    app.drive.frame()


def pick(app, id: str, label: str, labels: list[str]) -> None:
    """Choose a line of a list by what it says."""
    click(app, id)
    click(app, f"{id}:list:{labels.index(label)}")


def name(app, text: str) -> None:
    """Answer the question that asks for a name."""
    app.drive.frame()
    app.drive.ctrl("a")
    app.drive.type(text)
    click(app, "dialog:0")


def fill(app, id: str, text: str) -> None:
    app.drive.click_on(id)
    app.drive.ctrl("a")
    app.drive.type(text)
    app.drive.key(keys.ENTER)
    app.drive.frame()


def add_track(app, label: str) -> None:
    pick(app, "timeline:add", label, [name for name, _ in app.scene.timeline.additions()])


def go_to(app, t: float) -> None:
    """Click the ruler."""
    app.drive.click(*spot(app, t))
    app.drive.frame()
    assert app.scene.cursor == t


def draw_prison(app) -> None:
    """Floor, walls and bars, with the rectangle of the first tile."""
    app.drive.key("r")
    app.drive.click_on("tile:0")
    for (x0, y0), (x1, y1) in (((0, FLOOR), (39, FLOOR + 1)), ((WALL, ROOF), (BAR, ROOF)),
                               ((WALL, ROOF), (WALL, FLOOR - 1)), ((BAR, ROOF), (BAR, FLOOR - 1))):
        drag(app, app.drive.cell(x0, y0), app.drive.cell(x1, y1))


def beep(category: str, name: str) -> None:
    """A short sound in the copy of the project."""
    path = Path("assets/audio") / category / f"{name}.wav"
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(8000)
        file.writeframes(bytes(1600))


def hold(window, session, key: int, seconds: float) -> None:
    """Hold a key of the keyboard while the game goes on."""
    window.inject_key(key)
    window.poll_events()
    assert window.keyboard.down(key)
    run(session, seconds)
    window.inject_key(key, down=False)
    window.poll_events()
    run(session, 0.1)


def test_the_prison_from_an_empty_level(app, window, monkeypatch) -> None:
    drive = app.drive
    assert Path.cwd() != Path(__file__).parents[1]          # a copy of the project
    beep("se", "grille")
    app.refresh_files()
    drive.frame()

    # the level: the hero behind bars, the companion outside
    drive.click_on("new")
    drive.frame()
    drive.type("Prison")
    drive.click_on("new:tileset")
    drive.frame()
    click(app, f"new:tileset:list:{app.model.storage.names('tileset').index('Cave')}")
    click(app, "dialog:0")
    draw_prison(app)
    drive.key("j")
    drive.click(*drive.cell(8, FLOOR - 1))
    click(app, "tab:entities")
    drive.press(*drive.rects["type:TestAI"].center)
    drive.move(*drive.screen(1500, GROUND - 40))
    drive.move(*drive.screen(1512, GROUND - 26))
    drive.release()
    drive.frame()
    drive.move(*app._layout()[2].center)
    drive.scroll(-50)
    drive.frame()
    pick(app, "entity:0:script", "templates/poursuite", [name for name, _ in behaviours(app)])
    size = app.model.hitbox(0)[2:]
    assert app.model.hitbox(0)[1] == GROUND - size[1] / 2

    # a scene for its start: black, then the image comes
    drive.key(keys.ESCAPE)
    click(app, "tab:scenery")
    click(app, "start_scene")
    click(app, f"start_scene:list:{1 + len(app.cinematics)}")
    name(app, "evasion")
    assert app.model.level.data["cinematic"] == "evasion"
    click(app, "start_scene:open")
    assert (app.tab, app.scene.name) == ("scenes", "evasion")
    add_track(app, "Image")
    fill(app, "track:black", "100")
    fill(app, "track:bars", "100")
    go_to(app, 1)
    fill(app, "track:black", "0")

    # the companion walks to the bars
    go_to(app, 2)
    arrives = 14 * 48 + 24
    drag(app, drive.screen(*app.model.hitbox(0)[:2]), drive.screen(arrives, GROUND - size[1] / 2))
    assert edits.tracks(app.scene.data)[1]["keys"][1]["pos"] == [arrives, GROUND - size[1] / 2]

    # they speak: written on the spot
    add_track(app, "Dialogues")
    click(app, "track:dialog")
    click(app, f"track:dialog:list:{len(app.dialogs)}")
    name(app, "evasion")
    click(app, "track:dialog:open")
    fill(app, "speech:evasion:evasion:0:speaker", "Mia")
    drive.click_on("speech:evasion:evasion:0")
    drive.type("Recule, j'ouvre !")
    click(app, "speech:add")
    fill(app, "speech:evasion:evasion:1:speaker", "Léo")
    drive.click_on("speech:evasion:evasion:1")
    drive.type("Enfin !")
    click(app, "tab:scenes")
    assert app.scene.name == "evasion"

    # the bars open at 3 s, with a sound
    go_to(app, 3)
    drag(app, drive.cell(BAR, ROOF + 1), drive.cell(BAR, FLOOR - 1))
    click(app, "tile:none")
    add_track(app, "Sons")
    pick(app, "track:se", "grille", app.sounds["se"])
    app.check_in = 0.0
    drive.frame(2)
    assert app.problems == [] and app.scene.broken == {}

    # saved, then opened again
    drive.ctrl("s")
    assert not app.model.dirty and app.message_error is False
    made = {("cinematic", "evasion"): app.model.cinematic("evasion"), ("level", "Prison"): app.model.level.data,
            ("tilemap", "Prison"): app.model.map.data}
    speech = app.model.text("dialog", "evasion")
    assert '<paragraph "Mia">' in speech and '<paragraph "Léo">' in speech
    app.open_level("Tests")
    drive.frame()
    app.open_level("Prison")
    drive.frame()
    for (kind, file), data in made.items():
        assert app.model.storage.read(kind, file) == data
    assert app.model.text("dialog", "evasion") == speech

    # played as in the game
    heard = []
    monkeypatch.setattr(AudioManager, "play_se", lambda sound, *args, **kwargs: heard.append(sound))
    drive.key(keys.F5)
    while app.play.session is None:
        drive.frame()
    session = app.play.session
    hero = session.engine.get_component(session.level.player.eid, C.HITBOX)
    friend = session.engine.get_component(session.level.entities[0].eid, C.HITBOX)
    run(session, 0.1)
    played = session.cinematic
    assert played.active and played.black > 0.8
    run(session, 3)
    assert played.t == 2 and played.black == 0 and (friend.pos.x, played.dialog._speaker) == (arrives, "Mia")
    hold(window, session, keys.D, 0.5)          # the hero does not answer
    assert hero.pos.x == INSIDE and session.level.tilemap.grid[FLOOR - 1][BAR] == 0
    for speaker in ("Mia", "Léo"):
        assert played.dialog.active and played.dialog._speaker == speaker
        run(session, 0.5)
        hold(window, session, keys.SPACE, 0.1)
    run(session, 1.2)
    assert heard == ["grille"] and session.level.tilemap.grid[FLOOR - 1][BAR] == -1
    run(session, 3)
    assert session.cinematic is None and not session.engine.held

    # the hand is given back, and the companion comes in
    before = hero.pos.x
    run(session, 6)
    assert friend.pos.x < BAR * 48 and session.level.ai_errors == {}
    hold(window, session, keys.A, 1)            # the companion is on the other side
    assert hero.pos.x < before - 48
    drive.key(keys.ESCAPE)
    assert app.mode == "edit" and not app.model.dirty


# ----- Same scene in the editor and in the game ----- #
def test_same_places_in_the_editor_and_in_the_game(stage) -> None:     # noqa: F811
    tracks = (actor("e1", {"t": 0, "pos": None}, {"t": 1.3, "pos": [700, FLOOR_Y], "ease": "smooth"},
                    {"t": 2.1, "pos": [900, FLOOR_Y - 96], "ease": "jump"}, {"t": 3, "pos": [900, FLOOR_Y]}),
              actor("e2", {"t": 0, "pos": [600, FLOOR_Y]}, {"t": 1.9, "pos": [1000, FLOOR_Y], "ease": "step"}),
              actor("player", {"t": 0.5, "pos": None}, {"t": 2.5, "pos": [300, FLOOR_Y]}),
              {"kind": "camera", "keys": [{"t": 0, "pos": [960, 700]}, {"t": 2, "follow": "e1", "ease": "smooth"}]})
    app = stage(entity(1200, FLOOR_Y, "e1"), entity(1400, FLOOR_Y, "e2"), start="evasion",
                scenes={"evasion": scene(*tracks)})

    def places(level) -> list:
        return [tuple(level.camera.pos), *(tuple(level.engine.get_component(level.find(id).eid, C.HITBOX).pos)
                                           for id in ("e1", "e2", "player"))]

    assert app.play.start()
    app.drive.frame(2)
    session, seen = app.play.session, {}
    while len(seen) < 80:
        run(session, 1 / config.TPS_MAX)
        if session.cinematic.t in seen or not session.cinematic.active:
            break
        seen[session.cinematic.t] = places(session.level)
    app.play.stop()
    app.drive.frame()
    instants = list(seen)[::len(seen) // 20][:20]
    assert len(instants) == 20 and instants[-1] > 3
    for t in instants:
        app.scene.move_cursor(t)
        app.scene.sync()
        for mine, played in zip(places(app.scene.level), seen[t]):
            assert mine == pytest.approx(played, abs=0.01), t


# ----- Speed ----- #
def test_a_long_scene_stays_fluid(stage) -> None:      # noqa: F811
    """10 tracks of 50 keys on a map of 300x100."""
    keys_of = [{"t": t, "pos": [600 + 40 * (t % 10), FLOOR_Y], **({"ease": "smooth"} if t else {})} for t in range(50)]
    data = scene(*(actor(f"e{i}", *keys_of) for i in range(10)), length=50)
    app = stage(*(entity(900 + 60 * i, FLOOR_Y, f"e{i}") for i in range(10)), scenes={"evasion": data})
    app.model.resize(0, 0, 240, 74)
    app.model.paint({(x, y): 0 for y in range(60, 100) for x in range(300)})
    app.check_in = None
    app.drive.frame(3)
    app.scene.track = 0
    for state in ("moving the cursor", "changing the scene", "playing"):
        if state == "playing":
            app.scene.play()
        spent = []
        for _ in range(40):
            start = perf_counter()
            if state != "playing":
                app.scene.move_cursor(app.scene.cursor + 0.1)
            if state == "changing the scene":
                app.scene.try_out(lambda data: edits.put(data, 0, app.scene.cursor, {"pos": [700, FLOOR_Y]}))
            app.drive.frame()
            spent.append(perf_counter() - start)
        assert app.scene.playing is (state == "playing") and app.scene.cursor > 0
        assert sorted(spent)[20] < 0.016, f"{state}: {sorted(spent)[20] * 1000:.1f} ms"
