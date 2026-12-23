# -*- coding: utf-8 -*-

"""
tests.test_partner
___________________________________________________________________________________________________
Description:
    Sora, the second character: found or made, directed by a player or by its script, alone with F2
    or at the same time as Kael.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import built-in modules
from types import SimpleNamespace

# import external modules
import pyaudiogame as pa
import pytest
from pyvkgame import keys

# import game_libs
from game_libs import partner
from game_libs.assets_registry import AssetsRegistry
from game_libs.geometry import Vector2
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession
from game_libs.managers.audio import AudioManager
from game_libs.managers.cinematic import CinematicManager
from game_libs.managers.dialog import DialogManager
from game_libs.managers.display import DisplayManager
from game_libs.managers.event import KeyState
from game_libs.navigation import service
from game_libs.rendering.entity_renderer import EntityRenderer
from game_libs.scenes.game_test import GameTestScene

from editor.entity_rules import capabilities
from editor.model import EditorModel
from editor.storage import Storage
from editor.validation import check

from .helpers_scene import (CAVE_HERO, FLOOR_Y, HERO, LEVER, STANDING, Hands, entity, forget_prison, memory,
                            open_prison, pos, run, until, write_cave, write_prison)

pytestmark = pytest.mark.gpu


@pytest.fixture
def hands(dm, monkeypatch, tmp_path):
    AudioManager.init(pa.AudioSession.offline())
    monkeypatch.setattr(service, "DEFAULT_FOLDER", str(tmp_path))
    yield Hands(monkeypatch)
    DialogManager.clear()
    CinematicManager.clear()
    forget_prison()
    AudioManager.shutdown()


def sora(x: float = 1200, id: str = "sora") -> dict:
    """Sora, whose script walks to the hero."""
    return entity(x, FLOOR_Y, id, kind="Acolyte")


def seen(session, id: str) -> bool:
    """The centre of an entity is in the picture."""
    view = session.level.camera.rect
    return view.left <= pos(session, id)[0] <= view.right


# ----- Taken, given back ----- #
def test_sora_is_the_first_acolyte(hands) -> None:
    session = open_prison(entity(900, FLOOR_Y, "other"), sora(), sora(1500, "late"))
    assert partner.find(session.level).id == "sora"
    assert session.level.player.kind == "player"


def test_taken_sora_no_longer_follows_its_script(hands) -> None:
    session = open_prison(sora(), hero=CAVE_HERO)       # no bars between them
    run(session, 0.5)
    assert pos(session, "sora")[0] < 1190               # it was on its way
    assert partner.take(session.level)
    run(session, 1.5)                                   # it slows down, as the hero does
    x = pos(session, "sora")[0]
    run(session, 1)
    assert abs(pos(session, "sora")[0] - x) < 2
    partner.give_back(session.level)
    assert partner.directed(session.level) is None
    run(session, 1)
    assert pos(session, "sora")[0] < x - 20


def test_sora_is_created_beside_the_hero(hands) -> None:
    session = open_prison(entity(1200, FLOOR_Y, "e1"))
    count = len(session.level.entities)
    assert partner.take(session.level)
    made = partner.find(session.level)
    assert len(session.level.entities) == count + 1 and partner.directed(session.level) == made.eid
    where = session.engine.get_component(made.eid, C.HITBOX).pos
    assert abs(where.x - pos(session, "player")[0]) <= partner.BESIDE
    assert partner.summon(session.level) is made        # never two of them


def test_sora_lacking_what_moves_it_cannot_be_taken(hands) -> None:
    session = open_prison(sora())
    session.engine.remove_component(session.level.find("sora").eid, C.VELOCITY)
    assert not partner.take(session.level)


def test_hidden_sora_cannot_be_taken(hands) -> None:
    session = open_prison(sora())
    session.engine.absent.add(session.level.find("sora").eid)
    assert not partner.take(session.level) and partner.directed(session.level) is None


def test_sora_whose_script_failed_can_be_taken(hands) -> None:
    session = open_prison(sora())
    session.level.ai_errors[session.level.find("sora").eid] = "ValueError: x"
    assert partner.take(session.level)


# ----- Alone: F2 ----- #
def test_f2_gives_the_keys_to_sora_then_back(hands) -> None:
    session = open_prison(sora())
    hero, x = pos(session, "player")[0], pos(session, "sora")[0]
    assert session.swap() and session.named == "Sora"
    hands.down = {"RIGHT"}
    run(session, 1)
    assert pos(session, "sora")[0] > x + 50 and abs(pos(session, "player")[0] - hero) < 2
    assert session.swap() and session.named == "Kael"
    run(session, 1)
    assert pos(session, "player")[0] > hero + 50


def test_the_hero_left_does_not_go_on(hands) -> None:
    session = open_prison(sora(), hero=CAVE_HERO)
    hands.down = {"RIGHT", "JUMP"}
    run(session, 0.1)
    session.swap()
    run(session, 1.5)
    assert abs(pos(session, "player")[1] - STANDING) <= 1
    x = pos(session, "player")[0]
    run(session, 1)
    assert abs(pos(session, "player")[0] - x) < 2


def test_the_camera_follows_who_is_directed(hands) -> None:
    session = open_prison(sora(2000))
    session.swap()
    run(session, 3)
    assert seen(session, "sora")
    session.swap()
    run(session, 3)
    assert seen(session, "player")


def test_the_name_goes_away(hands) -> None:
    session = open_prison(sora())
    session.swap()
    run(session, 1.9)
    assert session.named == "Sora"
    run(session, 0.2)
    assert session.named == ""


def test_the_name_does_not_outlive_who_it_names(hands) -> None:
    session = open_prison(sora())
    write_cave(sora())
    session.swap()
    session.engine.absent.add(session.level.find("sora").eid)
    run(session, 0.1)
    assert session.named == "Kael"
    session.engine.absent.clear()
    session.swap()
    session.go_to("Grotte")
    until(session, lambda: session.level.name == "Grotte")
    assert session.named == ""


def test_no_swap_during_a_scene(hands) -> None:
    session = open_prison(sora(), entity(1300, FLOOR_Y, "e1"), start="evasion")
    run(session, 0.2)
    assert session.cinematic.active and not session.swap()


def test_no_swap_without_sora(hands, monkeypatch) -> None:
    session = open_prison(entity(1200, FLOOR_Y, "e1"))

    def missing(name: str):
        raise FileNotFoundError(name)

    monkeypatch.setattr(AssetsRegistry, "load_blueprint", missing)
    assert not session.swap() and session.named == ""
    run(session, 0.5)


def test_the_hand_comes_back_when_sora_disappears(hands) -> None:
    session = open_prison(sora())
    session.swap()
    session.engine.absent.add(session.level.find("sora").eid)
    run(session, 0.1)
    assert partner.directed(session.level) is None and session.level.watched is None


def test_only_the_hero_answers_action(hands) -> None:
    session = open_prison(sora(), entity(HERO[0] + 60, FLOOR_Y, "lever", script="lever"), scripts={"lever": LEVER})
    run(session, 0.1)
    assert session.level.action.near is not None
    session.swap()
    run(session, 0.1)
    assert session.level.action.near is None


def test_a_new_level_starts_with_the_hero(hands) -> None:
    session = open_prison(sora())
    write_cave(sora())
    session.swap()
    session.go_to("Grotte")
    run(session, 2)
    assert session.level.name == "Grotte"
    assert partner.directed(session.level) is None and session.level.watched is None


def test_f2_is_read_by_the_scene_of_the_game(hands) -> None:
    scene, asked = GameTestScene(), []
    scene.session = SimpleNamespace(swap=lambda: asked.append(True), finished=False)
    scene.event_manager = SimpleNamespace(
        get_keys=dict, KEY_SWAP=keys.F2, window=SimpleNamespace(keyboard=SimpleNamespace(pressed=lambda key: key == keys.F2)))
    scene.handle_events()
    assert asked == [True]


# ----- Two players ----- #
def open_shared(*entities: dict, **options) -> LevelSession:
    """open_prison(), for two players at once."""
    write_prison(*entities, **options)
    session = LevelSession("Prison", shared=True)
    session.load()
    session.enter()
    return session


def test_both_play_at_once(hands) -> None:
    session = open_shared(sora(), hero=CAVE_HERO)
    hero, x = pos(session, "player")[0], pos(session, "sora")[0]
    hands.down, session.partner_keys = {"RIGHT"}, {"LEFT": KeyState.HELD}
    run(session, 1)
    assert pos(session, "player")[0] > hero + 50 and pos(session, "sora")[0] < x - 50
    assert session.level.watched is None and not session.swap()


def test_sora_is_there_from_the_start(hands) -> None:
    session = open_shared(entity(1200, FLOOR_Y, "e1"))
    assert partner.directed(session.level) is not None


def test_sora_leaves_the_picture_of_kael(hands) -> None:
    session = open_shared(sora(1700))
    session.partner_keys = {"RIGHT": KeyState.HELD}
    run(session, 4)
    away = pos(session, "sora")
    assert away[0] > session.level.camera.rect.right + 100
    session.partner_keys = {}
    run(session, 3)
    assert pos(session, "sora")[0] >= away[0]                   # nothing brings it back


@pytest.mark.parametrize("key", ["LEFT", "RIGHT", "UP", "DOWN"])
def test_the_edges_of_the_map_stop_sora(hands, key) -> None:
    session = open_shared(sora(), hero=CAVE_HERO)
    session.engine.held.add(session.level.player.eid)           # it does not fall
    for row in session.level.tilemap.grid:
        row[:] = [-1] * len(row)                                # nothing else would stop it
    session.partner_keys = {key: KeyState.HELD}
    run(session, 8)
    tilemap = session.level.tilemap
    size = tilemap.tileset.tile_size
    box = session.engine.get_component(session.level.find("sora").eid, C.HITBOX).rect
    assert {"LEFT": box.left, "UP": box.top, "RIGHT": tilemap.width * size - box.right,
            "DOWN": tilemap.height * size - box.bottom}[key] == 0


def test_no_edge_when_alone(hands) -> None:
    session = open_prison(sora(1700))
    session.swap()
    hands.down = {"RIGHT"}
    run(session, 4)
    assert pos(session, "sora")[0] > 1920


def test_a_scene_takes_both(hands) -> None:
    session = open_shared(sora(), entity(1300, FLOOR_Y, "e1"), start="evasion")
    x = pos(session, "sora")[0]
    session.partner_keys = {"RIGHT": KeyState.HELD}
    run(session, 1)
    assert session.cinematic.active and abs(pos(session, "sora")[0] - x) < 2


def test_sora_is_taken_again_in_the_next_level(hands) -> None:
    session = open_shared(sora())
    write_cave()
    session.go_to("Grotte")
    run(session, 2)
    assert session.level.name == "Grotte" and partner.directed(session.level) is not None


def test_a_return_is_not_drawn_as_a_slide(hands) -> None:
    session = open_shared(sora(1700), hero=CAVE_HERO)
    eid = session.level.find("sora").eid
    partner.rejoin(session.level, eid)
    assert eid not in EntityRenderer._last_pos          # drawn at once where it is


# ----- Flying ----- #
def test_sora_stays_in_the_air(hands) -> None:
    session = open_prison(entity(1200, FLOOR_Y - 300, "sora", kind="Acolyte"))
    session.swap()
    run(session, 1)
    assert pos(session, "sora") == (1200, FLOOR_Y - 300)


@pytest.mark.parametrize("key, axis, sign", [("LEFT", 0, -1), ("RIGHT", 0, 1), ("UP", 1, -1), ("DOWN", 1, 1)])
def test_sora_flies_every_way_then_stops(hands, key, axis, sign) -> None:
    session = open_prison(entity(1200, FLOOR_Y - 450, "sora", kind="Acolyte"))
    session.swap()
    before = pos(session, "sora")
    hands.down = {key}
    run(session, 0.8)
    after = pos(session, "sora")
    assert (after[axis] - before[axis]) * sign > 150 and after[1 - axis] == before[1 - axis]
    hands.down = set()
    run(session, 0.7)
    still = pos(session, "sora")
    assert abs(still[axis] - after[axis]) < 80
    run(session, 0.5)
    assert pos(session, "sora") == still


def test_diagonals_are_not_faster(hands) -> None:
    session = open_prison(entity(1200, FLOOR_Y - 100, "sora", kind="Acolyte"))
    session.swap()
    hands.down = {"RIGHT", "UP"}
    run(session, 1)
    eid = session.level.find("sora").eid
    speed = session.engine.get_component(eid, C.VELOCITY).value.length()
    assert speed <= session.engine.get_component(eid, C.FLY).speed + 1


def test_walls_stop_sora(hands) -> None:
    session = open_prison(sora(500))
    session.swap()
    hands.down = {"LEFT", "DOWN"}
    run(session, 2)
    box = session.engine.get_component(session.level.find("sora").eid, C.HITBOX).rect
    assert box.left == 9 * 48 and box.bottom == 24 * 48


def test_space_does_not_move_sora(hands) -> None:
    session = open_prison(sora())
    session.swap()
    before = pos(session, "sora")
    hands.down = {"SPACE"}
    run(session, 0.5)
    assert pos(session, "sora") == before


def test_sora_hovers_at_the_shoulder_of_the_hero(hands) -> None:
    session = open_prison(sora(), hero=CAVE_HERO)
    run(session, 4)
    (x, y), (hero_x, hero_y) = pos(session, "sora"), pos(session, "player")
    assert 20 < abs(x - hero_x) < 70 and 15 < hero_y - y < 60
    run(session, 1)
    assert abs(pos(session, "sora")[0] - x) < 8         # it does not shake


def test_sora_keeps_up_with_the_hero(hands) -> None:
    session = open_prison(sora(500), hero=CAVE_HERO)
    hands.down = {"RIGHT"}
    run(session, 4)
    assert pos(session, "player")[0] > 1500
    assert abs(pos(session, "player")[0] - pos(session, "sora")[0]) < 160


def test_sora_blocked_by_a_wall_comes_back(hands) -> None:
    session = open_prison(sora(1200))                   # the bars are between them
    run(session, 3)
    assert pos(session, "sora")[0] > 8 * 48             # not through them
    run(session, 3)
    assert abs(pos(session, "sora")[0] - pos(session, "player")[0]) < 100


def test_a_script_that_jumps_goes_on_in_flight(hands) -> None:
    session = open_prison(entity(1200, FLOOR_Y - 200, "sora", "hop", kind="Acolyte"),
                          scripts={"hop": "page:\n    condition: True\n    commands:\n        jump\n"
                                          "        set_variable done True\n        wait 60\n"})
    run(session, 0.5)
    assert memory(session, "sora").get("done") and session.level.ai_errors == {}


def test_a_flying_type_does_not_have_to_walk(dm) -> None:
    model = EditorModel(Storage())
    model.open_level("Introduction")
    assert "walk" not in capabilities(model.blueprint("Acolyte")) and "fly" in capabilities(model.blueprint("Acolyte"))
    assert not [one.message for one in check(model) if "se deplace" in one.message]


# ----- Drawing ----- #
def test_the_name_is_drawn(hands, monkeypatch) -> None:
    drawn = []
    monkeypatch.setattr("game_libs.level_session.draw_name", lambda gfx, name: drawn.append(name))
    session = open_prison(sora())
    session.swap()
    assert DisplayManager.begin_frame()
    session.render(DisplayManager.gfx)
    DisplayManager.end_frame()
    assert drawn == ["Sora"]
