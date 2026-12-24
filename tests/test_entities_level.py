# -*- coding: utf-8 -*-

"""
tests.test_entities_level
___________________________________________________________________________________________________
Description:
    « Entites », the level that shows what a script changes of its entity: each room does what its
    text says, alone and with two players.
___________________________________________________________________________________________________
@copyright: Franck Lafiteau 2026
"""

# import external modules
import pytest

# import game_libs
from game_libs import teleport
from game_libs.ecs_core.components import EntityProperty
from game_libs.header import ComponentTypes as C
from game_libs.level_session import LevelSession

# import editor
from editor.model import EditorModel
from editor.storage import Storage
from editor.validation import check

from .helpers_scene import DT, run, until
from .test_net_play import world          # noqa: F401 (world: fixture)
from .test_perils import hands                      # noqa: F401 (fixture)
from .test_trials_level import pull, started

pytestmark = pytest.mark.gpu


def by_script(session: LevelSession, script: str):
    """The entity that has a script."""
    return next(one for one in session.level.entities
                if (one.overrides.get("AI") or {}).get("script") == script)


def absent(session, one) -> bool:
    return one.eid in session.engine.absent


def ghost(session, one) -> bool:
    return session.engine.get_component(one.eid, C.PROPERTIES).has_all_flags(EntityProperty.PHASABLE)


def go(session, x: float) -> None:
    teleport.at_once(session.level, session.level.player.eid, (x, 792))
    run(session, DT)


def test_no_warning_in_the_editor() -> None:
    model = EditorModel(Storage())
    model.open_level("Entites")
    assert [problem.message for problem in check(model)] == []


def test_another_image_then_its_own(hands) -> None:
    session = started("Entites")
    one = by_script(session, "essai_image")
    for name in ("acolyte", "caisse_fissuree"):
        pull(session, hands, "Changer d'image")
        run(session, 0.1)
        assert one.sprite.name == name
    pull(session, hands, "Invisible 2 s")
    one = by_script(session, "essai_invisible")
    run(session, 1.8)
    assert one.eid in session.engine.hidden
    run(session, 0.4)
    assert one.eid not in session.engine.hidden


def test_the_secret_way(hands) -> None:
    session = started("Entites")
    wall = by_script(session, "essai_mur_secret")
    x = session.engine.get_component(wall.eid, C.HITBOX).pos.x

    def walk() -> float:
        go(session, x - 150)
        hands.down = {"RIGHT"}
        run(session, 1.2)
        hands.down = set()
        return session.level.player.pos.x

    assert walk() < x
    pull(session, hands, "Ouvrir ou fermer")
    run(session, 0.1)
    assert ghost(session, wall) and wall.eid in session.engine.hidden
    assert walk() > x + 48
    pull(session, hands, "Ouvrir ou fermer")
    run(session, 0.1)
    assert not ghost(session, wall) and wall.eid not in session.engine.hidden and walk() < x


def test_gone_then_back(hands) -> None:
    session = started("Entites")
    one = by_script(session, "essai_revient")
    go(session, session.engine.get_component(one.eid, C.HITBOX).pos.x)
    run(session, 0.1)
    assert absent(session, one)
    go(session, session.level.player.pos.x + 200)
    run(session, 2.6)
    assert absent(session, one)
    run(session, 0.4)
    assert not absent(session, one)


def test_one_signal_three_answers_at_once(hands) -> None:
    session = started("Entites")
    image, jumper, back = (by_script(session, f"essai_alarme_{name}") for name in ("image", "saut", "retour"))
    floor = session.engine.get_component(jumper.eid, C.HITBOX).pos.y
    run(session, 0.5)
    assert absent(session, back)
    pull(session, hands, "Alarme")
    seen = []
    for _ in range(12):
        run(session, DT)
        seen.append((image.sprite.name == "acolyte", not absent(session, back)))
    assert set(seen) <= {(False, False), (True, True)} and seen[-1] == (True, True)
    highest = floor
    for _ in range(40):
        run(session, DT)
        highest = min(highest, session.engine.get_component(jumper.eid, C.HITBOX).pos.y)
    assert highest < floor - 24
    run(session, 2)
    assert image.sprite.name == "caisse_fissuree" and absent(session, back) and session.level.ai_errors == {}


def test_chance_and_speed(hands) -> None:
    session = started("Entites")
    one = by_script(session, "essai_allure")
    walk = session.engine.get_component(one.eid, C.WALK)
    speeds = {"Lentement": 120, "Vite": 480}
    seen = set()
    for _ in range(300):
        run(session, 0.1)
        text = session.engine.labels.get(one.eid)
        if text in speeds:
            assert walk.run_speed == pytest.approx(speeds[text])
            seen.add(text)
        if len(seen) == 2:
            break
    assert len(seen) == 2
    pull(session, hands, "Pause")
    run(session, 0.5)
    place = session.engine.get_component(one.eid, C.HITBOX).pos.x
    run(session, 1)
    assert session.engine.labels[one.eid] == "Arrete"
    assert session.engine.get_component(one.eid, C.HITBOX).pos.x == pytest.approx(place, abs=1)
    pull(session, hands, "Pause")
    until(session, lambda: abs(session.engine.get_component(one.eid, C.HITBOX).pos.x - place) > 48)


def test_the_way_out_leads_to_the_trials(hands) -> None:
    session = started("Entites")
    door = next(one for one in session.level.entities if one.kind == "Sortie")
    x, y = session.engine.get_component(door.eid, C.HITBOX).pos
    teleport.at_once(session.level, session.level.player.eid, (x, 792))
    until(session, lambda: session.level.name == "Essais")


def test_both_screens_tell_the_same(world) -> None:         # noqa: F811
    duo = world(level="Entites")
    host, guest = duo.host, duo.guest

    def looks(session) -> list:
        engine = session.engine
        return [(one.sprite and one.sprite.name, one.eid in engine.hidden, one.eid in engine.absent,
                 engine.labels.get(one.eid)) for one in session.level.entities]

    duo.together(0.3)
    duo.settle()
    assert looks(host) == looks(guest)
    for text in ("Changer d'image", "Invisible 2 s", "Ouvrir ou fermer", "Alarme"):
        before = looks(host)
        eid = next(eid for eid, label in host.engine.labels.items() if label == text)
        teleport.at_once(host.level, host.level.player.eid, tuple(host.engine.get_component(eid, C.HITBOX).pos))
        duo.together(0.1)
        world.hands.down = {"ACTION"}
        duo.together(0.1)
        world.hands.down = set()
        duo.together(0.3)
        duo.settle()
        assert looks(host) == looks(guest) != before, text
    assert duo.same()
    assert all(ghost(session, by_script(session, "essai_mur_secret")) for session in (host, guest))
