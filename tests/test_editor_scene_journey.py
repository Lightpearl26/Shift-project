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
from game_libs.ecs_core.ai.vocabulary import COMMANDS, CONDITIONS
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.ui import theme
from game_libs.ui.widgets import MAX_ROWS
from game_libs.managers.audio import AudioManager

# import editor
from editor import scene_edits as edits
from editor.entity_settings import behaviours
from editor.sentences import menu_text

from .helpers_scene import FLOOR_Y, HERO, actor, cave, entity, passage, pos, run, scene, until
from .test_editor_scene import stage            # noqa: F401 (fixture)
from .test_editor_scene_passages import pick as choose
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
    line, field = f"{id}:list:{labels.index(label)}", app.drive.rects[id]
    for _ in labels:                    # the list may be longer than what it shows
        shown = app.drive.rects.get(line)
        if shown and (shown.y < field.y or shown.bottom <= field.bottom + MAX_ROWS * theme.ROW):
            break
        app.drive.move(*next(rect for name, rect in app.drive.rects.items() if name.startswith(f"{id}:list:")).center)
        app.drive.scroll(-1)
        app.drive.frame()
    click(app, line)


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


def fill_text(app, id: str, text: str) -> None:
    """A text of several lines."""
    app.drive.click_on(id)
    app.drive.type(text)
    app.drive.key(keys.TAB)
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


def make_prison(app) -> tuple[float, float]:
    """A new level: the hero behind bars, the companion outside. The size of the companion."""
    drive = app.drive
    drive.frame()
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
    return size


def make_scene(app) -> None:
    """A new scene for the start of the level."""
    app.drive.key(keys.ESCAPE)
    click(app, "tab:scenery")
    click(app, "start_scene")
    click(app, f"start_scene:list:{1 + len(app.cinematics)}")
    name(app, "evasion")
    click(app, "start_scene:open")


def new_dialog(app) -> None:
    """A dialog for the instant shown, opened."""
    add_track(app, "Dialogues")
    click(app, "track:dialog")
    click(app, f"track:dialog:list:{len(app.dialogs)}")
    name(app, "evasion")
    click(app, "track:dialog:open")


def play(app) -> LevelSession:
    """Launch the game with F5."""
    app.drive.key(keys.F5)
    while app.play.session is None:
        app.drive.frame()
    return app.play.session


def test_the_prison_from_an_empty_level(app, window, monkeypatch) -> None:
    drive = app.drive
    assert Path.cwd() != Path(__file__).parents[1]          # a copy of the project
    beep("se", "grille")
    app.refresh_files()
    drive.frame()

    size = make_prison(app)

    # a scene for its start: black, then the image comes
    make_scene(app)
    assert app.model.level.data["cinematic"] == "evasion"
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
    new_dialog(app)
    fill(app, "speech:evasion:evasion:0:speaker", "Mia")
    drive.click_on("speech:evasion:evasion:0")
    drive.type("Recule, j'ouvre !")
    click(app, "speech:add")
    fill(app, "speech:evasion:evasion:1:speaker", "Leo")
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
    assert '<paragraph "Mia">' in speech and '<paragraph "Leo">' in speech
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
    session = play(app)
    hero = session.engine.get_component(session.level.player.eid, C.HITBOX)
    friend = session.engine.get_component(session.level.entities[0].eid, C.HITBOX)
    run(session, 0.1)
    played = session.cinematic
    assert played.active and played.black > 0.8
    run(session, 3)
    assert played.t == 2 and played.black == 0 and (friend.pos.x, played.dialog._speaker) == (arrives, "Mia")
    hold(window, session, keys.D, 0.5)          # the hero does not answer
    assert hero.pos.x == INSIDE and session.level.tilemap.grid[FLOOR - 1][BAR] == 0
    for speaker in ("Mia", "Leo"):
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


