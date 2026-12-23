# -*- coding: utf-8 -*-

"""
tests.test_entity_types
___________________________________________________________________________________________________
Description:
    What entities made in the editor ask of the game: broken behaviours that stop alone, images
    shared or fixed, types with a name and an image, paths ready for those who only walk.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pyaudiogame as pa
import pytest

# import game_libs
from game_libs import config, logger
from game_libs.assets_registry import AssetsRegistry
from game_libs.ecs_core.engine import Engine
from game_libs.header import ComponentTypes as C
from game_libs.level.sprite import SpriteSheet
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager

gpu = pytest.mark.gpu
BASE = ["Hitbox", "Velocity", "NextPosition", "State", "Properties", "XDirection", "Mass",
        "MapCollision", "EntityCollision"]
FLOOR = [[-1] * 30 for _ in range(6)] + [[0] * 30]
DT = 1.0 / config.TPS_MAX


@pytest.fixture
def play(dm):
    """Start a flat level holding one entity per (components, command), 144 pixels apart."""
    AudioManager.init(pa.AudioSession.offline())

    def start(*entities, **blueprint) -> LevelSession:
        AssetsRegistry.clear_cache()
        AssetsRegistry.set_memory("tilemap", "flat", {
            "size": [30, 7], "bgm": "", "bgs": "", "tileset": "Cave", "tiles": FLOOR, "parallax": []})
        placed = []
        for i, (components, command) in enumerate(entities):
            AssetsRegistry.set_memory("ai_script", f"s{i}", "page:\n    condition: True\n"
                                                           f"    commands:\n        {command}\n")
            AssetsRegistry.set_memory("blueprint", f"t{i}", {"components": components, "overrides": {
                "Hitbox": {"width": 48, "height": 48}, "Mass": {"value": 60}, "Walk": {"run_speed": 600},
                "AI": {"name": "AIPageLogic", "script": f"s{i}", "args": {}}}, **blueprint})
            placed.append({"name": f"t{i}", "overrides": {"Hitbox": {"x": 312 + 144 * i, "y": 264}}})
        AssetsRegistry.set_memory("level", "flat", {
            "tilemap": "flat", "player": {"Hitbox": {"x": 72, "y": 264}}, "camera": {},
            "entities": placed})
        session = LevelSession("flat")
        session.load()
        return session

    yield start
    AssetsRegistry.clear_memory()
    AssetsRegistry.clear_cache()
    AudioManager.shutdown()


def _x(session: LevelSession, index: int) -> float:
    level = session.level
    return level.engine.get_component(level.entities[index].eid, C.HITBOX).pos.x


# ----- Behaviours ----- #
@gpu
def test_broken_ai_stops_alone(play) -> None:
    known = len(logger.logs)
    session = play((BASE + ["AI", "Walk"], "jump"), (BASE + ["AI", "Walk", "Jump"], "move_right 144"))
    before = _x(session, 1)
    for _ in range(40):
        session.update(DT + 1e-9)
    assert _x(session, 1) > before + 48
    assert list(session.level.ai_errors) == [session.level.entities[0].eid]
    assert len(logger.logs) == known + 1        # said once, not at each tick


@gpu
@pytest.mark.parametrize("command", ["move_right 144", "dialog Absent"])
def test_error_does_not_stop_the_game(play, command) -> None:
    """Moving without Walk, or a dialog without its file."""
    session = play((BASE + ["AI"], command))
    for _ in range(40):
        session.update(DT + 1e-9)
    if command.startswith("move"):
        assert len(session.level.ai_errors) == 1


@gpu
def test_walker_without_jump_has_its_paths_ready(play) -> None:
    session = play((BASE + ["AI", "Walk"], "move_to player"))
    assert len(session.level.nav._graphs) == 1


# ----- Images ----- #
@pytest.mark.parametrize("count", [1, 2, 3, 5])
def test_each_entity_keeps_its_rhythm(count) -> None:
    sheet = SpriteSheet("s", None, 48, 48, 4, 0.15)
    changes = [0] * count
    for _ in range(200):
        for eid in range(count):
            before = sheet.current_frame.get(eid, 0)
            sheet.update(eid, 0.05)
            changes[eid] += sheet.current_frame.get(eid, 0) != before
    assert all(66 <= n <= 67 for n in changes)


class _Image:
    def __init__(self, *size) -> None:
        self.size = size


class _Falling:
    looks = {}

    def get_component(self, eid, name):
        return self

    def has_any_flags(self, *flags) -> bool:
        return "FALLING" in flags


def test_missing_row_uses_the_first() -> None:
    assert SpriteSheet("s", _Image(48, 48), 48, 48, 1).get_frame(1, _Falling()) == (0, 0, 48, 48)
    assert SpriteSheet("s", _Image(48, 144), 48, 48, 1).get_frame(1, _Falling()) == (0, 96, 48, 48)


# ----- Types ----- #
@gpu
def test_type_gives_its_sprite(dm) -> None:
    AssetsRegistry.set_memory("blueprint", "t", {"components": ["Hitbox"], "sprite": "cave_bricks"})
    try:
        def sprite(**data) -> str | None:
            found = AssetsRegistry.new_entity(Engine(), {"name": "t", **data}).sprite
            return found and found.name

        assert sprite() == "cave_bricks"
        assert sprite(sprite=None) is None
        assert sprite(sprite="player") == "player"
    finally:
        AssetsRegistry.clear_memory()


def test_existing_types_have_a_label() -> None:
    labels = {name: AssetsRegistry.load_blueprint(name).label
              for name in ("player", "pushable_block", "idle", "TestAI", "TestAI_ifelse")}
    assert labels.pop("pushable_block").startswith("Bloc ")
    assert labels == {"player": "Joueur",
                      "idle": "Personnage immobile", "TestAI": "Patrouilleur",
                      "TestAI_ifelse": "Poursuivant"}
    assert AssetsRegistry.load_blueprint("pushable_block").sprite == "cave_bricks"
