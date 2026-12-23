# -*- coding: utf-8 -*-

"""
tests.helpers_scene
___________________________________________________________________________________________________
Description:
    A small prison kept in memory: the hero behind bars on the left, a companion on the right that
    follows the hero, and scenes to play there.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Callable

# import external modules
from pyvkgame import keys

# import game_libs
from game_libs import config
from game_libs.assets_registry import AssetsRegistry
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager
from game_libs.managers.event import EventManager

DT = 1.0 / config.TPS_MAX
WIDTH, HEIGHT = 60, 26                              # larger than the screen
FLOOR_Y = 24 * 48 - 24                              # centre of what stands on the floor
HERO, COMPANION = (144, FLOOR_Y), (1200, FLOOR_Y)
CAVE_HERO = (600, FLOOR_Y)
KAEL = json.loads(Path("assets/blueprints/player.json").read_text(encoding="utf-8"))["overrides"]["Hitbox"]
HALF, TALL = KAEL["width"] // 2, KAEL["height"]     # px: his size may be tuned without changing the tests
STANDING = FLOOR_Y + 24 - TALL // 2                 # his centre, once on the floor
BARS = [[8, y, -1] for y in range(1, 24)]           # cells removed when the bars open
FOLLOW = "page:\n    condition: True\n    commands:\n        move_to player\n"
SPEECH = ('<dialog "evasion">\n    <paragraph>\n        Te voila enfin !\n    </paragraph>\n'
          '    <paragraph>\n        Sors-moi de la !\n    </paragraph>\n</dialog>\n')
QUESTION = ('<dialog "question">\n    <choice>\n        <paragraph "Acolyte">\n            Je te sors de la ?\n'
            '        </paragraph>\n        <option "Oui">\n        </option>\n        <option "Non">\n'
            '        </option>\n    </choice>\n</dialog>\n')


LEVER = ("page:\n    condition: and(action_pressed(96), not(variable(tire==True)))\n    commands:\n"
         "        set_variable debut True\n        wait 1\n        set_variable tire True\n\n"
         "page:\n    condition: True\n    commands:\n        idle\n")


def tiles() -> list[list[int]]:
    """Walls all around, and bars at column 8."""
    rows = [[0] * WIDTH, *([0, *[-1] * (WIDTH - 2), 0] for _ in range(HEIGHT - 3)), [0] * WIDTH, [0] * WIDTH]
    for x, y, _ in BARS:
        rows[y][x] = 0
    return rows


def entity(x: float, y: float, id: str = "", script: str | None = "follow", kind: str = "TestAI_ifelse",
           **more) -> dict:
    """Data of an entity of the level."""
    ai = {"name": "AIPageLogic", "script": script, "args": {}} if script else {"name": "Idle"}
    return {"name": kind, **({"id": id} if id else {}), "overrides": {"Hitbox": {"x": x, "y": y}, "AI": ai}, **more}


def scene(*tracks: dict, length: float = 4, level: str = "Prison", passages: list[dict] | None = None, **more) -> dict:
    """Data of a scene: of one passage holding the tracks, or of these passages."""
    return {"level": level, **more, "passages": passages or [passage("Debut", *tracks, length=length)]}


def passage(name: str, *tracks: dict, length: float = 4, next: dict | None = None) -> dict:
    """A passage of a scene; next: what comes at its end."""
    return {"name": name, "length": length, "tracks": list(tracks), **({"next": next} if next else {})}


def asks(t: float, dialog: str = "question", **answers: str) -> dict:
    """A track saying a dialog, with the passage of each answer."""
    return {"kind": "dialog", "keys": [{"t": t, "dialog": dialog, **({"answers": answers} if answers else {})}]}


def actor(id: str, *keys: dict) -> dict:
    """A track of a character."""
    return {"kind": "entity", "entity": id, "keys": list(keys)}


def evasion() -> dict:
    """The scene of the prison: 4 s, a dialog at 2 s, the bars open at 3 s."""
    return scene(
        {"kind": "screen", "keys": [{"t": 0, "black": 1, "bars": 1}, {"t": 0.5, "black": 0}]},
        {"kind": "camera", "keys": [{"t": 0, "pos": None}, {"t": 2, "pos": [1500, 700], "ease": "smooth"}]},
        actor("e1", {"t": 0, "pos": None}, {"t": 2, "pos": [500, FLOOR_Y]}),
        {"kind": "dialog", "keys": [{"t": 2, "dialog": "evasion"}]},
        {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 3, "cells": BARS}]},
        {"kind": "sound", "keys": [{"t": 3, "se": "gate"}, {"t": 3, "bgm": "run"}]})


def choice_scene() -> dict:
    """« Debut » asks « question » at 2 s; « Oui » leads to « Aider », where the bars open."""
    return scene(passages=[
        passage("Debut", asks(2, Oui="Aider"),
                actor("e1", {"t": 0, "pos": [500, FLOOR_Y]}, {"t": 3, "pos": [700, FLOOR_Y], "ease": "step"})),
        passage("Aider", actor("e1", {"t": 0, "pos": None}, {"t": 1, "pos": [900, FLOOR_Y]}),
                {"kind": "tiles", "name": "Barreaux", "keys": [{"t": 1, "cells": BARS}]},
                {"kind": "sound", "keys": [{"t": 1, "bgm": "run"}]},
                {"kind": "screen", "keys": [{"t": 0, "black": 0}, {"t": 2, "black": 1}]})])


def prison(*entities: dict, start: str = "", hero: tuple[float, float] = HERO, scenes: dict | None = None,
           scripts: dict | None = None, dialogs: dict | None = None) -> dict[tuple[str, str], dict | str]:
    """The level and what it uses: (kind, name) -> content of the file."""
    files = {}

    def put(kind: str, name: str, content: dict | str) -> None:
        files[kind, name] = content

    put("tilemap", "Prison", {"size": [WIDTH, HEIGHT], "bgm": "calm", "bgs": "", "tileset": "Cave", "tiles": tiles(),
                              "parallax": []})
    for name, text in {"follow": FOLLOW, **(scripts or {})}.items():
        put("ai_script", name, text)
    for name, text in {"evasion": SPEECH, "question": QUESTION, **(dialogs or {})}.items():
        put("dialog", name, text)
    for name, data in {"evasion": evasion(), **(scenes or {})}.items():
        put("cinematic", name, data)
    put("level", "Prison", {
        "tilemap": "Prison", "player": {"Hitbox": {"x": hero[0], "y": hero[1]}}, "camera": {"x": 960, "y": 700},
        "entities": list(entities or [entity(*COMPANION, "e1")]), **({"cinematic": start} if start else {})})
    return files


def write_prison(*entities: dict, **options) -> None:
    """Put the level and what it uses in memory."""
    for (kind, name), content in prison(*entities, **options).items():
        AssetsRegistry.set_memory(kind, name, content)


def cave(*entities: dict, scenes: dict | None = None, start: str = "") -> dict[tuple[str, str], dict]:
    """A second level, the prison without its bars and with another music, as prison() gives the first."""
    rows = tiles()
    for x, y, _ in BARS:
        rows[y][x] = -1
    return {
        ("tilemap", "Grotte"): {"size": [WIDTH, HEIGHT], "bgm": "cave", "bgs": "", "tileset": "Cave", "tiles": rows,
                                "parallax": []},
        **{("cinematic", name): data for name, data in (scenes or {}).items()},
        ("level", "Grotte"): {
            "tilemap": "Grotte", "player": {"Hitbox": {"x": CAVE_HERO[0], "y": CAVE_HERO[1]}},
            "camera": {"x": 960, "y": 700}, "entities": list(entities), **({"cinematic": start} if start else {})}}


def write_cave(*entities: dict, **options) -> None:
    """Put the second level in memory."""
    for (kind, name), content in cave(*entities, **options).items():
        AssetsRegistry.set_memory(kind, name, content)


def forget_prison() -> None:
    """Remove everything from memory."""
    AssetsRegistry.clear_memory()
    AssetsRegistry.clear_cache()


def open_prison(*entities: dict, **options) -> LevelSession:
    """write_prison(), then the game started on it."""
    write_prison(*entities, **options)
    session = LevelSession("Prison")
    session.load()
    session.enter()
    return session


def run(session: LevelSession, seconds: float) -> None:
    """Let the game go on, one tick at a time."""
    for _ in range(round(seconds / DT)):
        session.update(DT + 1e-9)


def listen() -> None:
    """The sounds of a long test are over: nothing plays them while it runs."""
    AudioManager.session.render(4800)


def pos(session: LevelSession, id: str) -> tuple[float, float]:
    """Where an entity of the level is."""
    return tuple(session.engine.get_component(session.level.find(id).eid, C.HITBOX).pos)


def memory(session: LevelSession, id: str) -> dict:
    """What the script of an entity remembers."""
    return session.engine.get_component(session.level.find(id).eid, C.AI)._ai_state


def until(session: LevelSession, test: Callable[[], bool], limit: float = 10.0) -> None:
    """Let the game go on, one tick at a time, until something is true."""
    for _ in range(round(limit / DT)):
        if test():
            return
        run(session, DT)
    raise AssertionError("it never happens")


class Hands:
    """What the player holds: hands.down |= {"JUMP"}, or "SPACE" for this key alone. Replaces the keyboard of the window."""

    events: tuple = ()          # nothing of what the menus read

    def __init__(self, monkeypatch) -> None:
        self.down: set[str] = set()
        self.buttons: set[str] | None = None        # None: no gamepad
        monkeypatch.setattr(EventManager, "window", self)
        EventManager._down = set()

    @property
    def keyboard(self) -> "Hands.Keyboard":
        return Hands.Keyboard({code for name in self.down
                               for code in ([keys.SPACE] if name == "SPACE" else EventManager._keys.get(name, ()))})

    def gamepad(self, index: int):
        held = self.buttons
        return SimpleNamespace(connected=held is not None, left_stick=(0.0, 0.0), down=lambda b: b.name in held,
                               pressed=lambda b: False)

    def pad(self, *buttons: str) -> None:
        """Plug a gamepad in and hold these buttons only."""
        self.buttons = set(buttons)

    class Keyboard:
        def __init__(self, codes: set[int]) -> None:
            self.codes = codes

        def down(self, code: int) -> bool:
            return code in self.codes

    def tap(self, session: LevelSession, name: str) -> None:
        """Press a key for one tick, then let it go."""
        self.down.add(name)
        run(session, DT)
        self.down.discard(name)
        run(session, DT)

    def press(self, session: LevelSession, *names: str) -> None:
        """tap() several keys together."""
        self.down |= set(names)
        run(session, DT)
        self.down -= set(names)
        run(session, DT)


def to_choice(session: LevelSession, hands: Hands) -> None:
    """Let everything go until answers can be given."""
    hands.down = set()
    for _ in range(400):
        talk = session.cinematic and session.cinematic.dialog
        if talk and talk.choosing:
            run(session, 0.4)
            return
        if talk and talk.waiting:
            hands.tap(session, "ACTION")
        run(session, DT)
    raise AssertionError("no choice")


def answer(session: LevelSession, hands: Hands, text: str) -> None:
    """Wait for a choice, then give this answer."""
    to_choice(session, hands)
    talk = session.cinematic.dialog
    for _ in talk.options:
        if talk.options[talk.selected] != text:
            hands.tap(session, "DOWN")
    assert talk.options[talk.selected] == text
    hands.tap(session, "ACTION")


def hold(session: LevelSession, hands: Hands, seconds: float) -> None:
    """Let Action go for a tick, then hold it, and keep holding it."""
    hands.down.discard("ACTION")
    run(session, DT)
    hands.down.add("ACTION")
    run(session, seconds)