def test_the_prison_with_a_choice(app, window) -> None:
    drive = app.drive
    size = make_prison(app)
    floor = GROUND - size[1] / 2
    bars, near, away = 14 * 48 + 24, 1300, 16 * 48 + 24

    # the companion walks to the bars and asks
    make_scene(app)
    go_to(app, 2)
    drag(app, drive.screen(*app.model.hitbox(0)[:2]), drive.screen(bars, floor))
    new_dialog(app)
    drive.click_on("speech:evasion:evasion:0")
    drive.type("Psst !")
    click(app, "speech:choice")
    fill(app, "speech:evasion:evasion:question:0:speaker", "Mia")
    fill_text(app, "speech:evasion:evasion:question:0", "Je te sors de la ?")
    fill(app, "speech:answer:0", "Oui")
    fill(app, "speech:answer:1", "Pas encore")
    click(app, "tab:scenes")

    # « Oui »: the bars open, and the companion goes first
    choose(app, "answer:0:to", "Nouveau passage")
    assert app.scene.shown == "Oui"
    go_to(app, 1)
    drag(app, drive.cell(BAR, ROOF + 1), drive.cell(BAR, FLOOR - 1))
    click(app, "tile:none")
    go_to(app, 3)
    drag(app, drive.screen(bars, floor), drive.screen(away, floor))

    # « Pas encore »: the companion waits, then asks again
    click(app, "passage:Debut")
    go_to(app, 2)
    app.scene.placed((edits.tracks(app.scene.data).index(next(track for track in edits.tracks(app.scene.data)
                                                              if track["kind"] == "dialog")), 2))
    drive.frame(2)
    choose(app, "answer:1:to", "Nouveau passage")
    go_to(app, 2)
    drag(app, drive.screen(bars, floor), drive.screen(near, floor))
    click(app, "passage:Pas encore")
    choose(app, "passage:next", "Debut")
    app.check_in = 0.0
    drive.frame(2)
    assert app.problems == [] and app.scene.broken == {}

    # saved, then opened again
    drive.ctrl("s")
    assert not app.model.dirty and app.message_error is False
    made = app.model.cinematic("evasion")
    assert [(one["name"], one.get("next")) for one in made["passages"]] == [
        ("Debut", None), ("Oui", None), ("Pas encore", {"passage": "Debut"})]
    app.open_level("Tests")
    drive.frame()
    app.open_level("Prison")
    drive.frame()
    assert app.model.storage.read("cinematic", "evasion") == made

    # played as in the game, then again without waiting
    ends = []
    for skipping in (False, True):
        session = play(app)
        hero, friend = (session.engine.get_component(eid, C.HITBOX)
                        for eid in (session.level.player.eid, session.level.entities[0].eid))
        run(session, 0.1)
        scene_played = session.cinematic

        def reach_question() -> None:
            for _ in range(200):
                if scene_played.dialog is not None and scene_played.dialog.choosing:
                    return
                if skipping:
                    window.inject_key(keys.E)
                    window.poll_events()
                    run(session, 0.1)
                elif scene_played.dialog is not None and scene_played.dialog.active:
                    hold(window, session, keys.SPACE, 0.1)
                else:
                    run(session, 0.1)
            raise AssertionError(f"no question at {scene_played.t} of {scene_played.passage.name}")

        def answer(*moves: int) -> None:
            window.inject_key(keys.E, down=False)
            window.poll_events()
            run(session, 0.6)                   # a choice does not hear a key at once
            for key in (*moves, keys.E):
                hold(window, session, key, 0.1)

        reach_question()
        assert friend.pos.x == bars and session.level.tilemap.grid[FLOOR - 1][BAR] == 0
        answer(keys.S)
        assert scene_played.passage.name == "Pas encore"
        reach_question()
        assert scene_played.passage.name == "Debut" and friend.pos.x == bars
        answer()
        assert scene_played.passage.name == "Oui"
        for _ in range(100):
            if not scene_played.active:
                break
            if skipping:
                window.inject_key(keys.E)
                window.poll_events()
            run(session, 0.05)
        window.inject_key(keys.E, down=False)
        window.poll_events()
        ends.append((tuple(friend.pos), tuple(hero.pos), [list(row) for row in session.level.tilemap.grid]))
        assert friend.pos.x == pytest.approx(away, abs=8) and hero.pos.x == INSIDE
        assert session.level.tilemap.grid[FLOOR - 1][BAR] == -1

        # the hand is given back, and the companion follows the hero
        run(session, 2)
        assert session.cinematic is None and not session.engine.held
        run(session, 6)
        assert friend.pos.x < BAR * 48 and session.level.ai_errors == {}
        drive.key(keys.ESCAPE)
        assert app.mode == "edit" and not app.model.dirty
    assert ends[0][1:] == ends[1][1:] and ends[0][0] == pytest.approx(ends[1][0], abs=8)


def answers_action(app, rank: int, name_of_it: str, scene_said: str) -> None:
    """An entity gets a behaviour of its own: when the player presses Action near it, play a scene."""
    drive = app.drive
    click(app, "tab:entities")
    app.tools.entities.chosen = [rank]
    drive.frame(2)
    drive.move(*app._layout()[2].center)
    drive.scroll(-50)
    drive.frame()
    pick(app, f"entity:{rank}:script", "templates/saut", [name for name, _ in behaviours(app)])
    drive.move(*app._layout()[2].center)
    drive.scroll(-50)
    drive.frame()
    click(app, f"entity:{rank}:edit")
    name(app, name_of_it)
    while app.blocks.script.situations[0].blocks:
        click(app, "block:0.0")
        drive.key(keys.DELETE)
        drive.frame()
    click(app, "situation:0")
    choose(app, "block:0:if0", menu_text(next(one for one in CONDITIONS if one.name == "action_pressed")))
    click(app, f"add:{next(i for i, one in enumerate(COMMANDS) if one.name == 'cinematic')}")
    choose(app, "block:0.0:name", scene_said)
    click(app, "blocks:close")


def test_a_lever_a_memory_and_the_way_out(stage, window) -> None:      # noqa: F811
    drive_to = HERO[0] + 200
    app = stage(entity(HERO[0] - 60, FLOOR_Y, "e1", None), entity(drive_to, FLOOR_Y, "e2", None), opened=None,
                more=cave(entity(1200, FLOOR_Y, "c1", None)))
    drive = app.drive

    # what is remembered happens in the cave, seen from close
    app.open_level("Grotte")
    click(app, "tab:scenes")
    click(app, "new_scene")
    name(app, "souvenir")
    add_track(app, "Camera")
    go_to(app, 1)
    fill(app, "track:zoom", "200")
    drive.ctrl("s")
    assert app.model.storage.read("cinematic", "souvenir")["level"] == "Grotte"

    # the way out of the prison leads there
    app.open_level("Prison")
    drive.frame()
    click(app, "tab:scenes")
    click(app, "new_scene")
    name(app, "sortie")
    drive.frame()
    choose(app, "passage:next", "Grotte")
    answers_action(app, 0, "Levier", "souvenir (Grotte)")
    answers_action(app, 1, "Porte", "sortie")
    app.check_in = 0.0
    drive.frame(2)
    assert [p.message for p in app.problems if "calm" not in p.message] == []
    drive.ctrl("s")
    assert not app.model.dirty and app.message_error is False

    # in the game: the lever, the cave seen from close, then back at the same place
    session = play(app)
    run(session, 0.5)
    prison, (x, y) = session.level, pos(session, "player")
    assert prison.action.near == prison.find("e1").eid
    hold(window, session, keys.E, 0.1)
    until(session, lambda: session.level.name == "Grotte")
    until(session, lambda: session.level.camera.zoom == 2)
    until(session, lambda: session.level is prison and session.travel is None)
    assert pos(session, "player") == (x, y) and session.cinematic is None

    # then the door, for good
    window.inject_key(keys.D)
    window.poll_events()
    until(session, lambda: prison.action.near == prison.find("e2").eid)
    window.inject_key(keys.D, down=False)
    window.poll_events()
    run(session, 0.2)
    hold(window, session, keys.E, 0.1)
    until(session, lambda: session.level.name == "Grotte" and session.travel is None)
    assert session.main is session.level and session.cinematic is None
    x, _ = pos(session, "player")
    hold(window, session, keys.D, 0.5)
    assert pos(session, "player")[0] > x
    drive.key(keys.ESCAPE)
    assert app.mode == "edit" and app.model.level.name == "Prison" and not app.model.dirty and app.play_problems == []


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
@pytest.mark.parametrize("passages", [1, 8])
def test_a_long_scene_stays_fluid(stage, passages) -> None:      # noqa: F811
    """The last passage of a scene, each of 10 tracks of 50 keys, on a map of 300x100."""
    keys_of = [{"t": t, "pos": [600 + 40 * (t % 10), FLOOR_Y], **({"ease": "smooth"} if t else {})} for t in range(50)]
    tracks = [actor(f"e{i}", *keys_of) for i in range(10)]
    data = scene(passages=[passage(f"P{n}", *tracks, length=50, next={"passage": f"P{n + 1}"} if n < passages else None)
                           for n in range(1, passages + 1)])
    app = stage(*(entity(900 + 60 * i, FLOOR_Y, f"e{i}") for i in range(10)), scenes={"evasion": data})
    app.model.resize(0, 0, 240, 74)
    app.model.paint({(x, y): 0 for y in range(60, 100) for x in range(300)})
    app.check_in = None
    app.scene.show_passage(f"P{passages}")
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
